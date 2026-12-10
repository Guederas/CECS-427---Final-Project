// Initializes the frontend and coordinates the graph, controls, simulation, and charts.
import './styles.css';
import { getNetwork, runSimulation, runExperiment } from './api.js';
import { initGraph, drawNetwork, updateStates, resetStates, getPatientZero } from './graph.js';
import {
  getParams,
  validNetworkInputs,
  getStepDelay,
  bindControls,
  showPatientZero,
  setButtonStates,
  getComparisonSettings,
} from './controls.js';
import { createPlayer } from './simulation.js';
import {
  initCharts,
  showHistoryUpTo,
  clearCharts,
  showNetworkStats,
  showRunSummary,
  clearRunSummary,
  showComparison,
  changeComparisonMetric,
} from './charts.js';

// Every defense, in the order the comparison chart shows them.
const ALL_DEFENSES = [
  'none',
  'random_patching',
  'targeted_patching',
  'quarantine',
  'targeted_cleanup',
];

let network = null;
let loading = false; // true while waiting for the API, so double-clicks don't start two runs
let runSummary = null; // the current run's summary, shown once playback reaches the last step

// ---------- Playback ----------
const player = createPlayer({
  onStep: (snapshot, index, total) => {
    updateStates(snapshot);
    showHistoryUpTo(player.getHistory(), index);
    if (index === total - 1) showRunSummary(runSummary); // last step: reveal the result
  },
  onChange: refreshButtons,
});

function deviceCountChanged() {
  return network !== null && network.nodes.length !== document.getElementById('nodeCount').valueAsNumber;
}

function refreshButtons() {
  setButtonStates({
    hasNetwork: network !== null,
    hasPatientZero: getPatientZero() !== null,
    running: player.isRunning() || loading,
    finished: player.isFinished(),
    countChanged: deviceCountChanged(),
    hasHistory: player.hasHistory(),
  });
}

// Ask the API for a simulation only if we don't already have one for these settings.
async function ensureHistory() {
  if (player.hasHistory()) return true;
  if (!validNetworkInputs() || deviceCountChanged()) return false;
  loading = true;
  refreshButtons();
  try {
    const result = await runSimulation(network, { ...getParams(), patientZero: getPatientZero() });
    runSummary = result.summary;
    player.load(result.history);
    return true;
  } catch (err) {
    console.error(err);
    alert(`Simulation failed: ${err.message}`);
    return false;
  } finally {
    loading = false;
    refreshButtons();
  }
}

// ---------- Button handlers ----------
// Throw away the current run: playback, node colors, charts and simulation stats.
function clearRun() {
  player.clear();
  resetStates();
  clearCharts();
  clearRunSummary();
  runSummary = null;
}

async function handleGenerate() {
  if (!validNetworkInputs()) return;
  player.clear();
  clearCharts();
  clearRunSummary();
  runSummary = null;
  loading = true;
  refreshButtons();
  try {
    network = await getNetwork(getParams());
    drawNetwork(network);
    showNetworkStats(network);
    showPatientZero(null);
    console.log('Generated network:', network.stats);
  } catch (err) {
    console.error(err);
    alert(`Network generation failed: ${err.message}`);
  } finally {
    loading = false;
    refreshButtons();
  }
}

async function handleStart() {
  if (loading || player.isRunning()) return;
  player.setDelay(getStepDelay());
  if (await ensureHistory()) player.play();
}

async function handleStep() {
  if (loading || player.isRunning()) return;
  if (await ensureHistory()) player.step();
}

// Run many trials of every defense with the current settings and draw the bar chart.
let comparing = false;
async function handleCompare() {
  if (comparing || !validNetworkInputs()) return;
  const { trials, metric } = getComparisonSettings();
  const button = document.getElementById('compareBtn');
  const status = document.getElementById('compareStatus');
  comparing = true;
  button.disabled = true;
  status.textContent = `Running ${trials} trials × ${ALL_DEFENSES.length} defenses…`;
  try {
    const experiment = await runExperiment(getParams(), ALL_DEFENSES, trials);
    showComparison(experiment, metric);
    status.textContent = `Done: ${experiment.trials} trials per defense. Hover a bar for median and spread.`;
  } catch (err) {
    console.error(err);
    status.textContent = '';
    alert(`Comparison failed: ${err.message}`);
  } finally {
    comparing = false;
    button.disabled = false;
  }
}

function handleReset() {
  // Clear the history so the next Start uses any settings changed since the last run.
  clearRun();
}

// ---------- Wire everything together ----------
initCharts();

initGraph(document.getElementById('cy'), {
  onSelect: (id) => {
    if (player.isRunning() || loading) return; // ignore clicks while playing
    clearRun();
    showPatientZero(id);
    refreshButtons();
  },
});

bindControls({
  onNodeCountChange: refreshButtons,
  onGenerate: handleGenerate,
  onStart: handleStart,
  onPause: () => player.pause(),
  onStep: handleStep,
  onReset: handleReset,
  onSpeedChange: (delay) => player.setDelay(delay),
  onCompare: handleCompare,
  onMetricChange: changeComparisonMetric,
});

handleGenerate(); // draw a network as soon as the page opens
