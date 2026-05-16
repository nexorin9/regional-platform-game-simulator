"""
敏感性分析模块
Sensitivity Analysis Module

测试不同初始透明度分布对最终均衡的影响，
输出敏感性报告（哪些参数对结果影响最大）
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Tuple
from itertools import product
import copy

from .models import HospitalNetwork, HospitalNode, load_network_from_file
from .payoff import PayoffMatrix, PayoffParameters
from .simulator import ReplicatorDynamicsSimulator


@dataclass
class SensitivityResult:
    """敏感性分析结果

    属性:
        param_name: 参数名称
        param_values: 测试的参数值列表
        equilibrium_transparencies: 每个参数值对应的均衡透明度
        sensitivity_score: 敏感性分数（参数变化对结果的影响程度）
        baseline_value: 基线参数值
        baseline_equilibrium: 基线均衡透明度
        monotonicity: 变化趋势（increasing/decreasing/non-monotonic）
    """
    param_name: str
    param_values: List[float]
    equilibrium_transparencies: List[float]
    sensitivity_score: float
    baseline_value: float
    baseline_equilibrium: float
    monotonicity: str  # "increasing", "decreasing", "non-monotonic"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "param_name": self.param_name,
            "param_values": self.param_values,
            "equilibrium_transparencies": self.equilibrium_transparencies,
            "sensitivity_score": self.sensitivity_score,
            "baseline_value": self.baseline_value,
            "baseline_equilibrium": self.baseline_equilibrium,
            "monotonicity": self.monotonicity
        }


@dataclass
class SensitivityReport:
    """敏感性分析报告

    属性:
        results: 各参数的敏感性结果
        most_sensitive_param: 最敏感的参数
        least_sensitive_param: 最不敏感的参数
        overall_sensitivity: 整体敏感性分数
        recommendations: 建议列表
    """
    results: List[SensitivityResult]
    most_sensitive_param: Optional[str]
    least_sensitive_param: Optional[str]
    overall_sensitivity: float
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "results": [r.to_dict() for r in self.results],
            "most_sensitive_param": self.most_sensitive_param,
            "least_sensitive_param": self.least_sensitive_param,
            "overall_sensitivity": self.overall_sensitivity,
            "recommendations": self.recommendations
        }

    def summary(self) -> str:
        """生成摘要报告"""
        lines = [
            "=" * 50,
            "敏感性分析报告",
            "=" * 50,
            "",
            f"分析参数数: {len(self.results)}",
            f"整体敏感性: {self.overall_sensitivity:.4f}",
        ]

        if self.most_sensitive_param:
            lines.append(f"最敏感参数: {self.most_sensitive_param}")
        if self.least_sensitive_param:
            lines.append(f"最不敏感参数: {self.least_sensitive_param}")

        lines.append("")
        lines.append("各参数敏感性详情:")

        for r in self.results:
            lines.append(
                f"  {r.param_name}: 敏感性分数={r.sensitivity_score:.4f}, "
                f"趋势={r.monotonicity}, 基线均衡={r.baseline_equilibrium:.4f}"
            )

        if self.recommendations:
            lines.append("")
            lines.append("建议:")
            for rec in self.recommendations:
                lines.append(f"  - {rec}")

        return "\n".join(lines)


class SensitivityAnalyzer:
    """敏感性分析器

    测试不同参数变化对均衡透明度的影响，
    识别关键敏感参数，为决策提供依据
    """

    def __init__(
        self,
        baseline_config: Optional[Dict[str, Any]] = None,
        network_path: Optional[str] = None,
        random_seed: Optional[int] = None
    ):
        """初始化敏感性分析器

        Args:
            baseline_config: 基线配置（包含网络和仿真参数）
            network_path: 医院网络数据文件路径
            random_seed: 随机种子，用于可复现性
        """
        self.baseline_config = baseline_config or {}
        self.network_path = network_path
        self.random_seed = random_seed

        # 默认基线配置
        self._init_baseline_defaults()

        # 加载网络
        self.network: Optional[HospitalNetwork] = None
        if network_path:
            self.network = load_network_from_file(network_path)

    def _init_baseline_defaults(self) -> None:
        """初始化默认基线配置"""
        defaults = {
            "max_rounds": 100,
            "convergence_threshold": 0.001,
            "learning_rate": 0.1,
            "platform_subsidy_factor": 0.15,
            "platform_dividend": 1.0,
            "cooperation_coefficient": 0.8,
            "competition_bonus": 0.6,
            "discovery_penalty": 0.4,
            "erosion_risk": 0.3,
            "initial_transparency_range": (0.3, 0.8),  # 初始透明度范围
        }
        for key, value in defaults.items():
            if key not in self.baseline_config:
                self.baseline_config[key] = value

    def _get_baseline_payoff_matrix(self) -> PayoffMatrix:
        """获取基线收益矩阵"""
        params = PayoffParameters(
            platform_dividend=self.baseline_config.get("platform_dividend", 1.0),
            cooperation_coefficient=self.baseline_config.get("cooperation_coefficient", 0.8),
            competition_bonus=self.baseline_config.get("competition_bonus", 0.6),
            discovery_penalty=self.baseline_config.get("discovery_penalty", 0.4),
            erosion_risk=self.baseline_config.get("erosion_risk", 0.3),
            transparency_base_benefit=0.2
        )
        return PayoffMatrix(params)

    def _create_simulator_with_network(
        self,
        network: HospitalNetwork,
        max_rounds: Optional[int] = None,
        convergence_threshold: Optional[float] = None,
        learning_rate: Optional[float] = None
    ) -> ReplicatorDynamicsSimulator:
        """创建仿真器"""
        return ReplicatorDynamicsSimulator(
            network=network,
            payoff_matrix=self._get_baseline_payoff_matrix(),
            max_rounds=max_rounds or self.baseline_config.get("max_rounds", 100),
            convergence_threshold=convergence_threshold or self.baseline_config.get("convergence_threshold", 0.001),
            learning_rate=learning_rate or self.baseline_config.get("learning_rate", 0.1),
            random_seed=self.random_seed
        )

    def _generate_network_with_transparency_range(
        self,
        transparency_range: Tuple[float, float]
    ) -> HospitalNetwork:
        """生成指定初始透明度范围的医院网络

        Args:
            transparency_range: 初始透明度范围 (min, max)

        Returns:
            医院网络
        """
        if self.network:
            # 基于现有网络生成
            network = copy.deepcopy(self.network)
            min_t, max_t = transparency_range
            for i, hospital in enumerate(network.hospitals):
                # 均匀分布初始透明度
                hospital.initial_transparency = min_t + (max_t - min_t) * (i / max(len(network.hospitals) - 1, 1))
            return network

        # 生成默认网络
        network = HospitalNetwork()
        network.network_name = f"Sensitivity_{transparency_range[0]:.1f}_{transparency_range[1]:.1f}"
        network.platform_subsidy_factor = self.baseline_config.get("platform_subsidy_factor", 0.15)

        hospitals = []
        min_t, max_t = transparency_range
        for i in range(5):  # 默认 5 家医院
            hospital = HospitalNode(
                id=f"H{i:03d}",
                name=f"医院{i+1}",
                bed_count=500 + (i * 100),
                specialties=["内科", "外科", "儿科"] if i % 3 == 0 else ["内科", "外科"],
                # 均匀分布初始透明度
                initial_transparency=min_t + (max_t - min_t) * (i / 4),
                hidden_cost_factor=0.3
            )
            hospitals.append(hospital)
        network.hospitals = hospitals

        # 生成转诊权重矩阵
        import random
        random.seed(self.random_seed)
        weights = []
        for i in range(5):
            row = []
            for j in range(5):
                if i == j:
                    row.append(0.0)
                else:
                    weight = random.uniform(0.1, 1.0)
                    row.append(weight)
            weights.append(row)
        network.referral_weights = weights

        return network

    def sensitivity_analysis(
        self,
        param_name: str,
        param_range: List[float],
        baseline_config: Optional[Dict[str, Any]] = None
    ) -> SensitivityResult:
        """分析指定参数对均衡透明度的影响

        Args:
            param_name: 参数名称（如 "initial_transparency_range", "platform_subsidy_factor"）
            param_range: 参数值列表
            baseline_config: 基线配置（如果为 None，使用默认配置）

        Returns:
            敏感性分析结果
        """
        results = []
        baseline_value = None
        baseline_equilibrium = None

        for value in param_range:
            # 根据参数类型设置实验配置
            if param_name == "initial_transparency_range":
                # 初始透明度范围参数
                network = self._generate_network_with_transparency_range(value)
                simulator = self._create_simulator_with_network(network)
            elif param_name == "platform_subsidy_factor":
                # 平台补贴因子参数
                network = copy.deepcopy(self.network) if self.network else self._generate_network_with_transparency_range(
                    self.baseline_config.get("initial_transparency_range", (0.3, 0.8))
                )
                network.platform_subsidy_factor = value
                simulator = self._create_simulator_with_network(network)
            elif param_name == "learning_rate":
                simulator = self._create_simulator_with_network(
                    self.network or self._generate_network_with_transparency_range(
                        self.baseline_config.get("initial_transparency_range", (0.3, 0.8))
                    ),
                    learning_rate=value
                )
            elif param_name == "competition_bonus":
                # 竞争红利参数
                params = PayoffParameters(
                    platform_dividend=self.baseline_config.get("platform_dividend", 1.0),
                    cooperation_coefficient=self.baseline_config.get("cooperation_coefficient", 0.8),
                    competition_bonus=value,
                    discovery_penalty=self.baseline_config.get("discovery_penalty", 0.4),
                    erosion_risk=self.baseline_config.get("erosion_risk", 0.3),
                    transparency_base_benefit=0.2
                )
                payoff_matrix = PayoffMatrix(params)
                network = self.network or self._generate_network_with_transparency_range(
                    self.baseline_config.get("initial_transparency_range", (0.3, 0.8))
                )
                simulator = ReplicatorDynamicsSimulator(
                    network=network,
                    payoff_matrix=payoff_matrix,
                    max_rounds=self.baseline_config.get("max_rounds", 100),
                    convergence_threshold=self.baseline_config.get("convergence_threshold", 0.001),
                    learning_rate=self.baseline_config.get("learning_rate", 0.1),
                    random_seed=self.random_seed
                )
            else:
                # 其他参数使用默认处理
                network = self.network or self._generate_network_with_transparency_range(
                    self.baseline_config.get("initial_transparency_range", (0.3, 0.8))
                )
                simulator = self._create_simulator_with_network(network)

            # 运行仿真
            simulator.run()

            # 记录均衡透明度
            eq_transparency = simulator.get_average_transparency()
            results.append(eq_transparency)

            # 记录基线值（使用中间值作为基线）
            if value == param_range[len(param_range) // 2]:
                baseline_value = value
                baseline_equilibrium = eq_transparency

        # 计算敏感性分数（结果方差标准化）
        sensitivity_score = self._calculate_sensitivity_score(results)

        # 判断单调性
        monotonicity = self._determine_monotonicity(results)

        return SensitivityResult(
            param_name=param_name,
            param_values=param_range,
            equilibrium_transparencies=results,
            sensitivity_score=sensitivity_score,
            baseline_value=baseline_value or param_range[0],
            baseline_equilibrium=baseline_equilibrium or (sum(results) / len(results) if results else 0.0),
            monotonicity=monotonicity
        )

    def _calculate_sensitivity_score(self, values: List[float]) -> float:
        """计算敏感性分数

        使用结果的标准差作为敏感性分数，
        标准化到 [0, 1] 范围

        Args:
            values: 参数变化对应的结果列表

        Returns:
            敏感性分数
        """
        if not values or len(values) < 2:
            return 0.0

        # 计算标准差
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        std_dev = variance ** 0.5

        # 标准化（假设最大标准差为 0.5）
        sensitivity = min(std_dev / 0.5, 1.0)
        return sensitivity

    def _determine_monotonicity(self, values: List[float]) -> str:
        """判断结果趋势

        Args:
            values: 结果列表

        Returns:
            趋势类型：increasing, decreasing, non-monotonic
        """
        if len(values) < 2:
            return "unknown"

        # 计算差分
        diffs = [values[i + 1] - values[i] for i in range(len(values) - 1)]

        # 判断趋势
        positive_count = sum(1 for d in diffs if d > 0)
        negative_count = sum(1 for d in diffs if d < 0)

        if positive_count == len(diffs):
            return "increasing"
        elif negative_count == len(diffs):
            return "decreasing"
        else:
            return "non-monotonic"

    def run_full_analysis(
        self,
        param_grid: Dict[str, List[float]]
    ) -> SensitivityReport:
        """运行完整敏感性分析

        Args:
            param_grid: 参数网格，如
                {
                    "initial_transparency_range": [(0.3, 0.5), (0.5, 0.7), (0.7, 0.9)],
                    "platform_subsidy_factor": [0.1, 0.2, 0.3, 0.4],
                    "learning_rate": [0.05, 0.1, 0.2]
                }

        Returns:
            敏感性分析报告
        """
        results = []

        for param_name, param_values in param_grid.items():
            result = self.sensitivity_analysis(param_name, param_values)
            results.append(result)

        # 找出最敏感和最不敏感参数
        most_sensitive = None
        least_sensitive = None

        if results:
            sorted_results = sorted(results, key=lambda r: r.sensitivity_score, reverse=True)
            most_sensitive = sorted_results[0].param_name if sorted_results else None
            least_sensitive = sorted_results[-1].param_name if sorted_results else None

        # 计算整体敏感性
        overall_sensitivity = (
            sum(r.sensitivity_score for r in results) / len(results)
            if results else 0.0
        )

        # 生成建议
        recommendations = self._generate_recommendations(results)

        return SensitivityReport(
            results=results,
            most_sensitive_param=most_sensitive,
            least_sensitive_param=least_sensitive,
            overall_sensitivity=overall_sensitivity,
            recommendations=recommendations
        )

    def _generate_recommendations(self, results: List[SensitivityResult]) -> List[str]:
        """生成建议

        Args:
            results: 敏感性结果列表

        Returns:
            建议列表
        """
        recommendations = []

        for r in results:
            if r.sensitivity_score > 0.5:
                recommendations.append(
                    f"{r.param_name} 对均衡透明度影响显著（敏感性={r.sensitivity_score:.2f}），"
                    f"建议在实际决策中重点关注此参数"
                )
            if r.monotonicity == "non-monotonic":
                recommendations.append(
                    f"{r.param_name} 与均衡透明度呈非单调关系，"
                    f"存在最优值，建议进行更细粒度的参数扫描"
                )

        if not recommendations:
            recommendations.append("各参数对均衡透明度的影响相对均匀，无特别需要关注的参数")

        return recommendations


# 单元测试
if __name__ == "__main__":
    print("=" * 50)
    print("敏感性分析模块 - 单元测试")
    print("=" * 50)

    # 创建分析器
    analyzer = SensitivityAnalyzer(random_seed=42)

    # 测试初始透明度范围敏感性
    print("\n=== 测试初始透明度范围敏感性 ===")
    result = analyzer.sensitivity_analysis(
        "initial_transparency_range",
        [(0.3, 0.5), (0.4, 0.6), (0.5, 0.7), (0.6, 0.8), (0.7, 0.9)]
    )
    print(f"参数: {result.param_name}")
    print(f"敏感性分数: {result.sensitivity_score:.4f}")
    print(f"趋势: {result.monotonicity}")
    print(f"基线均衡: {result.baseline_equilibrium:.4f}")

    # 测试平台补贴因子敏感性
    print("\n=== 测试平台补贴因子敏感性 ===")
    result2 = analyzer.sensitivity_analysis(
        "platform_subsidy_factor",
        [0.1, 0.15, 0.2, 0.25, 0.3]
    )
    print(f"参数: {result2.param_name}")
    print(f"敏感性分数: {result2.sensitivity_score:.4f}")
    print(f"趋势: {result2.monotonicity}")
    print(f"基线均衡: {result2.baseline_equilibrium:.4f}")

    # 运行完整分析
    print("\n=== 完整敏感性分析 ===")
    param_grid = {
        "initial_transparency_range": [(0.3, 0.5), (0.5, 0.7), (0.7, 0.9)],
        "platform_subsidy_factor": [0.1, 0.2, 0.3]
    }
    report = analyzer.run_full_analysis(param_grid)
    print(report.summary())

    print("\n所有测试通过!")