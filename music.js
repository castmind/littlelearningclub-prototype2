let context;
let generation = 0;
let timer;
let unlockDrum;
const tones = new Set();

export function stopMusic() {
  generation++;
  clearTimeout(timer);
  unlockDrum?.();
  unlockDrum = null;
  for (const oscillator of tones) oscillator.stop();
  tones.clear();
}

async function prepareAudio() {
  const Audio = window.AudioContext ?? window.webkitAudioContext;
  if (!Audio) return false;
  try {
    context ??= new Audio();
    if (context.state !== 'running') await context.resume();
    return context.state === 'running';
  } catch {
    return false;
  }
}

function playTone(frequency, delay, drum) {
  const start = context.currentTime + delay;
  const duration = drum ? 0.19 : 0.38;
  const oscillator = context.createOscillator();
  const envelope = context.createGain();
  oscillator.type = drum ? 'sine' : 'triangle';
  oscillator.frequency.setValueAtTime(frequency, start);
  if (drum) oscillator.frequency.exponentialRampToValueAtTime(48, start + 0.12);
  envelope.gain.setValueAtTime(0.001, start);
  envelope.gain.exponentialRampToValueAtTime(0.27, start + 0.017);
  envelope.gain.exponentialRampToValueAtTime(0.001, start + duration);
  oscillator.connect(envelope).connect(context.destination);
  tones.add(oscillator);
  oscillator.onended = () => {
    tones.delete(oscillator);
    oscillator.disconnect();
    envelope.disconnect();
  };
  oscillator.start(start);
  oscillator.stop(start + duration + 0.02);
}

export function bindMusic(root, exercise, navigate, stopVoice, feedback) {
  const drum = root.querySelector('.drum');
  const marks = [...root.querySelectorAll('.beats i')];
  let taps = exercise.solved ? exercise.beats : 0;
  let complete = exercise.solved;

  function paintBeats() {
    marks.forEach((mark, i) => mark.classList.toggle('filled', i < taps));
    root.querySelector('.beats').setAttribute('aria-label', `${taps} of ${exercise.beats} beats tapped`);
  }

  async function demonstrate(notes, isDrum) {
    stopMusic();
    stopVoice();
    const current = generation;
    if (drum) {
      drum.disabled = true;
      unlockDrum = () => { drum.disabled = complete; };
    }
    const ready = await prepareAudio();
    if (current !== generation) return;
    if (!ready) {
      stopMusic();
      feedback('Audio is unavailable on this device.');
      return;
    }
    if (drum && !complete) {
      taps = 0;
      paintBeats();
    }
    const interval = isDrum ? 0.55 : 0.70;
    notes.forEach((frequency, i) => playTone(frequency, i * interval, isDrum));
    timer = setTimeout(() => {
      unlockDrum?.();
      unlockDrum = null;
      if (drum && !complete) feedback('Your turn!');
    }, notes.length * interval * 1000);
  }

  root.querySelector('.demo').onclick = () => demonstrate(
    drum ? Array(exercise.beats).fill(145) : exercise.notes, Boolean(drum)
  );
  root.querySelectorAll('.note-sample').forEach(button => {
    button.onclick = () => demonstrate([exercise.notes[Number(button.dataset.note)]], false);
  });
  if (drum) {
    drum.onclick = () => {
      if (complete || drum.disabled) return;
      stopVoice();
      const current = generation;
      prepareAudio().then(ready => {
        if (ready && current === generation) playTone(145, 0, true);
      });
      taps++;
      paintBeats();
      if (taps === exercise.beats) {
        complete = true;
        drum.disabled = true;
        navigate(exercise.finish);
      }
    };
  }
}
