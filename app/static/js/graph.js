let network = null;
let freeMode = false;
let lastData = null;

const STEP_STYLES = {
  start:    { color: { background: '#198754', border: '#146c43' }, font: { color: '#fff' }, shape: 'ellipse' },
  end:      { color: { background: '#dc3545', border: '#b02a37' }, font: { color: '#fff' }, shape: 'ellipse' },
  decision: { color: { background: '#ffc107', border: '#d39e00' }, font: { color: '#212529' }, shape: 'diamond' },
  task:     { color: { background: '#0d6efd', border: '#0a58ca' }, font: { color: '#fff' }, shape: 'box' },
};

function initGraph(workflowId) {
  fetch(`/api/workflows/${workflowId}/graph`)
    .then(r => r.json())
    .then(data => { lastData = data; renderGraph(data, false); });
}

// Compute node positions using dagre, which correctly handles nodes with
// multiple incoming edges (true DAGs, not just trees).
function computeDagreLayout(nodes, edges) {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: 'LR', nodesep: 70, ranksep: 160, marginx: 50, marginy: 50 });
  g.setDefaultEdgeLabel(() => ({}));

  nodes.forEach(n => g.setNode(String(n.id), { width: 130, height: 44 }));
  edges.forEach(e => {
    try { g.setEdge(String(e.from), String(e.to)); } catch (_) {}
  });

  dagre.layout(g);

  const pos = {};
  g.nodes().forEach(id => {
    const n = g.node(id);
    if (n) pos[id] = { x: n.x, y: n.y };
  });
  return pos;
}

function buildNodes(data, positions) {
  return new vis.DataSet(
    data.nodes.map(n => {
      const style = STEP_STYLES[n.group] || STEP_STYLES.task;
      const entry = {
        id: n.id,
        label: n.label,
        title: n.title || undefined,
        shape: style.shape,
        color: style.color,
        font: { ...style.font, size: 13, face: 'system-ui, sans-serif' },
        margin: { top: 8, bottom: 8, left: 12, right: 12 },
        borderWidth: 2,
        borderWidthSelected: 3,
      };
      const p = positions?.[String(n.id)];
      if (p) { entry.x = p.x; entry.y = p.y; }
      return entry;
    })
  );
}

function buildEdges(data) {
  return new vis.DataSet(
    data.edges.map(e => ({
      id: e.id,
      from: e.from,
      to: e.to,
      label: e.label || undefined,
      title: e.title || undefined,
      arrows: { to: { enabled: true, scaleFactor: 0.7 } },
      color: { color: '#6c757d', highlight: '#0d6efd' },
      font: { size: 11, color: '#495057', align: 'middle' },
      smooth: { type: 'curvedCW', roundness: 0.15 },
      width: 2,
      selectionWidth: 3,
    }))
  );
}

function renderGraph(data, free) {
  const container = document.getElementById('dag-container');
  const positions = free ? null : computeDagreLayout(data.nodes, data.edges);

  const options = {
    layout: { hierarchical: { enabled: false } },
    physics: {
      enabled: free,
      barnesHut: { gravitationalConstant: -3000, springLength: 180 },
      stabilization: { iterations: 150 },
    },
    interaction: { hover: true, tooltipDelay: 150, zoomView: true, dragView: true },
  };

  network = new vis.Network(
    container,
    { nodes: buildNodes(data, positions), edges: buildEdges(data) },
    options
  );

  if (free) {
    network.once('stabilizationIterationsDone', () => {
      network.setOptions({ physics: { enabled: false } });
      fitGraph();
    });
  }
}

function fitGraph() {
  if (network) network.fit({ animation: { duration: 400, easingFunction: 'easeInOutQuad' } });
}

function toggleLayout() {
  if (!lastData) return;
  freeMode = !freeMode;
  document.getElementById('layoutBtn').title = freeMode ? 'Switch to DAG layout' : 'Switch to free layout';
  renderGraph(lastData, freeMode);
  if (!freeMode) setTimeout(fitGraph, 100);
}
