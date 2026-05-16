/**
 * D3.js Cascade Graph Visualization
 * Cascade 路径图 - 力导向图展示 cascade 传播路径
 *
 * 节点 = 医院，边 = 传导关系
 * 节点大小 = 触发轮次（越小越大，表示越早触发）
 * 节点颜色 = 崩塌严重程度（跌幅越大颜色越深）
 */

import * as d3 from 'd3';
import {
  CascadeEvent,
  TriggerType,
  HospitalNetwork,
  CascadeGraphResponse
} from '../types';

/**
 * Cascade 事件数据（用于生成图）
 */
export interface CascadeGraphData {
  cascadeEvents: CascadeEvent[];
  hospitalNetwork?: HospitalNetwork;
  hospitalNames?: Map<string, string>; // hospitalId -> name
}

/**
 * 节点数据结构
 */
interface GraphNode {
  id: string;
  name: string;
  triggerRound: number;  // 触发 cascade 的轮次（-1 表示未触发）
  transparencyDrop: number; // 透明度跌幅（0-1）
  size: number;           // 节点大小
  color: string;         // 节点颜色
}

/**
 * 边数据结构
 */
interface GraphEdge {
  source: string;
  target: string;
  weight: number;        // 传导强度
}

/**
 * 计算节点大小
 * 触发越早（轮次越小）节点越大
 */
function calculateNodeSize(triggerRound: number, maxRound: number): number {
  if (triggerRound < 0) {
    return 15; // 未触发的节点使用最小尺寸
  }
  // 反比映射：轮次越小，尺寸越大
  const normalizedSize = 1 - (triggerRound / maxRound);
  return 15 + normalizedSize * 35; // 15-50 范围
}

/**
 * 计算节点颜色
 * 透明度跌幅越大颜色越深（红->黄->绿）
 */
function calculateNodeColor(transparencyDrop: number): string {
  if (transparencyDrop <= 0) {
    return '#22c55e'; // 绿色（无跌幅或上涨）
  }
  // 红黄色阶：0-0.3 绿->黄，0.3-0.7 黄->橙，0.7-1.0 橙->红
  if (transparencyDrop < 0.3) {
    const t = transparencyDrop / 0.3;
    return d3.interpolateRgb('#22c55e', '#eab308')(t);
  } else if (transparencyDrop < 0.7) {
    const t = (transparencyDrop - 0.3) / 0.4;
    return d3.interpolateRgb('#eab308', '#f97316')(t);
  } else {
    const t = (transparencyDrop - 0.7) / 0.3;
    return d3.interpolateRgb('#f97316', '#ef4444')(t);
  }
}

/**
 * 构建图数据
 */
function buildGraphData(
  cascadeEvents: CascadeEvent[],
  hospitalNetwork?: HospitalNetwork,
  hospitalNames?: Map<string, string>
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const maxRound = Math.max(...cascadeEvents.map(e => e.round), 1);

  // 构建节点映射
  const nodeMap = new Map<string, GraphNode>();

  // 初始化所有医院节点（从 hospitalNetwork 或 cascadeEvents）
  const hospitalIds = new Set<string>();

  if (hospitalNetwork) {
    hospitalNetwork.hospitals.forEach(h => {
      hospitalIds.add(h.id);
      nodeMap.set(h.id, {
        id: h.id,
        name: hospitalNames?.get(h.id) || h.name || h.id,
        triggerRound: -1,
        transparencyDrop: 0,
        size: 15,
        color: '#22c55e' // 默认绿色
      });
    });
  } else {
    cascadeEvents.forEach(e => hospitalIds.add(e.hospitalId));
    hospitalIds.forEach(id => {
      nodeMap.set(id, {
        id,
        name: hospitalNames?.get(id) || id,
        triggerRound: -1,
        transparencyDrop: 0,
        size: 15,
        color: '#22c55e'
      });
    });
  }

  // 处理 cascade 事件，更新节点属性
  cascadeEvents.forEach(event => {
    const node = nodeMap.get(event.hospitalId);
    if (node) {
      const drop = event.transparencyBefore - event.transparencyAfter;

      // 更新触发轮次（取最早的）
      if (node.triggerRound < 0 || event.round < node.triggerRound) {
        node.triggerRound = event.round;
      }

      // 累加透明度跌幅
      node.transparencyDrop = Math.min(1, node.transparencyDrop + drop);
    }
  });

  // 根据触发轮次计算节点大小和颜色
  nodeMap.forEach(node => {
    node.size = calculateNodeSize(node.triggerRound, maxRound);
    node.color = calculateNodeColor(node.transparencyDrop);
  });

  // 构建边（从 cascade 传导关系）
  const edgeMap = new Map<string, GraphEdge>();

  // 按轮次排序事件
  const sortedEvents = [...cascadeEvents].sort((a, b) => a.round - b.round);

  for (let i = 1; i < sortedEvents.length; i++) {
    const prevEvent = sortedEvents[i - 1];
    const currEvent = sortedEvents[i];

    // 如果是同一轮或相邻轮次，建立边
    if (currEvent.round - prevEvent.round <= 2) {
      const key = `${prevEvent.hospitalId}->${currEvent.hospitalId}`;
      if (edgeMap.has(key)) {
        edgeMap.get(key)!.weight += 1;
      } else {
        edgeMap.set(key, {
          source: prevEvent.hospitalId,
          target: currEvent.hospitalId,
          weight: 1
        });
      }
    }
  }

  return {
    nodes: Array.from(nodeMap.values()),
    edges: Array.from(edgeMap.values())
  };
}

/**
 * 生成 Cascade 路径图 SVG
 * @param data Cascade 图数据
 * @param width SVG 宽度（默认 800）
 * @param height SVG 高度（默认 600）
 * @returns SVG 字符串
 */
export function generateCascadeGraphSvg(
  data: CascadeGraphData,
  width: number = 800,
  height: number = 600
): string {
  const { nodes, edges } = buildGraphData(
    data.cascadeEvents,
    data.hospitalNetwork,
    data.hospitalNames
  );

  // 创建 SVG
  const svg = d3.create('svg')
    .attr('viewBox', `0 0 ${width} ${height}`)
    .attr('width', width)
    .attr('height', height)
    .attr('xmlns', 'http://www.w3.org/2000/svg');

  // 添加标题
  svg.append('text')
    .attr('x', width / 2)
    .attr('y', 30)
    .attr('text-anchor', 'middle')
    .attr('font-size', '18px')
    .attr('font-weight', 'bold')
    .attr('fill', '#1f2937')
    .text('Cascade 传播路径图');

  // 创建力导向布局
  const simulation = d3.forceSimulation(nodes as any)
    .force('link', d3.forceLink(edges as any)
      .id((d: any) => d.id)
      .distance(100)
      .strength((d: any) => d.weight * 0.3))
    .force('charge', d3.forceManyBody().strength(-300))
    .force('center', d3.forceCenter(width / 2, height / 2))
    .force('collision', d3.forceCollide().radius((d: any) => d.size + 5));

  // 绘制边
  const linkGroup = svg.append('g').attr('class', 'links');
  const link = linkGroup.selectAll('line')
    .data(edges)
    .enter()
    .append('line')
    .attr('stroke', '#9ca3af')
    .attr('stroke-width', (d: any) => Math.min(d.weight * 2, 8))
    .attr('stroke-opacity', 0.6);

  // 绘制节点
  const nodeGroup = svg.append('g').attr('class', 'nodes');
  const node = nodeGroup.selectAll('g')
    .data(nodes)
    .enter()
    .append('g')
    .style('cursor', 'pointer');

  // 节点圆形
  node.append('circle')
    .attr('r', (d: any) => d.size)
    .attr('fill', (d: any) => d.color)
    .attr('stroke', '#fff')
    .attr('stroke-width', 2);

  // 节点标签
  node.append('text')
    .attr('text-anchor', 'middle')
    .attr('dy', (d: any) => d.size + 15)
    .attr('font-size', '11px')
    .attr('fill', '#374151')
    .text((d: any) => d.name.length > 12 ? d.name.substring(0, 12) + '...' : d.name);

  // 触发轮次标签（仅对触发了 cascade 的节点）
  node.filter((d: any) => d.triggerRound >= 0)
    .append('text')
    .attr('text-anchor', 'middle')
    .attr('dy', (d: any) => -d.size - 5)
    .attr('font-size', '10px')
    .attr('fill', '#ef4444')
    .attr('font-weight', 'bold')
    .text((d: any) => `R${d.triggerRound}`);

  // 力导向模拟
  simulation.on('tick', () => {
    link
      .attr('x1', (d: any) => d.source.x)
      .attr('y1', (d: any) => d.source.y)
      .attr('x2', (d: any) => d.target.x)
      .attr('y2', (d: any) => d.target.y);

    node.attr('transform', (d: any) => `translate(${d.x},${d.y})`);
  });

  // 添加 tooltip
  const tooltip = svg.append('g')
    .attr('class', 'tooltip')
    .attr('visibility', 'hidden');

  tooltip.append('rect')
    .attr('fill', 'white')
    .attr('stroke', '#d1d5db')
    .attr('rx', 4)
    .attr('ry', 4);

  tooltip.append('text')
    .attr('class', 'tooltip-text')
    .attr('fill', '#374151')
    .attr('font-size', '12px');

  node.on('mouseover', function(event, d: any) {
    const lines = [
      `医院: ${d.name}`,
      `触发轮次: ${d.triggerRound >= 0 ? `R${d.triggerRound}` : '未触发'}`,
      `透明度跌幅: ${(d.transparencyDrop * 100).toFixed(1)}%`
    ];

    const textEl = tooltip.select('.tooltip-text');
    textEl.selectAll('tspan').remove();

    lines.forEach((line, i) => {
      textEl.append('tspan')
        .attr('x', 8)
        .attr('dy', i === 0 ? '1.2em' : '1.4em')
        .text(line);
    });

    const tooltipWidth = 140;
    const tooltipHeight = lines.length * 16 + 10;

    tooltip
      .attr('transform', `translate(${event.offsetX + 10}, ${event.offsetY - tooltipHeight / 2})`)
      .attr('visibility', 'visible');

    tooltip.select('rect')
      .attr('width', tooltipWidth)
      .attr('height', tooltipHeight);
  });

  node.on('mouseleave', function() {
    tooltip.attr('visibility', 'hidden');
  });

  // 添加图例
  const legendGroup = svg.append('g')
    .attr('transform', `translate(${width - 100}, 50)`);

  legendGroup.append('text')
    .attr('x', 0)
    .attr('y', 0)
    .attr('font-size', '12px')
    .attr('font-weight', 'bold')
    .attr('fill', '#374151')
    .text('图例');

  // 颜色图例
  const colorLegend = [
    { color: '#22c55e', label: '无跌幅' },
    { color: '#eab308', label: '轻度' },
    { color: '#f97316', label: '中度' },
    { color: '#ef4444', label: '重度' }
  ];

  colorLegend.forEach((item, i) => {
    const y = 20 + i * 18;
    legendGroup.append('circle')
      .attr('cx', 10)
      .attr('cy', y)
      .attr('r', 6)
      .attr('fill', item.color);
    legendGroup.append('text')
      .attr('x', 25)
      .attr('y', y + 4)
      .attr('font-size', '10px')
      .attr('fill', '#6b7280')
      .text(item.label);
  });

  // 尺寸图例
  legendGroup.append('text')
    .attr('x', 0)
    .attr('y', 100)
    .attr('font-size', '11px')
    .attr('font-weight', 'bold')
    .attr('fill', '#374151')
    .text('节点大小');

  legendGroup.append('text')
    .attr('x', 0)
    .attr('y', 118)
    .attr('font-size', '9px')
    .attr('fill', '#6b7280')
    .text('越小越早触发');

  return svg.node()?.outerHTML || '';
}

/**
 * 将 Cascade 结果转换为 CascadeGraphResponse
 */
export function cascadeToGraphResponse(
  cascadeEvents: CascadeEvent[],
  hospitalNetwork?: HospitalNetwork
): CascadeGraphResponse {
  const maxRound = Math.max(...cascadeEvents.map(e => e.round), 1);

  const nodes: CascadeGraphResponse['nodes'] = [];
  const edges: CascadeGraphResponse['edges'] = [];

  // 构建节点
  const hospitalIds = new Set<string>();
  cascadeEvents.forEach(e => hospitalIds.add(e.hospitalId));
  if (hospitalNetwork) {
    hospitalNetwork.hospitals.forEach(h => hospitalIds.add(h.id));
  }

  hospitalIds.forEach(id => {
    const events = cascadeEvents.filter(e => e.hospitalId === id);
    const triggerRound = events.length > 0 ? Math.min(...events.map(e => e.round)) : -1;
    const totalDrop = events.reduce((sum, e) => sum + (e.transparencyBefore - e.transparencyAfter), 0);

    let size = 15;
    let color = '#22c55e';

    if (triggerRound >= 0) {
      size = calculateNodeSize(triggerRound, maxRound);
      color = calculateNodeColor(totalDrop);
    }

    const hospital = hospitalNetwork?.hospitals.find(h => h.id === id);

    nodes.push({
      id,
      name: hospital?.name || id,
      size,
      color,
      triggerRound
    });
  });

  // 构建边
  const edgeSet = new Set<string>();
  const sortedEvents = [...cascadeEvents].sort((a, b) => a.round - b.round);

  for (let i = 1; i < sortedEvents.length; i++) {
    const prevEvent = sortedEvents[i - 1];
    const currEvent = sortedEvents[i];

    if (currEvent.round - prevEvent.round <= 2) {
      const key = `${prevEvent.hospitalId}->${currEvent.hospitalId}`;
      if (!edgeSet.has(key)) {
        edgeSet.add(key);
        edges.push({
          source: prevEvent.hospitalId,
          target: currEvent.hospitalId,
          weight: 1
        });
      }
    }
  }

  return { nodes, edges };
}

// Types are defined locally in this file