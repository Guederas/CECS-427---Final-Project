// Initializes the frontend and coordinates the graph, controls, simulation, and charts.
import './styles.css';
import { getNetwork, runSimulation } from './api.js';
import { initGraph, drawNetwork, updateStates, resetStates, getPatientZero } from './graph.js';
import {
  getParams,
  getStepDelay,
  bindControls,
  showPatientZero,
  setButtonStates,
} from './controls.js';
import { createPlayer } from './simulation.js';
import { initCharts, showHistoryUpTo, clearCharts, showNetworkStats } from './charts.js';

let network = null;
let loading = false; // true while waiting for the API, so double-clicks don't start two runs

// ---------- Playback ----------
const player = createPlayer({
  onStep: (snapshot, index, total) => {
    updateStates(snapshot);
    showHistoryUpTo(player.getHistory(), index);
  },
  onChange: refreshButtons,
});

function refreshButtons() {
  setButtonStates({
    hasNetwork: network !== null,
    hasPatientZero: getPatientZero() !== null,
    running: player.isRunning() || loading,
    finished: player.isFinished(),
  });
}

// Ask the API for a simulation only if we don't already have one for these settings.
async function ensureHistory() {
  if (player.hasHistory()) return true;
  loading = true;
  refreshButtons();
  try {
    const result = await runSimulation(network, { ...getParams(), patientZero: getPatientZero() });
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
}

async function handleGenerate() {
  player.clear();
  clearCharts();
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
  onGenerate: handleGenerate,
  onStart: handleStart,
  onPause: () => player.pause(),
  onStep: handleStep,
  onReset: handleReset,
  onSpeedChange: (delay) => player.setDelay(delay),
});

handleGenerate(); // draw a network as soon as the page opens
