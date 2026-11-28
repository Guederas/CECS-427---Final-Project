// Controls playback and visualization of simulation history returned by the backend.
//
// The backend (or mock) returns the WHOLE simulation at once as a `history` array.
// This file only "plays" that array like a video: play, pause, step, reset, speed.
// It doesn't know about Cytoscape or the buttons; it reports through two callbacks:
//   onStep(snapshot, index, total)  -> called each time a step should be shown
//   onChange()                      -> called whenever play/pause/finished status changes

export function createPlayer({ onStep = () => {}, onChange = () => {} } = {}) {
  let history = [];
  let nextIndex = 0; // index of the next step to show
  let timer = null; // setInterval id while playing, otherwise null
  let delay = 250; // milliseconds between steps

  function showNext() {
    if (nextIndex >= history.length) return;
    onStep(history[nextIndex], nextIndex, history.length);
    nextIndex++;
    if (nextIndex >= history.length) pause(); // reached the end
  }

  function play() {
    if (timer !== null || history.length === 0 || isFinished()) return;
    timer = setInterval(showNext, delay);
    onChange();
  }

  function pause() {
    if (timer === null) return;
    clearInterval(timer);
    timer = null;
    onChange();
  }

  function step() {
    if (timer !== null) return; // stepping only makes sense while paused
    showNext();
    onChange();
  }

  // Go back to the beginning of the same history.
  function rewind() {
    pause();
    nextIndex = 0;
    onChange();
  }

  // Load a new history (e.g. after Start with new settings).
  function load(newHistory) {
    pause();
    history = newHistory ?? [];
    nextIndex = 0;
    onChange();
  }

  // Forget the history entirely (e.g. after a new network or a new Patient Zero).
  function clear() {
    load([]);
  }

  function setDelay(ms) {
    delay = ms;
    if (timer !== null) {
      // restart the timer so the new speed applies now
      clearInterval(timer);
      timer = setInterval(showNext, delay);
    }
  }

  function isRunning() {
    return timer !== null;
  }
  function isFinished() {
    return history.length > 0 && nextIndex >= history.length;
  }
  function hasHistory() {
    return history.length > 0;
  }
  function currentIndex() {
    return nextIndex - 1;
  } // -1 means nothing shown yet
  function getHistory() {
    return history;
  }

  return {
    play,
    pause,
    step,
    rewind,
    load,
    clear,
    setDelay,
    isRunning,
    isFinished,
    hasHistory,
    currentIndex,
    getHistory,
  };
}
