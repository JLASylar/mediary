// Mouse-wheel sideways scrolling for a horizontal row (detail rails, the home
// "recently finished" row).
//
// The wheel moves the row only when the reader has put the pointer on it: the
// pointer must have really moved while over the row. A row that merely slides
// under a still pointer while the page scrolls does not take the wheel, so
// scrolling down a page never gets caught on every row it passes.
//
// Only whole wheel notches with no sideways part are taken (a trackpad already
// scrolls both ways), and at either end of the row the page scrolls as usual.
export function attachWheelRow(node, { gain = 1.6 } = {}) {
  let armed = false;
  let lastSmooth = -1000;
  let px = null; let py = null;

  function onWindowMove(event) {
    if (event.pointerType && event.pointerType !== 'mouse') return;
    // After a scroll the browser re-sends a move with the same coordinates so
    // hover states update; that is not the reader moving the mouse.
    const real = px !== null && (event.screenX !== px || event.screenY !== py);
    px = event.screenX; py = event.screenY;
    if (!real) return;
    armed = node.contains(event.target);
  }
  function onLeave() { armed = false; }

  function onWheel(event) {
    // Not cancelable: the page has already scrolled for this notch.
    if (!armed || !event.cancelable) return;
    if (event.ctrlKey || event.shiftKey || event.deltaX !== 0 || !event.deltaY) return;
    const notch = event.deltaMode !== 0 || (Number.isInteger(event.wheelDeltaY) && event.wheelDeltaY !== 0 && event.wheelDeltaY % 120 === 0);
    // A trackpad swipe is a stream of uneven deltas; one of them landing on a
    // notch-sized value must not jerk the row sideways mid-swipe.
    if (!notch) { lastSmooth = event.timeStamp; return; }
    if (event.timeStamp - lastSmooth < 400) return;
    const max = node.scrollWidth - node.clientWidth;
    if (max <= 1) return;
    const step = event.deltaMode === 1 ? event.deltaY * 40 : event.deltaMode === 2 ? event.deltaY * node.clientWidth : event.deltaY;
    if ((step < 0 && node.scrollLeft <= 0) || (step > 0 && node.scrollLeft >= max - 1)) return;
    event.preventDefault();
    node.scrollLeft = Math.max(0, Math.min(max, node.scrollLeft + step * gain));
  }

  window.addEventListener('pointermove', onWindowMove, { passive: true });
  node.addEventListener('pointerleave', onLeave);
  node.addEventListener('wheel', onWheel, { passive: false });
  return () => {
    window.removeEventListener('pointermove', onWindowMove);
    node.removeEventListener('pointerleave', onLeave);
    node.removeEventListener('wheel', onWheel);
  };
}
