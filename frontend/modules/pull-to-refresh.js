export function installPullToRefresh({
  element,
  canStart,
  refresh,
  onProgress = () => {},
  threshold = 72,
  className = "is-pulling",
}) {
  let touch = null;

  const clear = () => {
    touch = null;
    element.classList.remove(className);
    element.style.removeProperty("--pull-blur");
    onProgress({active: false, ready: false});
  };

  document.addEventListener("touchstart", event => {
    if (event.touches.length !== 1 || window.scrollY > 0 || !canStart(event)) {
      clear();
      return;
    }
    touch = {x: event.touches[0].clientX, y: event.touches[0].clientY, ready: false, intent: false};
  }, {passive: true});

  document.addEventListener("touchmove", event => {
    if (!touch || event.touches.length !== 1) return;
    const dy = event.touches[0].clientY - touch.y;
    const dx = Math.abs(event.touches[0].clientX - touch.x);

    if (window.scrollY > 0 || dy <= 0) {
      clear();
      return;
    }
    if (!touch.intent) {
      if (Math.hypot(dx, dy) < 12) return;
      if (dx > dy * 1.2) {
        clear();
        return;
      }
      touch.intent = true;
    }

    if (event.cancelable) event.preventDefault();
    touch.ready = dy >= threshold;
    element.classList.add(className);
    element.style.setProperty("--pull-blur", `${Math.min(2.5, dy / 32).toFixed(2)}px`);
    onProgress({active: true, ready: touch.ready});
  }, {passive: false});

  document.addEventListener("touchend", () => {
    if (!touch) return;
    const ready = touch.ready;
    clear();
    if (ready) refresh();
  }, {passive: true});
  document.addEventListener("touchcancel", clear, {passive: true});

  return clear;
}
