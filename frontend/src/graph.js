// Creates and updates the interactive Cytoscape.js network visualization.
import cytoscape from 'cytoscape';

// One color per device state. Change these to restyle the whole graph.
export const STATE_COLORS = {
  vulnerable: '#9ca3af', // gray
  compromised: '#dc2626', // red
  patched: '#16a34a', // green
  quarantined: '#7c3aed', // purple
};

let cy = null;
let patientZero = null;
let onPatientZeroChange = () => {};

// Call once when the page loads.
//   onSelect:  function called with the node id whenever Patient Zero changes
export function initGraph(container, { onSelect } = {}) {
  if (onSelect) onPatientZeroChange = onSelect;

  cy = cytoscape({
    container,
    minZoom: 0.2,
    maxZoom: 4,
    style: [
      {
        selector: 'node',
        style: {
          'background-color': STATE_COLORS.vulnerable,
          width: 'data(size)',
          height: 'data(size)',
          'border-width': 1,
          'border-color': '#ffffff',
        },
      },
      // The color follows each node's "state" data field.
      {
        selector: 'node[state = "compromised"]',
        style: { 'background-color': STATE_COLORS.compromised },
      },
      { selector: 'node[state = "patched"]', style: { 'background-color': STATE_COLORS.patched } },
      {
        selector: 'node[state = "quarantined"]',
        style: { 'background-color': STATE_COLORS.quarantined },
      },
      {
        selector: 'node.patient-zero',
        style: {
          'border-width': 4,
          'border-color': '#111827',
          label: 'Patient Zero',
          'font-size': 10,
          'text-valign': 'top',
          'text-margin-y': -4,
        },
      },
      {
        selector: 'edge',
        style: { width: 1, 'line-color': '#d1d5db', 'curve-style': 'haystack' },
      },
      // Connections of quarantined devices are drawn faded and dashed (cut off).
      {
        selector: 'edge.cut',
        style: { 'line-style': 'dashed', opacity: 0.25 },
      },
    ],
  });

  // Clicking (or tapping) a node makes it Patient Zero.
  cy.on('tap', 'node', (evt) => setPatientZero(evt.target.id()));

  return cy;
}

// Draw a new network: { nodes: [{id, degree}], edges: [{source, target}] }.
// The layout runs only here, so node positions stay fixed during a simulation.
export function drawNetwork(network) {
  const maxDegree = Math.max(1, ...network.nodes.map((n) => n.degree ?? 0));

  const nodes = network.nodes.map((n) => ({
    group: 'nodes',
    data: {
      id: String(n.id),
      degree: n.degree ?? 0,
      state: 'vulnerable',
      size: 12 + 20 * ((n.degree ?? 0) / maxDegree), // hubs are drawn bigger
    },
  }));
  const edges = network.edges.map((e, i) => ({
    group: 'edges',
    data: { id: `e${i}`, source: String(e.source), target: String(e.target) },
  }));

  cy.elements().remove();
  cy.add([...nodes, ...edges]);
  patientZero = null;

  // "cose" spreads connected nodes apart. Fewer iterations on big graphs keeps it fast
  // (about 2 seconds at 500 nodes instead of 6).
  cy.layout({
    name: 'cose',
    animate: false,
    padding: 20,
    numIter: network.nodes.length > 200 ? 250 : 1000,
  }).run();
  cy.fit(undefined, 20);
}

// Recolor nodes from one history step: { nodes: [{id, state}] }. Positions never change.
export function updateStates(snapshot) {
  cy.batch(() => {
    for (const n of snapshot.nodes) {
      cy.getElementById(String(n.id)).data('state', n.state);
    }
    cy.edges().removeClass('cut');
    cy.nodes('[state = "quarantined"]').connectedEdges().addClass('cut');
  });
}

// Put every node back to "vulnerable" (keeps the layout and Patient Zero).
export function resetStates() {
  cy.batch(() => {
    cy.nodes().data('state', 'vulnerable');
    cy.edges().removeClass('cut');
  });
}

export function setPatientZero(id) {
  if (patientZero) cy.getElementById(patientZero).removeClass('patient-zero');
  patientZero = String(id);
  cy.getElementById(patientZero).addClass('patient-zero');
  onPatientZeroChange(patientZero);
}

export function getPatientZero() {
  return patientZero;
}
