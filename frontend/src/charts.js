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
let comparisonChart = null;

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

  initComparisonChart();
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
  // Only the real backend sends these two; the mock leaves them out.
  $('statComponents').textContent = stats.components ?? '–';
  $('statLargest').textContent =
    stats.largestComponent == null ? '–' : `${stats.largestComponent} devices`;
}

// ---------- Run result (shown once a run reaches its last step) ----------

const STOP_REASONS = {
  contained: 'Contained',
  stalled: 'Stalled (bots left, no spread)',
  max_steps: 'Hit max steps',
};
const RESULT_IDS = [
  'statOutcome',
  'statTimeToPeak',
  'statContainment',
  'statEverPct',
  'statDowntime',
];

export function showRunSummary(summary) {
  if (!summary) return clearRunSummary();
  const steps = (n) => (n == null ? '–' : `step ${n}`);
  $('statOutcome').textContent = STOP_REASONS[summary.stopReason] ?? summary.stopReason ?? '–';
  $('statTimeToPeak').textContent = steps(summary.timeToPeak);
  $('statContainment').textContent =
    summary.timeToContainment == null ? 'not contained' : steps(summary.timeToContainment);
  $('statEverPct').textContent =
    summary.everCompromisedPct == null ? '–' : `${(100 * summary.everCompromisedPct).toFixed(1)}%`;
  $('statDowntime').textContent =
    summary.serviceDowntime == null ? '–' : `${summary.serviceDowntime} steps`;
}

export function clearRunSummary() {
  for (const id of RESULT_IDS) $(id).textContent = '–';
}

// ---------- Defense comparison (many trials per defense, from /api/experiment) ----------

const DEFENSE_LABELS = {
  none: 'No defense',
  random_patching: 'Random patching',
  targeted_patching: 'Targeted patching',
  quarantine: 'Quarantine',
  targeted_cleanup: 'Targeted cleanup',
};

// How to read each measure from one result row, and how to label it.
const COMPARISON_METRICS = {
  peakBots: { label: 'Peak bots (mean)', value: (r) => r.peakBots?.mean, unit: '' },
  everCompromisedPct: {
    label: '% ever compromised (mean)',
    value: (r) => 100 * r.everCompromisedPct?.mean,
    unit: '%',
  },
  serviceDowntime: {
    label: 'Service downtime, steps (mean)',
    value: (r) => r.serviceDowntime?.mean,
    unit: '',
  },
  timeToPeak: { label: 'Time to peak, steps (mean)', value: (r) => r.timeToPeak?.mean, unit: '' },
  defenseSuccessRate: {
    label: 'Trials better than no defense (%)',
    value: (r) => r.defenseSuccessRate,
    unit: '%',
  },
};

let lastExperiment = null;

function initComparisonChart() {
  const options = baseOptions('Defense comparison', '');
  options.interaction = { mode: 'nearest', intersect: true };
  options.scales.x.title.text = 'Defense';
  options.plugins.legend = { display: false };
  options.plugins.tooltip = {
    callbacks: {
      // Show the spread across trials, not just the mean.
      afterLabel: (ctx) => {
        const row = lastExperiment?.results[ctx.dataIndex];
        const stat = row?.[ctx.chart.$metric];
        if (!stat || typeof stat !== 'object') return '';
        const scale = ctx.chart.$metric === 'everCompromisedPct' ? 100 : 1;
        return `median ${(scale * stat.median).toFixed(1)}, std ${(scale * stat.std).toFixed(1)}`;
      },
    },
  };
  comparisonChart = new Chart($('comparisonChart'), {
    type: 'bar',
    data: { labels: [], datasets: [{ data: [], backgroundColor: [], borderRadius: 4 }] },
    options,
  });
}

// Draw (or redraw for another measure) the bars from an /api/experiment response.
export function showComparison(experiment, metric) {
  lastExperiment = experiment;
  const m = COMPARISON_METRICS[metric] ?? COMPARISON_METRICS.peakBots;
  const rows = experiment?.results ?? [];

  comparisonChart.$metric = metric;
  comparisonChart.data.labels = rows.map((r) => DEFENSE_LABELS[r.defense] ?? r.defense);
  comparisonChart.data.datasets[0].label = m.label;
  comparisonChart.data.datasets[0].data = rows.map((r) => m.value(r) ?? 0);
  // "No defense" is the baseline, so it's drawn gray; the defenses are blue.
  comparisonChart.data.datasets[0].backgroundColor = rows.map((r) =>
    r.defense === 'none' ? '#9ca3af' : '#2563eb',
  );
  comparisonChart.options.plugins.title.text = experiment
    ? `Defense comparison: ${m.label}, ${experiment.trials} trials each`
    : 'Defense comparison';
  comparisonChart.options.scales.y.title = { display: true, text: m.label };
  comparisonChart.update('none');
}

// Redraw the last comparison with a different measure (no new request).
export function changeComparisonMetric(metric) {
  if (lastExperiment) showComparison(lastExperiment, metric);
}
