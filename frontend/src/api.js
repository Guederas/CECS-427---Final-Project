// Fetches network and simulation data, from the backend API or from local mock data.
// Set USE_MOCK = false once the backend endpoints are running.
const USE_MOCK = false;

// ---------- Service-load settings (mock only; the backend will own these later) ----------
const LEGIT_LOAD = 20; // normal traffic, % of capacity
const LOAD_PER_BOT = 2; // extra load each bot adds, % of capacity
const DEGRADED_AT = 70; // load % where the service becomes "degraded"
const DOWN_AT = 100; // load % where the service goes "down"

// Seeded random number generator (mulberry32), so the same seed gives the same results.
// Source: public-domain snippet by Tommy Ettinger — cite it in the README.
function makeRng(seed) {
  let a = seed >>> 0;
  return function () {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Random (Erdős–Rényi style) graph: each pair of nodes is connected with probability p.
function mockNetwork({ nodeCount = 50, avgDegree = 4, seed = 42 } = {}) {
  const rand = makeRng(seed);
  const p = avgDegree / (nodeCount - 1);
  const degree = new Array(nodeCount).fill(0);
  const edges = [];

  for (let i = 0; i < nodeCount; i++) {
    for (let j = i + 1; j < nodeCount; j++) {
      if (rand() < p) {
        edges.push({ source: String(i), target: String(j) });
        degree[i]++;
        degree[j]++;
      }
    }
  }

  const nodes = degree.map((d, i) => ({ id: String(i), degree: d }));

  return {
    nodes,
    edges,
    stats: {
      nodes: nodeCount,
      edges: edges.length,
      avgDegree: (2 * edges.length) / nodeCount,
      density: (2 * edges.length) / (nodeCount * (nodeCount - 1)),
    },
  };
}

// Map of node id -> list of neighbor ids.
function buildAdjacency(network) {
  const adj = new Map(network.nodes.map((n) => [n.id, []]));
  for (const e of network.edges) {
    adj.get(e.source).push(e.target);
    adj.get(e.target).push(e.source);
  }
  return adj;
}

// Average hops from each vulnerable node to its nearest bot (multi-source BFS).
function averageBotProximity(adj, states) {
  const dist = new Map();
  const queue = [];
  for (const [id, state] of states) {
    if (state === 'compromised') {
      dist.set(id, 0);
      queue.push(id);
    }
  }
  for (let i = 0; i < queue.length; i++) {
    const current = queue[i];
    for (const nb of adj.get(current)) {
      if (!dist.has(nb)) {
        dist.set(nb, dist.get(current) + 1);
        queue.push(nb);
      }
    }
  }
  let total = 0;
  let count = 0;
  for (const [id, state] of states) {
    if (state === 'vulnerable' && dist.has(id)) {
      total += dist.get(id);
      count++;
    }
  }
  return count ? total / count : null;
}

// One entry of the history array, in the agreed JSON shape.
function snapshot(step, states, adj) {
  const counts = { vulnerable: 0, compromised: 0, patched: 0, quarantined: 0 };
  const nodes = [];
  for (const [id, state] of states) {
    nodes.push({ id, state });
    counts[state]++;
  }

  const serviceLoad = LEGIT_LOAD + counts.compromised * LOAD_PER_BOT;
  let serviceStatus = 'healthy';
  if (serviceLoad >= DOWN_AT) serviceStatus = 'down';
  else if (serviceLoad >= DEGRADED_AT) serviceStatus = 'degraded';

  return {
    step,
    nodes,
    metrics: {
      ...counts,
      serviceLoad,
      serviceStatus,
      avgBotProximity: averageBotProximity(adj, states),
    },
  };
}

// Simple spread model. All changes for a step are computed from the OLD states,
// then applied together, so a newly infected node can't infect others in the same step.
function mockSimulation(
  network,
  { patientZero, infectionProb = 0.25, recoveryProb = 0.05, maxSteps = 50, seed = 42 } = {},
) {
  const rand = makeRng(seed + 1);
  const adj = buildAdjacency(network);

  let states = new Map(network.nodes.map((n) => [n.id, 'vulnerable']));
  states.set(String(patientZero), 'compromised');

  const history = [snapshot(0, states, adj)];

  for (let step = 1; step <= maxSteps; step++) {
    const next = new Map(states);
    for (const [id, state] of states) {
      if (state !== 'compromised') continue;
      for (const nb of adj.get(id)) {
        if (states.get(nb) === 'vulnerable' && rand() < infectionProb) {
          next.set(nb, 'compromised');
        }
      }
      if (rand() < recoveryProb) next.set(id, 'patched');
    }
    states = next;
    history.push(snapshot(step, states, adj));
    if (history[history.length - 1].metrics.compromised === 0) break; // outbreak is over
  }

  return { history, summary: summarize(history) };
}

function summarize(history) {
  let peakBots = 0;
  let timeToPeak = 0;
  const everCompromised = new Set();
  for (const snap of history) {
    if (snap.metrics.compromised > peakBots) {
      peakBots = snap.metrics.compromised;
      timeToPeak = snap.step;
    }
    for (const n of snap.nodes) if (n.state === 'compromised') everCompromised.add(n.id);
  }
  return {
    peakBots,
    timeToPeak,
    everCompromisedPct: everCompromised.size / history[0].nodes.length,
    duration: history.length - 1,
  };
}

// ---------- Real backend calls ----------
async function postJson(url, body) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    // The backend explains bad input as {"detail": "..."}; show that when it's there.
    let detail = `status ${res.status}`;
    try {
      const data = await res.json();
      if (data && data.detail) detail = data.detail;
    } catch {
      // not JSON: keep the status code
    }
    throw new Error(`${url}: ${detail}`);
  }
  return res.json();
}

// ---------- What the rest of the frontend imports ----------
export async function getNetwork(params) {
  if (USE_MOCK) return mockNetwork(params);
  return postJson('/api/network', params);
}

export async function runSimulation(network, params) {
  if (USE_MOCK) return mockSimulation(network, params);
  return postJson('/api/simulation', { ...params, nodes: network.nodes, edges: network.edges });
}

// Run many trials for each defense and get averaged results (backend only).
//   defenses: list of defense names, e.g. ['none', 'random_patching', ...]
//   trials:   simulations per defense
export async function runExperiment(params, defenses, trials) {
  if (USE_MOCK) {
    // The mock ignores defenses, so every bar would be identical. Say so instead.
    throw new Error(
      'Defense comparison needs the backend. Set USE_MOCK = false in api.js and start the backend.',
    );
  }
  return postJson('/api/experiment', { ...params, defenses, trials });
}
