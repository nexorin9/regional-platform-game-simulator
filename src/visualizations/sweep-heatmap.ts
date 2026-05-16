/**
 * D3.js Parameter Sweep Heatmap Visualization
 * 参数扫描热力图 - 展示不同参数组合下的均衡透明度
 *
 * X轴: 参数维度 X
 * Y轴: 参数维度 Y
 * 颜色: 均衡透明度（蓝=低，红=高）
 */

import * as d3 from 'd3';
import { SweepHeatmapResponse, DEFAULT_COLOR_SCHEME } from '../types';

/**
 * 生成参数扫描热力图 SVG
 * @param data 热力图数据
 * @param width SVG 宽度（默认 800）
 * @param height SVG 高度（默认 600）
 * @param margin 边距（默认 80）
 * @returns SVG 字符串
 */
export function generateHeatmapSvg(
  data: SweepHeatmapResponse,
  width: number = 800,
  height: number = 600,
  margin: number = 80
): string {
  const { paramX, paramY, valuesX, valuesY, matrix } = data;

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
    .text('参数扫描热力图 - 均衡透明度');

  // 计算单元格尺寸
  const cellWidth = chartWidth / valuesX.length;
  const cellHeight = chartHeight / valuesY.length;

  // 创建颜色比例尺（蓝=低透明度，红=高透明度）
  const allValues = matrix.flat();
  const minVal = Math.min(...allValues);
  const maxVal = Math.max(...allValues);

  const colorScale = d3.scaleLinear<string>()
    .domain([minVal, maxVal])
    .range([DEFAULT_COLOR_SCHEME.low, DEFAULT_COLOR_SCHEME.high])
    .interpolate(d3.interpolateRgb);

  // 添加热力图单元格
  const heatmapGroup = svg.append('g')
    .attr('transform', `translate(${margin}, ${margin})`);

  // 绘制每个单元格
  valuesY.forEach((valY, rowIndex) => {
    valuesX.forEach((valX, colIndex) => {
      const value = matrix[rowIndex][colIndex];
      const x = colIndex * cellWidth;
      const y = (valuesY.length - 1 - rowIndex) * cellHeight; // Y轴反转

      // 单元格矩形
      heatmapGroup.append('rect')
        .attr('x', x)
        .attr('y', y)
        .attr('width', cellWidth)
        .attr('height', cellHeight)
        .attr('fill', colorScale(value))
        .attr('stroke', '#fff')
        .attr('stroke-width', 1);

      // 单元格数值文本
      const textColor = value > (minVal + maxVal) / 2 ? '#fff' : '#374151';
      heatmapGroup.append('text')
        .attr('x', x + cellWidth / 2)
        .attr('y', y + cellHeight / 2)
        .attr('text-anchor', 'middle')
        .attr('dominant-baseline', 'middle')
        .attr('fill', textColor)
        .attr('font-size', `${Math.min(cellWidth, cellHeight) / 4}px`)
        .attr('pointer-events', 'none')
        .text(value.toFixed(2));
    });
  });

  // X轴比例尺
  const xScale = d3.scaleBand<number>()
    .domain(valuesX.map(v => v))
    .range([0, chartWidth]);

  const xAxis = d3.axisBottom(xScale)
    .tickFormat(d => d.toString());

  svg.append('g')
    .attr('transform', `translate(${margin}, ${height - margin + 10})`)
    .call(xAxis)
    .selectAll('text')
    .attr('fill', '#6b7280')
    .attr('font-size', '11px');

  // Y轴比例尺
  const yScale = d3.scaleBand<number>()
    .domain(valuesY.map(v => v))
    .range([0, chartHeight]);

  const yAxis = d3.axisLeft(yScale)
    .tickFormat(d => d.toString());

  svg.append('g')
    .attr('transform', `translate(${margin - 10}, ${margin})`)
    .call(yAxis)
    .selectAll('text')
    .attr('fill', '#6b7280')
    .attr('font-size', '11px');

  // X轴标签
  svg.append('text')
    .attr('x', width / 2)
    .attr('y', height - 10)
    .attr('text-anchor', 'middle')
    .attr('fill', '#6b7280')
    .attr('font-size', '14px')
    .text(paramX);

  // Y轴标签
  svg.append('text')
    .attr('x', -height / 2)
    .attr('y', 20)
    .attr('text-anchor', 'middle')
    .attr('fill', '#6b7280')
    .attr('font-size', '14px')
    .attr('transform', 'rotate(-90)')
    .text(paramY);

  // 图例
  const legendWidth = 200;
  const legendHeight = 15;
  const legendX = width - margin - legendWidth;
  const legendY = margin;

  // 图例渐变条
  const defs = svg.append('defs');
  const linearGradient = defs.append('linearGradient')
    .attr('id', 'heatmap-gradient')
    .attr('x1', '0%')
    .attr('x2', '100%');

  linearGradient.append('stop')
    .attr('offset', '0%')
    .attr('stop-color', DEFAULT_COLOR_SCHEME.low);

  linearGradient.append('stop')
    .attr('offset', '100%')
    .attr('stop-color', DEFAULT_COLOR_SCHEME.high);

  svg.append('rect')
    .attr('x', legendX)
    .attr('y', legendY)
    .attr('width', legendWidth)
    .attr('height', legendHeight)
    .attr('fill', 'url(#heatmap-gradient)');

  // 图例标签
  svg.append('text')
    .attr('x', legendX)
    .attr('y', legendY - 5)
    .attr('fill', '#6b7280')
    .attr('font-size', '11px')
    .text('均衡透明度');

  svg.append('text')
    .attr('x', legendX)
    .attr('y', legendY + legendHeight + 12)
    .attr('fill', '#6b7280')
    .attr('font-size', '10px')
    .text(minVal.toFixed(2));

  svg.append('text')
    .attr('x', legendX + legendWidth)
    .attr('y', legendY + legendHeight + 12)
    .attr('text-anchor', 'end')
    .attr('fill', '#6b7280')
    .attr('font-size', '10px')
    .text(maxVal.toFixed(2));

  // Tooltip 元素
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

  // 添加交互层
  const overlay = svg.append('g')
    .attr('transform', `translate(${margin}, ${margin})`);

  overlay.selectAll('rect.interactive-cell')
    .data(valuesY.flatMap((valY, rowIndex) =>
      valuesX.map((valX, colIndex) => ({
        valX,
        valY,
        rowIndex,
        colIndex,
        value: matrix[rowIndex][colIndex]
      }))
    ))
    .join('rect')
    .attr('class', 'interactive-cell')
    .attr('x', d => d.colIndex * cellWidth)
    .attr('y', d => (valuesY.length - 1 - d.rowIndex) * cellHeight)
    .attr('width', cellWidth)
    .attr('height', cellHeight)
    .attr('fill', 'transparent')
    .style('cursor', 'pointer')
    .on('mouseover', function(event, d) {
      const tooltipContent = `${paramX}: ${d.valX}\n${paramY}: ${d.valY}\n均衡透明度: ${d.value.toFixed(3)}`;

      const lines = tooltipContent.split('\n').filter(l => l.length > 0);
      const textEl = tooltip.select('.tooltip-text');
      textEl.selectAll('tspan').remove();

      lines.forEach((line, i) => {
        textEl.append('tspan')
          .attr('x', 8)
          .attr('dy', i === 0 ? '1.2em' : '1.4em')
          .text(line);
      });

      const tooltipWidth = 180;
      const tooltipHeight = lines.length * 16 + 10;

      tooltip
        .attr('transform', `translate(${d.colIndex * cellWidth + margin + cellWidth / 2}, ${d.rowIndex * cellHeight + margin})`)
        .attr('visibility', 'visible');

      tooltip.select('rect')
        .attr('width', tooltipWidth)
        .attr('height', tooltipHeight);
    })
    .on('mouseleave', function() {
      tooltip.attr('visibility', 'hidden');
    });

  return svg.node()?.outerHTML || '';
}

/**
 * 将参数扫描结果转换为热力图数据
 */
export function sweepResultToHeatmapData(
  sweepSummary: {
    paramGrid: {
      paramX: string;
      paramY: string;
      valuesX: number[];
      valuesY: number[];
    };
    results: Array<{
      parameterConfig: any;
      equilibriumTransparency: number;
      cascadeTriggered: boolean;
      convergenceRound: number;
    }>;
    avgEquilibriumTransparency: number;
    cascadeProbability: number;
  }
): SweepHeatmapResponse {
  const { paramGrid, results } = sweepSummary;
  const { paramX, paramY, valuesX, valuesY } = paramGrid;

  // 构建矩阵
  const matrix: number[][] = [];

  valuesY.forEach((valY, rowIndex) => {
    const row: number[] = [];
    valuesX.forEach((valX, colIndex) => {
      // 找到对应的结果
      const result = results.find(r => {
        const config = r.parameterConfig;
        return config[paramX] === valX && config[paramY] === valY;
      });
      row.push(result?.equilibriumTransparency ?? 0);
    });
    matrix.push(row);
  });

  return {
    paramX,
    paramY,
    valuesX,
    valuesY,
    matrix
  };
}

// 导出类型
export type { SweepHeatmapResponse };