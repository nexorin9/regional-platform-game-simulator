/**
 * D3.js Transparency Timeline Visualization
 * 透明度演化时间线 - 交互式折线图
 *
 * X轴: 轮次 (rounds)
 * Y轴: 各医院透明度 (0-1)
 * 多线表示各医院，hover 显示详细数值
 */

import * as d3 from 'd3';
import {
  TransparencyTimelineResponse,
  HospitalNode,
  DEFAULT_COLOR_SCHEME
} from '../types';

// 医院颜色映射（确保同一医院在不同轮次中颜色一致）
const HOSPITAL_COLORS = [
  '#3b82f6', // blue
  '#ef4444', // red
  '#22c55e', // green
  '#f59e0b', // amber
  '#8b5cf6', // violet
  '#ec4899', // pink
  '#06b6d4', // cyan
  '#84cc16', // lime
  '#f97316', // orange
  '#6366f1'  // indigo
];

/**
 * 生成透明度时间线 SVG
 * @param data 透明度时间线数据
 * @param width SVG 宽度（默认 800）
 * @param height SVG 高度（默认 500）
 * @param margin 边距（默认 60）
 * @returns SVG 字符串
 */
export function generateTimelineSvg(
  data: TransparencyTimelineResponse,
  width: number = 800,
  height: number = 500,
  margin: number = 60
): string {
  const { rounds, hospitalTransparencies, convergenceRound } = data;

  // 计算图表区域尺寸
  const chartWidth = width - margin * 2;
  const chartHeight = height - margin * 2;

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
    .text('透明度演化时间线');

  // 创建坐标轴比例尺
  const xScale = d3.scaleLinear()
    .domain([0, rounds.length - 1])
    .range([margin, width - margin]);

  // Y轴比例尺（透明度 0-1）
  const yScale = d3.scaleLinear()
    .domain([0, 1])
    .range([height - margin, margin]);

  // 颜色比例尺
  const colorScale = d3.scaleOrdinal<string>()
    .domain(hospitalTransparencies.map(h => h.hospitalId))
    .range(HOSPITAL_COLORS);

  // 添加网格线
  const gridGroup = svg.append('g').attr('class', 'grid');

  // 水平网格线
  for (let i = 0; i <= 10; i++) {
    const y = yScale(i / 10);
    gridGroup.append('line')
      .attr('x1', margin)
      .attr('x2', width - margin)
      .attr('y1', y)
      .attr('y2', y)
      .attr('stroke', '#e5e7eb')
      .attr('stroke-dasharray', '3,3');
  }

  // X轴
  const xAxis = d3.axisBottom(xScale)
    .ticks(Math.min(10, rounds.length - 1))
    .tickFormat(d => `${Math.round(+d)}`);

  svg.append('g')
    .attr('transform', `translate(0,${height - margin})`)
    .call(xAxis)
    .selectAll('text')
    .attr('fill', '#6b7280')
    .attr('font-size', '12px');

  // Y轴
  const yAxis = d3.axisLeft(yScale).ticks(10);

  svg.append('g')
    .attr('transform', `translate(${margin},0)`)
    .call(yAxis)
    .selectAll('text')
    .attr('fill', '#6b7280')
    .attr('font-size', '12px');

  // X轴标签
  svg.append('text')
    .attr('x', width / 2)
    .attr('y', height - 10)
    .attr('text-anchor', 'middle')
    .attr('fill', '#6b7280')
    .attr('font-size', '12px')
    .text('轮次 (Round)');

  // Y轴标签
  svg.append('text')
    .attr('x', -height / 2)
    .attr('y', 20)
    .attr('text-anchor', 'middle')
    .attr('fill', '#6b7280')
    .attr('font-size', '12px')
    .attr('transform', 'rotate(-90)')
    .text('透明度 (Transparency)');

  // 绘制每家医院的折线
  const lineGroup = svg.append('g').attr('class', 'lines');

  hospitalTransparencies.forEach((hospital) => {
    const lineGenerator = d3.line<number>()
      .x((_, i) => xScale(i))
      .y(d => yScale(d))
      .curve(d3.curveMonotoneX);

    lineGroup.append('path')
      .datum(hospital.transparencies)
      .attr('fill', 'none')
      .attr('stroke', colorScale(hospital.hospitalId))
      .attr('stroke-width', 2)
      .attr('d', lineGenerator);
  });

  // 绘制收敛点标记
  if (convergenceRound !== undefined && convergenceRound >= 0 && convergenceRound < rounds.length) {
    const convX = xScale(convergenceRound);

    // 收敛点垂直线
    svg.append('line')
      .attr('x1', convX)
      .attr('x2', convX)
      .attr('y1', margin)
      .attr('y2', height - margin)
      .attr('stroke', '#ef4444')
      .attr('stroke-width', 1)
      .attr('stroke-dasharray', '5,5');

    // 收敛点标签
    svg.append('text')
      .attr('x', convX + 5)
      .attr('y', margin + 10)
      .attr('fill', '#ef4444')
      .attr('font-size', '11px')
      .text(`收敛 @R${convergenceRound}`);
  }

  // 图例
  const legendGroup = svg.append('g')
    .attr('transform', `translate(${width - margin - 150}, ${margin})`);

  hospitalTransparencies.forEach((hospital, i) => {
    const legendY = i * 20;

    legendGroup.append('line')
      .attr('x1', 0)
      .attr('x2', 20)
      .attr('y1', legendY)
      .attr('y2', legendY)
      .attr('stroke', colorScale(hospital.hospitalId))
      .attr('stroke-width', 2);

    legendGroup.append('text')
      .attr('x', 25)
      .attr('y', legendY + 4)
      .attr('fill', '#374151')
      .attr('font-size', '11px')
      .text(hospital.hospitalName.length > 15
        ? hospital.hospitalName.substring(0, 15) + '...'
        : hospital.hospitalName);
  });

  // Tooltip 元素（用于 hover 显示）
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

  // 添加交互层（透明覆盖层用于捕获鼠标事件）
  const overlay = svg.append('rect')
    .attr('x', margin)
    .attr('y', margin)
    .attr('width', chartWidth)
    .attr('y', margin)
    .attr('height', chartHeight)
    .attr('fill', 'transparent')
    .style('cursor', 'crosshair');

  // 垂直线（hover 时显示）
  const hoverLine = svg.append('line')
    .attr('class', 'hover-line')
    .attr('y1', margin)
    .attr('y2', height - margin)
    .attr('stroke', '#9ca3af')
    .attr('stroke-width', 1)
    .attr('visibility', 'hidden');

  overlay.on('mousemove', function(event) {
    const [mx] = d3.pointer(event);
    const roundIndex = Math.round(xScale.invert(mx));
    const clampedIndex = Math.max(0, Math.min(roundIndex, rounds.length - 1));

    // 显示垂直线
    hoverLine
      .attr('x1', xScale(clampedIndex))
      .attr('x2', xScale(clampedIndex))
      .attr('visibility', 'visible');

    // 构建 tooltip 内容
    const roundNum = rounds[clampedIndex];
    let tooltipContent = `轮次: ${roundNum}\n`;

    hospitalTransparencies.forEach(h => {
      const transparency = h.transparencies[clampedIndex];
      if (transparency !== undefined) {
        tooltipContent += `${h.hospitalName}: ${(transparency * 100).toFixed(1)}%\n`;
      }
    });

    // 更新 tooltip
    const lines = tooltipContent.split('\n').filter(l => l.length > 0);
    const textEl = tooltip.select('.tooltip-text');
    textEl.selectAll('tspan').remove();

    lines.forEach((line, i) => {
      textEl.append('tspan')
        .attr('x', 8)
        .attr('dy', i === 0 ? '1.2em' : '1.4em')
        .text(line);
    });

    // 定位 tooltip
    const tooltipWidth = 150;
    const tooltipHeight = lines.length * 16 + 10;
    let tx = xScale(clampedIndex) + 10;
    if (tx + tooltipWidth > width - margin) {
      tx = xScale(clampedIndex) - tooltipWidth - 10;
    }

    tooltip
      .attr('transform', `translate(${tx}, ${margin})`)
      .attr('visibility', 'visible');

    tooltip.select('rect')
      .attr('width', tooltipWidth)
      .attr('height', tooltipHeight);
  });

  overlay.on('mouseleave', function() {
    hoverLine.attr('visibility', 'hidden');
    tooltip.attr('visibility', 'hidden');
  });

  return svg.node()?.outerHTML || '';
}

/**
 * 将模拟结果转换为透明度时间线数据
 */
export function simulationResultToTimelineData(
  simulationResult: {
    rounds: number;
    hospitalStates: Array<{
      hospitalId: string;
      hospitalName?: string;
      round: number;
      transparency: number;
    }>;
    convergenceRound?: number;
  }
): TransparencyTimelineResponse {
  // 按轮次整理数据
  const roundMap = new Map<number, Map<string, number>>();

  simulationResult.hospitalStates.forEach(state => {
    if (!roundMap.has(state.round)) {
      roundMap.set(state.round, new Map());
    }
    roundMap.get(state.round)!.set(state.hospitalId, state.transparency);
  });

  const rounds = Array.from(roundMap.keys()).sort((a, b) => a - b);

  // 获取所有医院ID
  const hospitalIds = new Set<string>();
  simulationResult.hospitalStates.forEach(s => hospitalIds.add(s.hospitalId));

  // 构建每家医院的时间线数据
  const hospitalTransparencies = Array.from(hospitalIds).map(hospitalId => {
    const transparencies: number[] = [];
    const hospitalStates = simulationResult.hospitalStates.filter(s => s.hospitalId === hospitalId);

    rounds.forEach(round => {
      const state = hospitalStates.find(s => s.round === round);
      transparencies.push(state?.transparency ?? 0);
    });

    return {
      hospitalId,
      hospitalName: hospitalStates[0]?.hospitalName || hospitalId,
      transparencies
    };
  });

  return {
    rounds,
    hospitalTransparencies,
    convergenceRound: simulationResult.convergenceRound
  };
}

// 导出类型
export type { TransparencyTimelineResponse };