import { bindTrace } from './trace.js';
import { bindMusic, stopMusic } from './music.js';

const app = document.querySelector('#app');
const narrator = document.querySelector('#narrator');
const soundButton = document.querySelector('#sound');
const announcement = document.querySelector('#announcement');
const loadError = document.querySelector('#load-error');
let prompt = JSON.parse(app.dataset.prompt);
let pending;
let voiceRequest = 0;
let voiceEnabled = true;
try {
  voiceEnabled = localStorage.getItem('llc-sound') !== 'off';
} catch {
  // Storage is optional for a play session.
}

function stopVoice() {
  voiceRequest++;
  narrator.pause();
  window.speechSynthesis?.cancel();
}

function speak(line) {
  stopVoice();
  if (!line || !voiceEnabled) return;
  const request = voiceRequest;
  const fallback = () => {
    if (request !== voiceRequest || !window.speechSynthesis) return;
    // Do not send learner-facing text to a remote speech service.
    const voice = window.speechSynthesis.getVoices().find(candidate =>
      candidate.localService && candidate.lang.toLowerCase() === line.language.toLowerCase()
    );
    if (!voice) return; // Written instructions remain available.
    const utterance = new SpeechSynthesisUtterance(line.text);
    utterance.voice = voice;
    utterance.lang = line.language;
    utterance.rate = 0.82;
    window.speechSynthesis.speak(utterance);
  };
  if (!line.clip) {
    fallback();
    return;
  }
  narrator.src = new URL(line.clip, document.baseURI).href;
  narrator.play().catch(error => {
    if (error.name !== 'AbortError' && error.name !== 'NotAllowedError') fallback();
  });
}

function paintVoiceButton() {
  soundButton.setAttribute('aria-pressed', String(voiceEnabled));
  soundButton.firstElementChild.textContent = voiceEnabled ? '🔊' : '🔇';
  soundButton.lastElementChild.textContent = voiceEnabled ? 'Voice on' : 'Voice off';
}

function setVoice(enabled) {
  voiceEnabled = enabled;
  paintVoiceButton();
  try {
    localStorage.setItem('llc-sound', enabled ? 'on' : 'off');
  } catch {
    // Retain the preference in memory when storage is unavailable.
  }
}

function feedback(text) {
  app.querySelector('.feedback').textContent = text;
  announcement.textContent = text;
}

async function showView(path, narrate = true) {
  pending?.abort();
  const request = new AbortController();
  pending = request;
  stopMusic();
  stopVoice();
  loadError.hidden = true;
  try {
    const response = await fetch(`api/view/${path}`, {signal: request.signal});
    if (!response.ok) throw new Error(`Activity request failed (${response.status})`);
    const view = await response.json();
    if (request.signal.aborted) return;
    app.innerHTML = view.html;
    prompt = view.prompt;
    if (view.interaction?.kind === 'trace') {
      bindTrace(app, view.interaction, showView, line => {
        feedback(line.text);
        speak(line);
      });
    } else if (view.interaction?.kind === 'music') {
      bindMusic(app, view.interaction, showView, stopVoice, feedback);
    }
    app.querySelector(view.focus)?.focus({preventScroll: view.focus === '#screen-title'});
    if (view.focus === '#screen-title') window.scrollTo(0, 0);
    announcement.textContent = view.feedback;
    if (narrate) speak(view.audio);
  } catch (error) {
    if (request.signal.aborted) return;
    loadError.textContent = 'Please try opening the activity again.';
    loadError.hidden = false;
    console.warn('Unable to open activity.', error);
  } finally {
    if (pending === request) pending = undefined;
  }
}

document.querySelector('#home').addEventListener('click', () => showView('home'));
soundButton.addEventListener('click', () => {
  setVoice(!voiceEnabled);
  speak(prompt);
});
app.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (button?.dataset.view) {
    showView(button.dataset.view);
  } else if (button?.matches('.listen, .word-card')) {
    if (!voiceEnabled) setVoice(true);
    stopMusic();
    speak(prompt);
  }
});
paintVoiceButton();
app.querySelector('#screen-title')?.focus({preventScroll: true});
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('sw.js').catch(error => {
    console.warn('Offline access could not be prepared.', error);
  });
}
