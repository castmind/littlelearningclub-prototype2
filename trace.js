// Keep pointer coordinates in the board's coordinate system at every viewport size.
export function bindTrace(root, exercise, navigate, hint) {
  const board = root.querySelector('.trace-board');
  const dot = board.querySelector('.trace-dot');
  const ink = board.querySelector('.trace-ink');
  const strokes = exercise.strokes;
  let stroke = 0;
  let position = 0;
  let pointer = null;
  let line = null;

  root.querySelector('.clear').onclick = () => navigate(exercise.reset, false);
  function updateDot() {
    const point = strokes[stroke]?.[position];
    dot.toggleAttribute('hidden', !point);
    if (point) {
      dot.setAttribute('cx', point[0]);
      dot.setAttribute('cy', point[1]);
    }
  }
  function boardPoint(event) {
    return new DOMPoint(event.clientX, event.clientY).matrixTransform(board.getScreenCTM().inverse());
  }

  function advance(event) {
    if (event.pointerId !== pointer) return;
    const points = strokes[stroke];
    const cursor = boardPoint(event);
    let closest = position;
    let distance = Infinity;
    // A small forward window permits fast motion while preserving stroke order.
    for (let i = position; i < Math.min(points.length, position + 15); i++) {
      const gap = Math.hypot(cursor.x - points[i][0], cursor.y - points[i][1]);
      if (gap < distance) {
        closest = i;
        distance = gap;
      }
    }
    if (closest === position || distance > 19) return;
    position = closest;
    line.setAttribute('points', points.slice(0, position + 1).map(pair => pair.join(',')).join(' '));
    if (position === points.length - 1) {
      stroke++;
      position = 0;
      pointer = null;
      line = null;
      if (stroke === strokes.length) navigate(exercise.finish);
    }
    updateDot();
  }

  board.addEventListener('pointerdown', event => {
    if (pointer !== null || !strokes[stroke]) return;
    const point = boardPoint(event);
    const [x, y] = strokes[stroke][position];
    if (Math.hypot(point.x - x, point.y - y) > 23) {
      hint(exercise.hint);
      return;
    }
    pointer = event.pointerId;
    board.setPointerCapture(pointer);
    if (!line) {
      line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
      line.setAttribute('points', [x, y].join(','));
      ink.append(line);
    }
    root.querySelector('.feedback').textContent = '';
  });
  board.addEventListener('pointermove', event => {
    const moves = event.getCoalescedEvents?.();
    (moves?.length ? moves : [event]).forEach(advance);
  });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    board.addEventListener(type, event => {
      if (type === 'pointerup') advance(event);
      if (event.pointerId === pointer) pointer = null;
    });
  }
  updateDot();
}
