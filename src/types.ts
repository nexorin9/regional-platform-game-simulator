/**
 * TypeScript Data Models for Regional Platform Game Simulator
 * 区域平台数据博弈透明度预测器 - TypeScript 类型定义
 */

// Hospital node representation
export interface HospitalNode {
  id: string;
  name: string;
  bedCount: number;
  specialties: string[];
  transparency: number; // 0-1, current transparency level
  strategy: StrategyType;
  hiddenCostFactor: number;
}

// Strategy type for hospitals
export enum StrategyType {
  SHARE = 'share',     // 共享策略
  HIDE = 'hide'       // 隐藏策略
}

// Simulation result structure
export interface SimulationResult {
  rounds: number;
  hospitalStates: HospitalState[];
  convergenceStatus: ConvergenceStatus;
  finalStrategyProfile: StrategyProfile[];
  equilibriumTransparency: number;
}

// Individual hospital state per round
export interface HospitalState {
  hospitalId: string;
  round: number;
  transparency: number;
  strategy: StrategyType;
  payoff: number;
}

// Convergence status
export enum ConvergenceStatus {
  CONVERGED = 'converged',
  MAX_ROUNDS = 'max_rounds',
  OSCILLATING = 'oscillating'
}

// Strategy profile (distribution)
export interface StrategyProfile {
  hospitalId: string;
  shareProbability: number; // probability of choosing SHARE
  hideProbability: number;  // probability of choosing HIDE
}

// Cascade event structure
export interface CascadeEvent {
  round: number;
  hospitalId: string;
  transparencyBefore: number;
  transparencyAfter: number;
  triggerType: TriggerType;
  triggerHospitalId?: string; // which hospital triggered this cascade
}

// Cascade trigger type
export enum TriggerType {
  PEER_EFFECT = 'peer_effect',      // 同行效应触发
  PLATFORM_INCENTIVE = 'platform_incentive', // 平台激励触发
  EXTERNAL_SHOCK = 'external_shock', // 外部冲击触发
  SELF_TRIGGER = 'self_trigger'     // 自我触发
}

// Parameter configuration for simulations
export interface ParameterConfig {
  networkSize: number;           // number of hospitals
  subsidyFactor: number;         // platform subsidy factor (0-1)
  competitionCoefficient: number; // competition intensity
  discoveryPenalty: number;      // penalty for being caught hiding
  erosionRisk: number;           // risk of transparency erosion
  initialTransparencyDistribution: TransparencyDistribution;
  maxRounds: number;
  convergenceThreshold: number;
}

// Transparency distribution type
export interface TransparencyDistribution {
  type: 'uniform' | 'random' | 'concentrated';
  min?: number;
  max?: number;
  peak?: number; // for concentrated distribution
}

// Sweep result for parameter scanning
export interface SweepResult {
  parameterConfig: ParameterConfig;
  equilibriumTransparency: number;
  cascadeTriggered: boolean;
  convergenceRound: number;
}

// Sweep summary for multiple parameter combinations
export interface SweepSummary {
  paramGrid: ParameterGrid;
  results: SweepResult[];
  avgEquilibriumTransparency: number;
  cascadeProbability: number;
}

// Parameter grid for sweep
export interface ParameterGrid {
  paramX: string;
  paramY: string;
  valuesX: number[];
  valuesY: number[];
}

// Cascade detection result
export interface CascadeDetectionResult {
  events: CascadeEvent[];
  triggerNodes: string[]; // hospitals that first triggered cascade
  severity: number; // 0-1, overall cascade severity
  propagationSpeed: number; // how fast cascade spread
}

// Network edge (hospital relationship)
export interface NetworkEdge {
  source: string;
  target: string;
  weight: number; // historical referral volume
}

// Hospital network structure
export interface HospitalNetwork {
  hospitals: HospitalNode[];
  edges: NetworkEdge[];
  platformSubsidyFactor: number;
}

// API response structures
export interface TransparencyTimelineResponse {
  rounds: number[];
  hospitalTransparencies: {
    hospitalId: string;
    hospitalName: string;
    transparencies: number[];
  }[];
  convergenceRound?: number;
}

export interface CascadeGraphResponse {
  nodes: {
    id: string;
    name: string;
    size: number;
    color: string;
    triggerRound: number;
  }[];
  edges: {
    source: string;
    target: string;
    weight: number;
  }[];
}

export interface SweepHeatmapResponse {
  paramX: string;
  paramY: string;
  valuesX: number[];
  valuesY: number[];
  matrix: number[][]; // equilibrium transparency matrix
}

// CLI output types
export interface CLIOutput {
  success: boolean;
  data?: any;
  error?: string;
  jsonOutput?: boolean;
}

// Color scheme for visualizations
export interface ColorScheme {
  high: string;  // high transparency (green)
  medium: string; // medium transparency (yellow)
  low: string;   // low transparency (red)
}

// Default color scheme
export const DEFAULT_COLOR_SCHEME: ColorScheme = {
  high: '#22c55e',   // green
  medium: '#eab308', // yellow
  low: '#ef4444'     // red
};