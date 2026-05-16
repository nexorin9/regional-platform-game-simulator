/**
 * Frontend App for Regional Platform Game Simulator
 * 区域平台数据博弈透明度预测器 - 前端可视化
 */

// API Base URL
const API_BASE = '';

// Global state
let currentData = {
  timeline: null,
  cascade: null,
  heatmap: null
};

// DOM Elements
const networkSelect = document.getElementById('networkSelect');
const maxRoundsInput = document.getElementById('maxRounds');
const runSimBtn = document.getElementById('runSimBtn');
const exportBtn = document.getElementById('exportBtn');
const statusText = document.getElementById('statusText');
const tooltip = document.getElementById('tooltip');

// Tooltip helper
function showTooltip(event, content) {
  tooltip.innerHTML = content;
  tooltip.style.display = 'block';
  tooltip.style.left = (event.pageX + 10) + 'px';
  tooltip.style.top = (event.pageY - 10) + 'px';
}

function hideTooltip() {
  tooltip.style.display = 'none';
}

// Status update
function setStatus(message, isError = false) {
  statusText.textContent = message;
  statusText.style.color = isError ? '#f87171' : '#64748b';
}

// API calls
async function fetchTransparencyTimeline(network, maxRounds) {
  const response = await fetch(`${API_BASE}/api/transparency-timeline?network=${network}&maxRounds=${maxRounds}`);
  if (!response.ok) throw new Error('Failed to fetch timeline');
  return response.json();
}

async function fetchCascadeGraph(network) {
  const response = await fetch(`${API_BASE}/api/cascade-graph?network=${network}`);
  if (!response.ok) throw new Error('Failed to fetch cascade graph');
  return response.json();
}

async function fetchSweepHeatmap() {
  const response = await fetch(`${API_BASE}/api/sweep-heatmap?paramX=platform_subsidy_factor&valuesX=0.1,0.2,0.3,0.4,0.5&paramY=competition_bonus&valuesY=0.4,0.6,0.8,1.0,1.2`);
  if (!response.ok) throw new Error('Failed to fetch heatmap');
  return response.json();
}

// Render Timeline
function renderTimeline(data) {
  const container = document.getElementById('timelineBody');
  container.innerHTML = '';

  if (!data || !data.rounds || data.rounds.length === 0) {
    container.innerHTML = '<span class="error">无数据</span>';
    return;
  }

  const width = container.clientWidth;
  const height = container.clientHeight;
  const margin = { top: 20, right: 30, bottom: 40, left: 50 };

  const svg = d3.select(container)
    .append('svg')
    .attr('viewBox', `0 0 ${width} ${height}`);

  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;

  const g = svg.append('g')
    .attr('transform', `translate(${margin.left},${margin.top})`);

  // Scales
  const xScale = d3.scaleLinear()
    .domain([0, d3.max(data.rounds) || 50])
    .range([0, innerWidth]);

  const yScale = d3.scaleLinear()
    .domain([0, 1])
    .range([innerHeight, 0]);

  // Color scale for hospitals
  const colorScale = d3.scaleOrdinal(d3.schemeCategory10);

  // Axes
  g.append('g')
    .attr('transform', `translate(0,${innerHeight})`)
    .call(d3.axisBottom(xScale).ticks(10))
    .attr('class', 'axis');

  g.append('g')
    .call(d3.axisLeft(yScale).ticks(5))
    .attr('class', 'axis');

  // Axis labels
  g.append('text')
    .attr('class', 'axis-label')
    .attr('x', innerWidth / 2)
    .attr('y', innerHeight + 35)
    .attr('text-anchor', 'middle')
    .text('轮次');

  g.append('text')
    .attr('class', 'axis-label')
    .attr('transform', 'rotate(-90)')
    .attr('x', -innerHeight / 2)
    .attr('y', -40)
    .attr('text-anchor', 'middle')
    .text('透明度');

  // Lines
  if (data.hospitalTransparencies && data.hospitalTransparencies.length > 0) {
    data.hospitalTransparencies.forEach((hospital, i) => {
      const line = d3.line()
        .x((d, j) => xScale(data.rounds[j]))
        .y(d => yScale(d))
        .curve(d3.curveMonotoneX);

      g.append('path')
        .datum(hospital.transparencies)
        .attr('fill', 'none')
        .attr('stroke', colorScale(i))
        .attr('stroke-width', 2)
        .attr('d', line)
        .on('mouseover', function(event) {
          showTooltip(event, `${hospital.hospitalName}: ${hospital.transparencies[hospital.transparencies.length - 1]?.toFixed(3) || 'N/A'}`);
        })
        .on('mouseout', hideTooltip);
    });

    // Legend
    const legend = svg.append('g')
      .attr('transform', `translate(${margin.left + 10}, ${margin.top + 10})`);

    data.hospitalTransparencies.forEach((hospital, i) => {
      const legendRow = legend.append('g')
        .attr('transform', `translate(0, ${i * 18})`);

      legendRow.append('line')
        .attr('x1', 0)
        .attr('y1', 0)
        .attr('x2', 15)
        .attr('y2', 0)
        .attr('stroke', colorScale(i))
        .attr('stroke-width', 2);

      legendRow.append('text')
        .attr('x', 20)
        .attr('y', 4)
        .attr('font-size', '10px')
        .attr('fill', '#94a3b8')
        .text(hospital.hospitalName);
    });
  }
}

// Render Cascade Graph (simplified force-directed)
function renderCascadeGraph(data) {
  const container = document.getElementById('cascadeBody');
  container.innerHTML = '';

  if (!data || !data.nodes || data.nodes.length === 0) {
    container.innerHTML = '<span class="loading">无 cascade 数据（需要先运行仿真触发 cascade）</span>';
    return;
  }

  const width = container.clientWidth;
  const height = container.clientHeight;

  const svg = d3.select(container)
    .append('svg')
    .attr('viewBox', `0 0 ${width} ${height}`);

  const g = svg.append('g');

  // Color scale based on severity
  const colorScale = d3.scaleSequential(d3.interpolateRgb('#22c55e', '#ef4444'))
    .domain([0, 1]);

  // Size scale based on trigger round
  const sizeScale = d3.scaleLinear()
    .domain([0, 50])
    .range([8, 20]);

  // Create force simulation
  const simulation = d3.forceSimulation(data.nodes)
    .force('link', d3.forceLink(data.edges).id(d => d.id).distance(80))
    .force('charge', d3.forceManyBody().strength(-200))
    .force('center', d3.forceCenter(width / 2, height / 2))
    .force('collision', d3.forceCollide().radius(25));

  // Draw edges
  const links = g.append('g')
    .selectAll('line')
    .data(data.edges)
    .join('line')
    .attr('stroke', '#334155')
    .attr('stroke-width', d => Math.sqrt(d.weight || 1) * 2);

  // Draw nodes
  const nodes = g.append('g')
    .selectAll('circle')
    .data(data.nodes)
    .join('circle')
    .attr('r', d => sizeScale(d.triggerRound || 0))
    .attr('fill', d => colorScale(d.severity || 0))
    .attr('stroke', '#0f172a')
    .attr('stroke-width', 2)
    .call(d3.drag()
      .on('start', (event, d) => {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
      })
      .on('drag', (event, d) => {
        d.fx = event.x;
        d.fy = event.y;
      })
      .on('end', (event, d) => {
        if (!event.active) simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
      }))
    .on('mouseover', function(event, d) {
      showTooltip(event, `<strong>${d.name}</strong><br>触发轮次: ${d.triggerRound || 'N/A'}<br>严重程度: ${((d.severity || 0) * 100).toFixed(1)}%`);
    })
    .on('mouseout', hideTooltip);

  // Labels
  const labels = g.append('g')
    .selectAll('text')
    .data(data.nodes)
    .join('text')
    .attr('font-size', '10px')
    .attr('fill', '#94a3b8')
    .attr('text-anchor', 'middle')
    .attr('dy', 25)
    .text(d => d.name);

  // Update positions on tick
  simulation.on('tick', () => {
    links
      .attr('x1', d => d.source.x)
      .attr('y1', d => d.source.y)
      .attr('x2', d => d.target.x)
      .attr('y2', d => d.target.y);

    nodes
      .attr('cx', d => d.x)
      .attr('cy', d => d.y);

    labels
      .attr('x', d => d.x)
      .attr('y', d => d.y);
  });
}

// Render Heatmap
function renderHeatmap(data) {
  const container = document.getElementById('heatmapBody');
  container.innerHTML = '';

  if (!data || !data.matrix || data.matrix.length === 0) {
    container.innerHTML = '<span class="error">无数据</span>';
    return;
  }

  const width = container.clientWidth;
  const height = container.clientHeight;
  const margin = { top: 30, right: 50, bottom: 50, left: 60 };

  const innerWidth = width - margin.left - margin.right;
  const innerHeight = height - margin.top - margin.bottom;

  const svg = d3.select(container)
    .append('svg')
    .attr('viewBox', `0 0 ${width} ${height}`);

  const g = svg.append('g')
    .attr('transform', `translate(${margin.left},${margin.top})`);

  // Flatten matrix for color scale
  const allValues = data.matrix.flat();
  const minVal = d3.min(allValues) || 0;
  const maxVal = d3.max(allValues) || 1;

  // Color scale
  const colorScale = d3.scaleSequential(d3.interpolateRdYlGn)
    .domain([minVal, maxVal]);

  // Cell dimensions
  const cellWidth = innerWidth / data.valuesX.length;
  const cellHeight = innerHeight / data.valuesY.length;

  // Draw cells
  data.valuesY.forEach((yVal, i) => {
    data.valuesX.forEach((xVal, j) => {
      const value = data.matrix[i]?.[j] ?? 0;
      g.append('rect')
        .attr('x', j * cellWidth)
        .attr('y', i * cellHeight)
        .attr('width', cellWidth - 2)
        .attr('height', cellHeight - 2)
        .attr('fill', colorScale(value))
        .attr('rx', 3)
        .on('mouseover', function(event) {
          showTooltip(event, `<strong>${data.paramX}=${xVal}, ${data.paramY}=${yVal}</strong><br>均衡透明度: ${value.toFixed(4)}`);
        })
        .on('mouseout', hideTooltip);
    });
  });

  // X axis
  g.append('g')
    .attr('transform', `translate(0,${innerHeight})`)
    .call(d3.axisBottom(d3.scaleLinear().domain([data.valuesX[0], data.valuesX[data.valuesX.length - 1]]).range([0, innerWidth])))
    .attr('class', 'axis');

  // Y axis
  g.append('g')
    .call(d3.axisLeft(d3.scaleLinear().domain([data.valuesY[0], data.valuesY[data.valuesY.length - 1]]).range([0, innerHeight])))
    .attr('class', 'axis');

  // Axis labels
  g.append('text')
    .attr('class', 'axis-label')
    .attr('x', innerWidth / 2)
    .attr('y', innerHeight + 40)
    .attr('text-anchor', 'middle')
    .text(data.paramX);

  g.append('text')
    .attr('class', 'axis-label')
    .attr('transform', 'rotate(-90)')
    .attr('x', -innerHeight / 2)
    .attr('y', -45)
    .attr('text-anchor', 'middle')
    .text(data.paramY);

  // Color legend
  const legendWidth = 15;
  const legendHeight = innerHeight;

  const legendScale = d3.scaleLinear()
    .domain([minVal, maxVal])
    .range([legendHeight, 0]);

  const legendG = g.append('g')
    .attr('transform', `translate(${innerWidth + 20}, 0)`);

  const defs = svg.append('defs');
  const gradient = defs.append('linearGradient')
    .attr('id', 'heatmap-gradient')
    .attr('x1', '0%')
    .attr('x2', '0%')
    .attr('y1', '100%')
    .attr('y2', '0%');

  // Create gradient stops
  const numStops = 10;
  for (let i = 0; i <= numStops; i++) {
    const t = i / numStops;
    const value = minVal + t * (maxVal - minVal);
    gradient.append('stop')
      .attr('offset', `${t * 100}%`)
      .attr('stop-color', colorScale(value));
  }

  legendG.append('rect')
    .attr('width', legendWidth)
    .attr('height', legendHeight)
    .attr('fill', 'url(#heatmap-gradient)')
    .attr('rx', 3);

  legendG.append('g')
    .attr('transform', `translate(${legendWidth + 5}, 0)`)
    .call(d3.axisRight(legendScale).ticks(5))
    .attr('class', 'axis');
}

// Render Stats Panel
function renderStats(data) {
  const container = document.getElementById('statsBody');

  if (!data || !data.timeline) {
    container.innerHTML = '<span class="error">无数据</span>';
    return;
  }

  const timeline = data.timeline;
  const lastRoundIdx = (timeline.rounds?.length || 1) - 1;
  const hospitals = timeline.hospitalTransparencies || [];

  // Calculate stats
  const finalTransparencies = hospitals.map(h => h.transparencies?.[lastRoundIdx] || 0);
  const avgTransparency = finalTransparencies.reduce((a, b) => a + b, 0) / finalTransparencies.length || 0;
  const minTransparency = d3.min(finalTransparencies) || 0;
  const maxTransparency = d3.max(finalTransparencies) || 0;

  // Cascade stats
  const cascade = data.cascade || { nodes: [], edges: [] };

  let html = `
    <div style="text-align: left; padding: 10px;">
      <h3 style="color: #38bdf8; margin-bottom: 15px;">仿真结果统计</h3>
      <table style="width: 100%; border-collapse: collapse;">
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">仿真轮次</td>
          <td style="padding: 8px 0; text-align: right; color: #e2e8f0;">${timeline.rounds?.length || 0}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">收敛轮次</td>
          <td style="padding: 8px 0; text-align: right; color: #e2e8f0;">${timeline.convergenceRound || '未收敛'}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">医院数量</td>
          <td style="padding: 8px 0; text-align: right; color: #e2e8f0;">${hospitals.length}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">平均透明度</td>
          <td style="padding: 8px 0; text-align: right; color: #22c55e;">${avgTransparency.toFixed(4)}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">最低透明度</td>
          <td style="padding: 8px 0; text-align: right; color: #f87171;">${minTransparency.toFixed(4)}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">最高透明度</td>
          <td style="padding: 8px 0; text-align: right; color: #22c55e;">${maxTransparency.toFixed(4)}</td>
        </tr>
        <tr style="border-bottom: 1px solid #334155;">
          <td style="padding: 8px 0; color: #94a3b8;">Cascade 节点</td>
          <td style="padding: 8px 0; text-align: right; color: #f59e0b;">${cascade.nodes?.length || 0}</td>
        </tr>
        <tr>
          <td style="padding: 8px 0; color: #94a3b8;">Cascade 边</td>
          <td style="padding: 8px 0; text-align: right; color: #f59e0b;">${cascade.edges?.length || 0}</td>
        </tr>
      </table>
    </div>
  `;

  container.innerHTML = html;
}

// Main run simulation function
async function runSimulation() {
  const network = networkSelect.value;
  const maxRounds = parseInt(maxRoundsInput.value) || 50;

  runSimBtn.disabled = true;
  setStatus('运行中...');

  try {
    // Fetch all data
    const [timeline, cascade, heatmap] = await Promise.all([
      fetchTransparencyTimeline(network, maxRounds),
      fetchCascadeGraph(network),
      fetchSweepHeatmap()
    ]);

    currentData = { timeline, cascade, heatmap };

    // Render all visualizations
    renderTimeline(timeline);
    renderCascadeGraph(cascade);
    renderHeatmap(heatmap);
    renderStats(currentData);

    setStatus(`完成 (${timeline.rounds?.length || 0} 轮)`);
  } catch (error) {
    console.error('Simulation error:', error);
    setStatus(`错误: ${error.message}`, true);
  } finally {
    runSimBtn.disabled = false;
  }
}

// Export function
function exportReport() {
  if (!currentData.timeline) {
    alert('请先运行仿真');
    return;
  }

  const report = {
    generatedAt: new Date().toISOString(),
    network: networkSelect.value,
    maxRounds: maxRoundsInput.value,
    results: currentData
  };

  const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `simulation-report-${Date.now()}.json`;
  a.click();
  URL.revokeObjectURL(url);
}

// Event listeners
runSimBtn.addEventListener('click', runSimulation);
exportBtn.addEventListener('click', exportReport);

// Initial state
setStatus('就绪');

// Auto-run on load (optional - commented out to require user action)
// window.addEventListener('load', runSimulation);