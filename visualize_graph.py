#!/usr/bin/env python3
"""
Visualize the knowledge graph as an interactive HTML page.

Reads output/knowledge_graph.json and produces output/knowledge_graph.html
using D3.js force-directed graph.
"""

import json
import os


def build_html(graph):
    nodes_json = json.dumps(graph['nodes'])
    edges_json = json.dumps(graph['edges'])

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Text-to-SQL Benchmark — Knowledge Graph</title>
<style>
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    background: #0d1117;
    color: #c9d1d9;
    overflow: hidden;
  }}
  #controls {{
    position: fixed;
    top: 12px;
    left: 12px;
    z-index: 10;
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
  }}
  #controls button {{
    padding: 6px 14px;
    border: 1px solid #30363d;
    border-radius: 6px;
    background: #21262d;
    color: #c9d1d9;
    cursor: pointer;
    font-size: 13px;
  }}
  #controls button:hover {{ background: #30363d; }}
  #controls button.active {{ background: #1f6feb; border-color: #1f6feb; color: #fff; }}
  #legend {{
    position: fixed;
    top: 12px;
    right: 12px;
    z-index: 10;
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 12px 16px;
    font-size: 12px;
    line-height: 2;
  }}
  #legend .dot {{
    display: inline-block;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-right: 6px;
    vertical-align: middle;
  }}
  #legend .line {{
    display: inline-block;
    width: 20px;
    height: 3px;
    margin-right: 6px;
    vertical-align: middle;
    border-radius: 2px;
  }}
  #tooltip {{
    position: fixed;
    padding: 12px 16px;
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    font-size: 13px;
    max-width: 450px;
    pointer-events: none;
    display: none;
    z-index: 20;
    line-height: 1.6;
    box-shadow: 0 4px 12px rgba(0,0,0,0.4);
  }}
  #tooltip .tt-title {{ font-weight: 600; font-size: 15px; margin-bottom: 4px; }}
  #tooltip .tt-type {{ color: #8b949e; font-size: 11px; text-transform: uppercase; }}
  #tooltip .tt-desc {{ margin-top: 6px; color: #8b949e; }}
  #tooltip .tt-detail {{ margin-top: 4px; color: #58a6ff; font-family: monospace; font-size: 11px; }}
  #stats {{
    position: fixed;
    bottom: 12px;
    left: 12px;
    font-size: 12px;
    color: #484f58;
    z-index: 10;
  }}
  svg text {{ user-select: none; }}
</style>
</head>
<body>
<div id="controls">
  <button id="btn-columns" class="active" onclick="toggleColumns()">Columns</button>
  <button id="btn-metrics" class="active" onclick="toggleMetrics()">Metrics</button>
  <button id="btn-labels" class="active" onclick="toggleLabels()">Column Labels</button>
  <button id="btn-reset" onclick="resetView()">Reset View</button>
</div>
<div id="legend">
  <div><span class="dot" style="background:#1f6feb"></span> Table</div>
  <div><span class="dot" style="background:#8b949e"></span> Column &nbsp;<span class="dot" style="background:#8b949e;border:2px solid #f0883e;width:8px;height:8px"></span> PK &nbsp;<span class="dot" style="background:#8b949e;border:2px solid #238636;width:8px;height:8px"></span> FK</div>
  <div><span class="dot" style="background:#d29922"></span> Metric</div>
  <hr style="border-color:#30363d;margin:6px 0">
  <div><span class="line" style="background:#1f6feb"></span> Table relationship</div>
  <div><span class="line" style="background:#238636"></span> Column join</div>
  <div><span class="line" style="background:#d29922"></span> Metric uses column</div>
</div>
<div id="tooltip"></div>
<div id="stats"></div>
<svg id="graph">
  <defs>
    <marker id="arrow-join" viewBox="0 0 10 6" refX="10" refY="3" markerWidth="8" markerHeight="6" orient="auto">
      <path d="M0,0 L10,3 L0,6 Z" fill="#238636" opacity="0.7"/>
    </marker>
    <marker id="arrow-rel" viewBox="0 0 10 6" refX="10" refY="3" markerWidth="8" markerHeight="6" orient="auto">
      <path d="M0,0 L10,3 L0,6 Z" fill="#1f6feb" opacity="0.7"/>
    </marker>
    <marker id="arrow-metric" viewBox="0 0 10 6" refX="10" refY="3" markerWidth="8" markerHeight="6" orient="auto">
      <path d="M0,0 L10,3 L0,6 Z" fill="#d29922" opacity="0.7"/>
    </marker>
  </defs>
</svg>

<script src="https://d3js.org/d3.v7.min.js"></script>
<script>
const allNodes = {nodes_json};
const allEdges = {edges_json};

// Domain-based colors for table nodes (datamart-style visual grouping)
const domainColors = {{
  orders:        '#1f6feb',   // blue — core orders
  customers:     '#a371f7',   // purple — CRM
  products:      '#3fb950',   // green — catalog
  web_analytics: '#f778ba',   // pink — digital
  inventory:     '#79c0ff',   // light blue — stock
  suppliers:     '#d29922',   // gold — procurement
  logistics:     '#f0883e',   // orange — shipping
  finance:       '#da3633',   // red — accounting
  marketing:     '#f778ba',   // pink — marketing
  hr_ops:        '#56d364',   // bright green — HR & warehouse ops
  it_compliance: '#8b949e',   // gray — IT
  other:         '#484f58',
}};
const colors = {{
  table: '#1f6feb',  // fallback if no domain
  column: '#8b949e',
  metric: '#d29922',
}};
const edgeColors = {{
  HAS_COLUMN: '#30363d',
  RELATES_TO: '#1f6feb',
  JOINS_TO: '#238636',
  CALCULATED_FROM: '#d29922',
  FILTERED_BY: '#f85149',
}};
const nodeRadius = {{ table: 24, column: 8, metric: 16 }};

let showColumns = true;
let showMetrics = true;
let showColumnLabels = true;
let expandedTables = new Set();

allNodes.filter(n => n.type === 'table').forEach(n => expandedTables.add(n.name));

const width = window.innerWidth;
const height = window.innerHeight;

const svg = d3.select('#graph')
  .attr('width', width)
  .attr('height', height);

const g = svg.select('defs').node().parentNode.appendChild(document.createElementNS('http://www.w3.org/2000/svg', 'g'));
const gSel = d3.select(g);

const zoom = d3.zoom()
  .scaleExtent([0.1, 8])
  .on('zoom', (e) => gSel.attr('transform', e.transform));
svg.call(zoom);

const linkGroup = gSel.append('g');
const nodeGroup = gSel.append('g');
const labelGroup = gSel.append('g');

let simulation;
let currentTransform = d3.zoomIdentity;

function getVisibleData() {{
  let nodes = allNodes.filter(n => {{
    if (n.type === 'column') {{
      if (!showColumns) return false;
      return expandedTables.has(n.table);
    }}
    if (n.type === 'metric') return showMetrics;
    return true;
  }});

  const nodeIds = new Set(nodes.map(n => n.id));
  let edges = allEdges.filter(e => nodeIds.has(e.source || e.source.id) && nodeIds.has(e.target || e.target.id));

  return {{ nodes, edges }};
}}

function edgeMarker(d) {{
  if (d.type === 'JOINS_TO') return 'url(#arrow-join)';
  if (d.type === 'RELATES_TO') return 'url(#arrow-rel)';
  if (d.type === 'CALCULATED_FROM' || d.type === 'FILTERED_BY') return 'url(#arrow-metric)';
  return '';
}}

function render() {{
  const {{ nodes, edges }} = getVisibleData();

  const nc = nodes.filter(n => n.type === 'column').length;
  const nt = nodes.filter(n => n.type === 'table').length;
  const nm = nodes.filter(n => n.type === 'metric').length;
  document.getElementById('stats').textContent =
    `${{nt}} tables · ${{nc}} columns · ${{nm}} metrics · ${{edges.length}} edges`;

  // --- LINKS ---
  const link = linkGroup.selectAll('line').data(edges, d => (d.source.id||d.source) + (d.target.id||d.target) + d.type);
  link.exit().remove();
  const linkEnter = link.enter().append('line')
    .attr('stroke', d => edgeColors[d.type] || '#30363d')
    .attr('stroke-width', d => {{
      if (d.type === 'HAS_COLUMN') return 1;
      if (d.type === 'RELATES_TO') return 3;
      if (d.type === 'JOINS_TO') return 2.5;
      if (d.type === 'CALCULATED_FROM') return 2;
      return 1.5;
    }})
    .attr('stroke-opacity', d => {{
      if (d.type === 'HAS_COLUMN') return 0.25;
      if (d.type === 'RELATES_TO') return 0.8;
      if (d.type === 'JOINS_TO') return 0.8;
      return 0.7;
    }})
    .attr('stroke-dasharray', d => d.type === 'JOINS_TO' ? '' : '')
    .attr('marker-end', edgeMarker);
  const linkMerge = linkEnter.merge(link);

  // --- EDGE LABELS (semantic labels for RELATES_TO) ---
  const edgeLabelData = edges.filter(e => e.type === 'RELATES_TO' && e.semantic_label);
  const edgeLabel = labelGroup.selectAll('.edge-label').data(edgeLabelData, d => (d.source.id||d.source) + (d.target.id||d.target));
  edgeLabel.exit().remove();
  const edgeLabelEnter = edgeLabel.enter().append('text')
    .attr('class', 'edge-label')
    .attr('font-size', 10)
    .attr('font-weight', 500)
    .attr('fill', '#58a6ff')
    .attr('text-anchor', 'middle')
    .text(d => d.semantic_label || '');
  const edgeLabelMerge = edgeLabelEnter.merge(edgeLabel);

  // --- NODES ---
  const node = nodeGroup.selectAll('circle').data(nodes, d => d.id);
  node.exit().remove();
  const nodeEnter = node.enter().append('circle')
    .attr('r', d => nodeRadius[d.type])
    .attr('fill', d => {{
      if (d.type === 'column' && d.is_primary_key) return '#f0883e';
      if (d.type === 'column' && d.is_foreign_key) return '#238636';
      if (d.type === 'table' && d.domain) return domainColors[d.domain] || colors.table;
      return colors[d.type];
    }})
    .attr('stroke', d => {{
      if (d.type === 'table' && d.domain) return domainColors[d.domain] || '#58a6ff';
      if (d.type === 'table') return '#58a6ff';
      if (d.type === 'metric') return '#e3b341';
      return 'none';
    }})
    .attr('stroke-width', d => (d.type === 'table' || d.type === 'metric') ? 2 : 0)
    .attr('cursor', d => d.type === 'table' ? 'pointer' : 'default')
    .attr('opacity', d => d.type === 'column' ? 0.85 : 1)
    .on('click', (e, d) => {{
      if (d.type === 'table') {{
        if (expandedTables.has(d.name)) expandedTables.delete(d.name);
        else expandedTables.add(d.name);
        render();
      }}
    }})
    .on('mouseover', (e, d) => {{
      showTooltip(e, d);
      highlightConnected(d);
    }})
    .on('mousemove', moveTooltip)
    .on('mouseout', (e, d) => {{
      hideTooltip();
      unhighlight();
    }})
    .call(d3.drag()
      .on('start', dragStart)
      .on('drag', dragging)
      .on('end', dragEnd));
  const nodeMerge = nodeEnter.merge(node);

  // --- NODE LABELS ---
  const labelData = nodes.filter(n => {{
    if (n.type === 'table' || n.type === 'metric') return true;
    if (n.type === 'column' && showColumnLabels) return true;
    return false;
  }});
  const label = labelGroup.selectAll('.node-label').data(labelData, d => d.id);
  label.exit().remove();
  const labelEnter = label.enter().append('text')
    .attr('class', 'node-label')
    .attr('font-size', d => {{
      if (d.type === 'table') return 13;
      if (d.type === 'metric') return 11;
      return 9;
    }})
    .attr('font-weight', d => d.type === 'table' ? 600 : 400)
    .attr('fill', d => {{
      if (d.type === 'table') return '#e6edf3';
      if (d.type === 'metric') return '#e3b341';
      if (d.is_primary_key) return '#f0883e';
      if (d.is_foreign_key) return '#3fb950';
      return '#6e7681';
    }})
    .attr('text-anchor', d => d.type === 'column' ? 'start' : 'middle')
    .attr('dy', d => {{
      if (d.type === 'table') return -30;
      if (d.type === 'metric') return -22;
      return 3;
    }})
    .attr('dx', d => d.type === 'column' ? 12 : 0)
    .text(d => d.name);
  const labelMerge = labelEnter.merge(label);

  // --- SIMULATION ---
  // Domain cluster positions — spread datamarts across the canvas
  const domainCenters = {{
    orders:        {{ x: width * 0.5,  y: height * 0.35 }},  // center-top
    customers:     {{ x: width * 0.35, y: height * 0.3  }},  // left of orders
    products:      {{ x: width * 0.65, y: height * 0.3  }},  // right of orders
    web_analytics: {{ x: width * 0.2,  y: height * 0.45 }},  // far left
    inventory:     {{ x: width * 0.8,  y: height * 0.45 }},  // far right
    suppliers:     {{ x: width * 0.75, y: height * 0.6  }},  // right-mid
    logistics:     {{ x: width * 0.6,  y: height * 0.55 }},  // center-right
    finance:       {{ x: width * 0.35, y: height * 0.7  }},  // left-bottom
    marketing:     {{ x: width * 0.15, y: height * 0.65 }},  // far left-bottom
    hr_ops:        {{ x: width * 0.55, y: height * 0.8  }},  // center-bottom
    it_compliance: {{ x: width * 0.8,  y: height * 0.8  }},  // right-bottom
  }};
  const defaultCenter = {{ x: width / 2, y: height / 2 }};

  // For column nodes, inherit parent table's domain
  function getDomain(d) {{
    if (d.domain) return d.domain;
    if (d.type === 'column' && d.table) {{
      const parent = nodes.find(n => n.name === d.table && n.type === 'table');
      if (parent && parent.domain) return parent.domain;
    }}
    return null;
  }}

  if (simulation) simulation.stop();
  simulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(edges).id(d => d.id).distance(d => {{
      if (d.type === 'HAS_COLUMN') return 60;
      if (d.type === 'RELATES_TO') return 300;
      if (d.type === 'JOINS_TO') return 250;
      return 150;
    }}).strength(d => {{
      if (d.type === 'HAS_COLUMN') return 0.6;
      if (d.type === 'RELATES_TO') return 0.15;
      return 0.2;
    }}))
    .force('charge', d3.forceManyBody().strength(d => {{
      if (d.type === 'table') return -800;
      if (d.type === 'metric') return -400;
      return -40;
    }}))
    .force('center', d3.forceCenter(width / 2, height / 2))
    .force('collision', d3.forceCollide().radius(d => nodeRadius[d.type] + 6))
    // Domain clustering: pull tables toward their datamart center
    .force('x', d3.forceX(d => {{
      const dom = getDomain(d);
      return dom && domainCenters[dom] ? domainCenters[dom].x : width / 2;
    }}).strength(d => d.type === 'table' ? 0.12 : 0.04))
    .force('y', d3.forceY(d => {{
      const dom = getDomain(d);
      return dom && domainCenters[dom] ? domainCenters[dom].y : height / 2;
    }}).strength(d => d.type === 'table' ? 0.12 : 0.04))
    .on('tick', () => {{
      linkMerge
        .attr('x1', d => d.source.x).attr('y1', d => d.source.y)
        .attr('x2', d => d.target.x).attr('y2', d => d.target.y);
      nodeMerge.attr('cx', d => d.x).attr('cy', d => d.y);
      labelMerge.attr('x', d => d.x).attr('y', d => d.y);
      edgeLabelMerge
        .attr('x', d => (d.source.x + d.target.x) / 2)
        .attr('y', d => (d.source.y + d.target.y) / 2 - 6);
    }});
}}

function highlightConnected(d) {{
  const connectedIds = new Set();
  connectedIds.add(d.id);

  allEdges.forEach(e => {{
    const sid = e.source.id || e.source;
    const tid = e.target.id || e.target;
    if (sid === d.id) connectedIds.add(tid);
    if (tid === d.id) connectedIds.add(sid);
  }});

  nodeGroup.selectAll('circle')
    .attr('opacity', n => connectedIds.has(n.id) ? 1 : 0.1);
  labelGroup.selectAll('.node-label')
    .attr('opacity', n => connectedIds.has(n.id) ? 1 : 0.1);
  linkGroup.selectAll('line')
    .attr('stroke-opacity', e => {{
      const sid = e.source.id || e.source;
      const tid = e.target.id || e.target;
      return (sid === d.id || tid === d.id) ? 1 : 0.03;
    }});
}}

function unhighlight() {{
  nodeGroup.selectAll('circle')
    .attr('opacity', d => d.type === 'column' ? 0.85 : 1);
  labelGroup.selectAll('.node-label').attr('opacity', 1);
  linkGroup.selectAll('line')
    .attr('stroke-opacity', d => {{
      if (d.type === 'HAS_COLUMN') return 0.25;
      if (d.type === 'RELATES_TO') return 0.8;
      if (d.type === 'JOINS_TO') return 0.8;
      return 0.7;
    }});
}}

function showTooltip(e, d) {{
  const tip = document.getElementById('tooltip');
  let html = `<div class="tt-type">${{d.type}}</div>`;
  html += `<div class="tt-title">${{d.type === 'column' ? d.table + '.' + d.name : d.name}}</div>`;
  if (d.description) html += `<div class="tt-desc">${{d.description}}</div>`;
  if (d.calculation) html += `<div class="tt-detail">Calc: ${{d.calculation}}</div>`;
  if (d.filters && d.filters !== 'None') html += `<div class="tt-detail">Filter: ${{d.filters}}</div>`;
  if (d.grain) html += `<div class="tt-detail">Grain: ${{d.grain}}</div>`;
  if (d.is_primary_key) html += `<div class="tt-detail" style="color:#f0883e">Primary Key</div>`;
  if (d.fk_target) html += `<div class="tt-detail" style="color:#3fb950">FK → ${{d.fk_target}}</div>`;
  if (d.popular_values && d.popular_values.length > 0) html += `<div class="tt-detail">Top values: ${{d.popular_values.join(', ')}}</div>`;
  // Show semantic relationships for tables
  if (d.type === 'table') {{
    const rels = allEdges.filter(e => e.type === 'RELATES_TO' && (e.source === d.id || (e.source.id && e.source.id === d.id)));
    if (rels.length > 0) {{
      html += '<div style="margin-top:8px;border-top:1px solid #30363d;padding-top:6px;font-size:11px">';
      rels.forEach(r => {{
        const targetName = (r.target.name || r.target).replace('table:', '');
        html += `<div style="color:#58a6ff">--[${{r.semantic_label}}]--> ${{targetName}} <span style="color:#484f58">(${{r.cardinality}})</span></div>`;
      }});
      html += '</div>';
    }}
  }}
  tip.innerHTML = html;
  tip.style.display = 'block';
}}
function moveTooltip(e) {{
  const tip = document.getElementById('tooltip');
  tip.style.left = (e.clientX + 16) + 'px';
  tip.style.top = (e.clientY + 16) + 'px';
}}
function hideTooltip() {{ document.getElementById('tooltip').style.display = 'none'; }}

function dragStart(e, d) {{
  if (!e.active) simulation.alphaTarget(0.3).restart();
  d.fx = d.x; d.fy = d.y;
}}
function dragging(e, d) {{ d.fx = e.x; d.fy = e.y; }}
function dragEnd(e, d) {{
  if (!e.active) simulation.alphaTarget(0);
  d.fx = null; d.fy = null;
}}

function toggleColumns() {{
  showColumns = !showColumns;
  document.getElementById('btn-columns').classList.toggle('active');
  if (!showColumns) expandedTables.clear();
  else allNodes.filter(n => n.type === 'table').forEach(n => expandedTables.add(n.name));
  render();
}}
function toggleMetrics() {{
  showMetrics = !showMetrics;
  document.getElementById('btn-metrics').classList.toggle('active');
  render();
}}
function toggleLabels() {{
  showColumnLabels = !showColumnLabels;
  document.getElementById('btn-labels').classList.toggle('active');
  render();
}}
function resetView() {{
  svg.transition().duration(500).call(zoom.transform, d3.zoomIdentity);
  expandedTables.clear();
  allNodes.filter(n => n.type === 'table').forEach(n => expandedTables.add(n.name));
  showColumns = true; showMetrics = true; showColumnLabels = true;
  document.getElementById('btn-columns').classList.add('active');
  document.getElementById('btn-metrics').classList.add('active');
  document.getElementById('btn-labels').classList.add('active');
  render();
}}

render();
</script>
</body>
</html>"""


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(base_dir, 'output')

    graph_path = os.path.join(output_dir, 'knowledge_graph.json')
    with open(graph_path) as f:
        graph = json.load(f)

    html = build_html(graph)

    html_path = os.path.join(output_dir, 'knowledge_graph.html')
    with open(html_path, 'w') as f:
        f.write(html)

    print(f"Generated: {html_path}")


if __name__ == '__main__':
    main()
