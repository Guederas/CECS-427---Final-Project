// Handles user inputs such as network settings, simulation parameters, and defense selection.

const $ = (id) => document.getElementById(id);

// Keep a number inside [min, max]; fall back to `fallback` if the box is empty or invalid.
function clamp(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n) || value === '') return fallback;
  return Math.min(max, Math.max(min, n));
}

// The three generators accept a target degree up to n - 1. The backend
// derives the small-world ring degree and scale-free attachment count.
function updateDegreeLimit() {
  const n = $('nodeCount').valueAsNumber;
  const degree = $('avgDegree');
  const max = Number.isInteger(n) && n >= 5 ? Math.min(20, n - 1) : 20;
  degree.max = String(max);
  const message = degree.valueAsNumber > max
    ? `With ${n} devices, enter an average degree from 1 to ${max}.`
    : '';
  degree.setCustomValidity(message);
  $('degreeFeedback').textContent = message;
}

export function validNetworkInputs() {
  updateDegreeLimit();
  return $('nodeCount').reportValidity() && $('avgDegree').reportValidity();
}

// Read every input into one object. This is what gets sent to the API.
export function getParams() {
  return {
    networkType: $('networkType').value,
    nodeCount: Math.round(clamp($('nodeCount').value, 5, 500, 50)),
    avgDegree: Math.round(clamp($('avgDegree').value, 1, 20, 4)),
    seed: Math.round(clamp($('seed').value, 0, 2 ** 31, 42)),
    infectionProb: clamp($('infectionProb').value, 0, 1, 0.25),
    recoveryProb: clamp($('recoveryProb').value, 0, 1, 0.05),
    defense: $('defense').value,
    defenseBudget: clamp($('defenseBudget').value, 0, 50, 10) / 100, // 10% -> 0.1
    detectionProb: clamp($('detectionProb').value, 0, 1, 1),
    maxSteps: Math.round(clamp($('maxSteps').value, 1, 500, 50)), // backend allows up to 500
  };
}

// Settings for the defense comparison panel.
export function getComparisonSettings() {
  return {
    trials: Math.round(clamp($('trials').value, 1, 200, 30)),
    metric: $('compareMetric').value,
  };
}

// Milliseconds to wait between animation steps (speed slider is steps per second).
export function getStepDelay() {
  return 1000 / clamp($('speed').value, 1, 10, 4);
}

// Connect buttons to the functions in main.js.
// handlers: { onGenerate, onStart, onPause, onStep, onReset, onSpeedChange }
export function bindControls(handlers = {}) {
  for (const id of ['nodeCount', 'avgDegree']) {
    $(id).addEventListener('input', updateDegreeLimit);
  }
  updateDegreeLimit();
  $('nodeCount').addEventListener('input', handlers.onNodeCountChange);

  const updateDetectionVisibility = () => {
    const strategy = $('defense').value;
    $('detectionControls').hidden = !['quarantine', 'targeted_cleanup'].includes(strategy);
  };
  $('defense').addEventListener('change', updateDetectionVisibility);
  updateDetectionVisibility();

  const updateBudgetHint = () => {
    const devices = $('nodeCount');
    if (!devices.validity.valid) {
      $('budgetHint').textContent = 'The budget limits how many devices the defense can act on over the entire run.';
      return;
    }
    const percent = $('defenseBudget').valueAsNumber;
    const count = Math.trunc(devices.valueAsNumber * (percent / 100));
    const unit = count === 1 ? 'intervention' : 'interventions';
    $('budgetHint').textContent = `${percent}% of ${devices.valueAsNumber} devices allows up to ${count} ${unit} for the entire run.`;
  };
  $('defenseBudget').addEventListener('input', updateBudgetHint);
  $('nodeCount').addEventListener('input', updateBudgetHint);
  updateBudgetHint();

  const buttons = {
    generateBtn: handlers.onGenerate,
    startBtn: handlers.onStart,
    pauseBtn: handlers.onPause,
    stepBtn: handlers.onStep,
    resetBtn: handlers.onReset,
  };
  for (const [id, handler] of Object.entries(buttons)) {
    if (handler) $(id).addEventListener('click', handler);
  }

  // Show slider values next to their labels as they move.
  const showValue = (inputId, format) => {
    const input = $(inputId);
    const update = () => ($(`${inputId}Value`).textContent = format(input.value));
    input.addEventListener('input', update);
    update();
  };
  showValue('infectionProb', (v) => Number(v).toFixed(2));
  showValue('detectionProb', (v) => Number(v).toFixed(2));
  showValue('recoveryProb', (v) => Number(v).toFixed(2));
  showValue('defenseBudget', (v) => `${v}%`);
  showValue('speed', (v) => `${v} steps/s`);

  if (handlers.onSpeedChange) {
    $('speed').addEventListener('input', () => handlers.onSpeedChange(getStepDelay()));
  }

  // Pressing Enter in a number box acts like clicking "Generate network".
  if (handlers.onCompare) $('compareBtn').addEventListener('click', handlers.onCompare);
  if (handlers.onMetricChange) {
    $('compareMetric').addEventListener('change', () =>
      handlers.onMetricChange($('compareMetric').value),
    );
  }

  for (const id of ['nodeCount', 'avgDegree', 'seed']) {
    $(id).addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && handlers.onGenerate) handlers.onGenerate();
    });
  }
}

// Show which node is Patient Zero (or the "click a node" hint when there is none).
export function showPatientZero(id) {
  $('patientZeroLabel').textContent = id == null ? 'click a node' : `node ${id}`;
}

// Enable/disable buttons to match what the user can do right now.
//   hasNetwork:     a graph is drawn
//   hasPatientZero: a node has been picked
//   running:        the animation is playing
//   finished:       the last step has been shown
export function setButtonStates({
  hasNetwork = false,
  hasPatientZero = false,
  running = false,
  finished = false,
  countChanged = false,
  hasHistory = false,
} = {}) {
  const ready = hasNetwork && hasPatientZero;
  const canPlay = ready && !running && !finished && (!countChanged || hasHistory);
  $('generateHint').hidden = !countChanged;
  $('generateBtn').disabled = running;
  $('startBtn').disabled = !canPlay;
  $('pauseBtn').disabled = !running;
  $('stepBtn').disabled = !canPlay;
  $('resetBtn').disabled = !ready || running;

  // Settings that change the simulation are locked while it plays.
  for (const id of [
    'networkType',
    'nodeCount',
    'avgDegree',
    'seed',
    'infectionProb',
    'recoveryProb',
    'defense',
    'defenseBudget',
    'detectionProb',
    'maxSteps',
  ]) {
    $(id).disabled = running;
  }
}
