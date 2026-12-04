// Displays simulation statistics and experiment results using Chart.js
import Chart from 'chart.js/auto';
import { STATE_COLORS } from './graph.js';

// Service-load levels drawn as dashed lines. Keep these equal to the backend's values.
export const SERVICE_THRESHOLDS = { degraded: 70, down: 100 };

const STATES = ['vulnerable', 'compromised', 'patched', 'quarantined'];
const $ = (id) => document.getElementById(id);
const capitalize = (s) => s[0].toUpperCase() + s.slice(1);

let statesChart = null;
let loadChart = null;

// Settings shared by both charts.
function baseOptions(title, yTitle) {
  return {
    animation: false, // redraw instantly on every step
    responsive: true,
    maintainAspectRatio: false, // fill the container's CSS height
    interaction: { mode: 'index', intersect: false }, // hover shows all lines at that step
    plugins: { title: { display: true, text: title } },
    scales: {
      x: { title: { display: true, text: 'Step' } },
      y: { beginAtZero: true, title: { display: true, text: yTitle } },
    },
  };
}

// Call once when the page loads.
export function initCharts() {
  statesChart = new Chart($('statesChart'), {
    type: 'line',
    data: {
      labels: [],
      datasets: STATES.map((state) => ({
        key: state, // which metric this line reads
        label: capitalize(state),
        data: [],
        borderColor: STATE_COLORS[state],
        backgroundColor: STATE_COLORS[state],
        borderWidth: 2,
        pointRadius: 0,
        tension: 0.2,
      })),
    },
    options: baseOptions('Device states over time', 'Devices'),
  });

  const loadOptions = baseOptions('Service load', '% of capacity');
  loadOptions.scales.y.suggestedMax = SERVICE_THRESHOLDS.down + 20;

  loadChart = new Chart($('loadChart'), {
    type: 'line',
    data: {
      labels: [],
      datasets: [
        {
          label: 'Load',
          data: [],
          borderColor: '#2563eb',
          backgroundColor: 'rgba(37, 99, 235, 0.12)',
          fill: true,
          borderWidth: 2,
          pointRadius: 0,
          tension: 0.2,
        },
        thresholdLine('Degraded', '#f59e0b'),
        thresholdLine('Down', '#dc2626'),
      ],
    },
    options: loadOptions,
  });
}

// A flat dashed line (Chart.js has no built-in threshold line, so we draw a constant dataset).
function thresholdLine(label, color) {
  return {
    label,
    data: [],
    borderColor: color,
    borderDash: [6, 4],
    borderWidth: 1,
    pointRadius: 0,
  };
}

// Show everything from step 0 up to `index`. Called on every step of playback.
export function showHistoryUpTo(history, index) {
  const shown = history.slice(0, index + 1);
  const labels = shown.map((s) => s.step);

  statesChart.data.labels = labels;
  for (const ds of statesChart.data.datasets) {
    ds.data = shown.map((s) => s.metrics[ds.key]);
  }
  statesChart.update('none');

  loadChart.data.labels = labels;
  loadChart.data.datasets[0].data = shown.map((s) => s.metrics.serviceLoad);
  loadChart.data.datasets[1].data = shown.map(() => SERVICE_THRESHOLDS.degraded);
  loadChart.data.datasets[2].data = shown.map(() => SERVICE_THRESHOLDS.down);
  loadChart.update('none');

  updateSimulationStats(shown, history.length);
}

// Empty the charts and simulation stats (after Reset, a new network, or a new Patient Zero).
export function clearCharts() {
  showHistoryUpTo([], -1);
}

// ---------- Stats panel ----------

function updateSimulationStats(shown, totalSteps) {
  if (shown.length === 0) {
    for (const id of ['statStep', 'statBots', 'statPct', 'statPeak', 'statProximity'])
      $(id).textContent = '–';
    setServiceBadge(null);
    return;
  }

  const current = shown[shown.length - 1].metrics;
  const deviceCount = STATES.reduce((sum, s) => sum + (current[s] ?? 0), 0);
  const peak = Math.max(...shown.map((s) => s.metrics.compromised));

  $('statStep').textContent = `${shown.length - 1} / ${totalSteps - 1}`;
  $('statBots').textContent = current.compromised;
  $('statPct').textContent = `${((100 * current.compromised) / deviceCount).toFixed(1)}%`;
  $('statPeak').textContent = peak;
  $('statProximity').textContent =
    current.avgBotProximity == null ? '–' : `${current.avgBotProximity.toFixed(2)} hops`;
  setServiceBadge(current.serviceStatus);
}

function setServiceBadge(status) {
  const badge = $('statService');
  badge.textContent = status ? capitalize(status) : '–';
  badge.className = `badge ${status ?? ''}`; // CSS colors: .healthy / .degraded / .down
}

// Fill the "Network" section after a network is generated.
export function showNetworkStats(network) {
  const { stats, nodes } = network;
  const hub = nodes.reduce((best, n) => (n.degree > best.degree ? n : best), nodes[0]);

  $('statNodes').textContent = stats.nodes;
  $('statEdges').textContent = stats.edges;
  $('statAvgDegree').textContent = stats.avgDegree.toFixed(2);
  $('statDensity').textContent = stats.density.toFixed(3);
  $('statHub').textContent = hub ? `node ${hub.id} (${hub.degree} links)` : '–';
}
