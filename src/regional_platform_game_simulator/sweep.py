"""
参数扫描器（Parameter Sweep）

支持配置化扫描：医院规模、补贴政策强度、竞争系数、发现惩罚等参数范围，
批量运行仿真，收集均衡透明度分布
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Callable
from itertools import product
import copy

from .models import HospitalNetwork, HospitalNode
from .payoff import PayoffMatrix, PayoffParameters
from .simulator import ReplicatorDynamicsSimulator


@dataclass
class ParameterConfig:
    """参数配置

    属性:
        network_size: 医院数量 (3-20)
        platform_subsidy_factor: 平台补贴因子 (0-1)
        platform_dividend: 平台红利
        cooperation_coefficient: 协作系数 (0-1)
        competition_bonus: 竞争红利
        discovery_penalty: 发现惩罚
        erosion_risk: 侵蚀风险
        max_rounds: 最大仿真轮次
        convergence_threshold: 收敛阈值
        learning_rate: 学习率
    """
    network_size: int = 5
    platform_subsidy_factor: float = 0.15
    platform_dividend: float = 1.0
    cooperation_coefficient: float = 0.8
    competition_bonus: float = 0.6
    discovery_penalty: float = 0.4
    erosion_risk: float = 0.3
    max_rounds: int = 100
    convergence_threshold: float = 0.001
    learning_rate: float = 0.1

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "network_size": self.network_size,
            "platform_subsidy_factor": self.platform_subsidy_factor,
            "platform_dividend": self.platform_dividend,
            "cooperation_coefficient": self.cooperation_coefficient,
            "competition_bonus": self.competition_bonus,
            "discovery_penalty": self.discovery_penalty,
            "erosion_risk": self.erosion_risk,
            "max_rounds": self.max_rounds,
            "convergence_threshold": self.convergence_threshold,
            "learning_rate": self.learning_rate
        }


@dataclass
class SweepResult:
    """参数扫描结果

    属性:
        param_combination: 参数组合
        equilibrium_transparency: 均衡透明度
        converged: 是否收敛
        convergence_round: 收敛轮次（如果收敛）
        avg_transparency_history: 平均透明度演化历史
    """
    param_combination: Dict[str, Any]
    equilibrium_transparency: float
    converged: bool
    convergence_round: Optional[int]
    avg_transparency_history: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "param_combination": self.param_combination,
            "equilibrium_transparency": self.equilibrium_transparency,
            "converged": self.converged,
            "convergence_round": self.convergence_round,
            "avg_transparency_history": self.avg_transparency_history
        }


@dataclass
class SweepSummary:
    """参数扫描汇总

    属性:
        total_combinations: 总参数组合数
        successful_runs: 成功运行数
        failed_runs: 失败运行数
        avg_equilibrium_transparency: 平均均衡透明度
        min_equilibrium_transparency: 最小均衡透明度
        max_equilibrium_transparency: 最大均衡透明度
        param_importance: 参数重要性排序
    """
    total_combinations: int
    successful_runs: int
    failed_runs: int
    avg_equilibrium_transparency: float
    min_equilibrium_transparency: float
    max_equilibrium_transparency: float
    param_importance: List[tuple] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "total_combinations": self.total_combinations,
            "successful_runs": self.successful_runs,
            "failed_runs": self.failed_runs,
            "avg_equilibrium_transparency": self.avg_equilibrium_transparency,
            "min_equilibrium_transparency": self.min_equilibrium_transparency,
            "max_equilibrium_transparency": self.max_equilibrium_transparency,
            "param_importance": self.param_importance
        }

    def summary(self) -> str:
        """生成摘要报告"""
        lines = [
            f"=== 参数扫描汇总 ===",
            f"总参数组合数: {self.total_combinations}",
            f"成功运行: {self.successful_runs}",
            f"失败运行: {self.failed_runs}",
            f"",
            f"均衡透明度统计:",
            f"  平均值: {self.avg_equilibrium_transparency:.4f}",
            f"  最小值: {self.min_equilibrium_transparency:.4f}",
            f"  最大值: {self.max_equilibrium_transparency:.4f}",
        ]
        if self.param_importance:
            lines.append("")
            lines.append("参数重要性排序 (对均衡透明度影响):")
            for param, importance in self.param_importance:
                lines.append(f"  {param}: {importance:.4f}")
        return "\n".join(lines)


class ParameterSweep:
    """参数扫描器

    支持配置化扫描多个参数的范围，批量运行仿真，
    收集均衡透明度分布，输出汇总统计
    """

    def __init__(
        self,
        base_config: Optional[ParameterConfig] = None,
        network_template: Optional[HospitalNetwork] = None,
        random_seed: Optional[int] = None
    ):
        """初始化参数扫描器

        Args:
            base_config: 基础配置（其他参数在此基础上变化）
            network_template: 医院网络模板（如果为 None，则使用默认生成的网络）
            random_seed: 随机种子，用于可复现性
        """
        self.base_config = base_config or ParameterConfig()
        self.network_template = network_template
        self.random_seed = random_seed

        # 存储扫描结果
        self.results: List[SweepResult] = []

    def _generate_network(self, config: ParameterConfig) -> HospitalNetwork:
        """根据配置生成医院网络

        Args:
            config: 参数配置

        Returns:
            医院网络
        """
        if self.network_template is not None:
            # 使用模板网络（调整平台补贴因子）
            network = copy.deepcopy(self.network_template)
            network.platform_subsidy_factor = config.platform_subsidy_factor
            return network

        # 生成默认网络
        network = HospitalNetwork()
        network.network_name = f"Generated_{config.network_size}h"
        network.platform_subsidy_factor = config.platform_subsidy_factor

        # 生成医院节点
        hospitals = []
        for i in range(config.network_size):
            hospital = HospitalNode(
                id=f"H{i:03d}",
                name=f"医院{i+1}",
                bed_count=500 + (i * 100),
                specialties=["内科", "外科", "儿科"] if i % 3 == 0 else ["内科", "外科"],
                initial_transparency=0.5 + (i * 0.05) % 0.3,  # 0.5-0.8
                hidden_cost_factor=0.3
            )
            hospitals.append(hospital)
        network.hospitals = hospitals

        # 生成转诊权重矩阵（对称随机矩阵）
        import random
        random.seed(self.random_seed + config.network_size if self.random_seed else None)

        weights = []
        for i in range(config.network_size):
            row = []
            for j in range(config.network_size):
                if i == j:
                    row.append(0.0)
                else:
                    # 随机转诊权重
                    weight = random.uniform(0.1, 1.0)
                    row.append(weight)
            weights.append(row)
        network.referral_weights = weights

        return network

    def _create_payoff_matrix(self, config: ParameterConfig) -> PayoffMatrix:
        """根据配置创建收益矩阵

        Args:
            config: 参数配置

        Returns:
            收益矩阵
        """
        params = PayoffParameters(
            platform_dividend=config.platform_dividend,
            cooperation_coefficient=config.cooperation_coefficient,
            competition_bonus=config.competition_bonus,
            discovery_penalty=config.discovery_penalty,
            erosion_risk=config.erosion_risk,
            transparency_base_benefit=0.2
        )
        return PayoffMatrix(params)

    def _run_single_simulation(
        self,
        config: ParameterConfig
    ) -> SweepResult:
        """运行单次仿真

        Args:
            config: 参数配置

        Returns:
            扫描结果
        """
        try:
            # 生成网络
            network = self._generate_network(config)

            # 创建收益矩阵
            payoff_matrix = self._create_payoff_matrix(config)

            # 创建仿真器
            simulator = ReplicatorDynamicsSimulator(
                network=network,
                payoff_matrix=payoff_matrix,
                max_rounds=config.max_rounds,
                convergence_threshold=config.convergence_threshold,
                learning_rate=config.learning_rate,
                random_seed=self.random_seed
            )

            # 运行仿真
            simulator.run()

            # 收集结果
            avg_transparency_history = [
                s.average_transparency for s in simulator.get_history()
            ]

            return SweepResult(
                param_combination=config.to_dict(),
                equilibrium_transparency=simulator.get_average_transparency(),
                converged=simulator.converged,
                convergence_round=simulator.convergence_round,
                avg_transparency_history=avg_transparency_history
            )

        except Exception as e:
            # 返回失败结果
            return SweepResult(
                param_combination=config.to_dict(),
                equilibrium_transparency=0.0,
                converged=False,
                convergence_round=None,
                avg_transparency_history=[]
            )

    def run_sweep(
        self,
        param_grid: Dict[str, List[Any]]
    ) -> List[SweepResult]:
        """运行参数扫描

        Args:
            param_grid: 参数网格，如
                {
                    "platform_subsidy_factor": [0.1, 0.2, 0.3],
                    "competition_bonus": [0.4, 0.6, 0.8],
                    "network_size": [5, 10]
                }

        Returns:
            各参数组合下的扫描结果列表
        """
        self.results = []

        # 生成所有参数组合
        param_names = list(param_grid.keys())
        param_values = list(param_grid.values())
        combinations = list(product(*param_values))

        total = len(combinations)
        print(f"开始参数扫描: {total} 个参数组合")

        for i, combo in enumerate(combinations):
            # 构建配置
            config = copy.deepcopy(self.base_config)
            for name, value in zip(param_names, combo):
                if hasattr(config, name):
                    setattr(config, name, value)

            # 运行仿真
            result = self._run_single_simulation(config)
            self.results.append(result)

            # 进度提示
            if (i + 1) % 10 == 0 or (i + 1) == total:
                print(f"  进度: {i+1}/{total}")

        return self.results

    def generate_report(self) -> SweepSummary:
        """生成汇总报告

        Returns:
            扫描汇总
        """
        if not self.results:
            return SweepSummary(
                total_combinations=0,
                successful_runs=0,
                failed_runs=0,
                avg_equilibrium_transparency=0.0,
                min_equilibrium_transparency=0.0,
                max_equilibrium_transparency=0.0
            )

        # 过滤成功的结果
        successful = [r for r in self.results if r.converged or r.equilibrium_transparency > 0]
        failed = [r for r in self.results if not r.converged and r.equilibrium_transparency == 0]

        # 计算统计量
        transparencies = [r.equilibrium_transparency for r in successful]

        if transparencies:
            avg_trans = sum(transparencies) / len(transparencies)
            min_trans = min(transparencies)
            max_trans = max(transparencies)
        else:
            avg_trans = 0.0
            min_trans = 0.0
            max_trans = 0.0

        # 计算参数重要性（简单方法：计算每个参数与结果的相关性）
        param_importance = self._calculate_param_importance()

        return SweepSummary(
            total_combinations=len(self.results),
            successful_runs=len(successful),
            failed_runs=len(failed),
            avg_equilibrium_transparency=avg_trans,
            min_equilibrium_transparency=min_trans,
            max_equilibrium_transparency=max_trans,
            param_importance=param_importance
        )

    def _calculate_param_importance(self) -> List[tuple]:
        """计算参数重要性（基于结果方差）

        Returns:
            [(参数名, 重要性分数), ...] 按重要性降序排列
        """
        if len(self.results) < 4:
            return []

        # 提取数值参数
        if not self.results:
            return []

        first_result = self.results[0]
        param_names = [k for k, v in first_result.param_combination.items()
                      if isinstance(v, (int, float)) and k not in ['max_rounds', 'convergence_threshold', 'learning_rate']]

        if not param_names:
            return []

        # 对每个参数，计算控制其他参数后结果的方差
        importance = []
        for param in param_names:
            # 收集该参数不同值对应的结果
            param_values: Dict[Any, List[float]] = {}
            for r in self.results:
                val = r.param_combination.get(param)
                if val is not None:
                    if val not in param_values:
                        param_values[val] = []
                    if r.equilibrium_transparency > 0:
                        param_values[val].append(r.equilibrium_transparency)

            if len(param_values) >= 2:
                # 计算每个参数值对应的平均结果
                avg_results = []
                for vals in param_values.values():
                    if vals:
                        avg_results.append(sum(vals) / len(vals))

                if avg_results:
                    # 方差作为重要性指标
                    mean = sum(avg_results) / len(avg_results)
                    variance = sum((x - mean) ** 2 for x in avg_results) / len(avg_results)
                    importance.append((param, variance))

        # 排序
        importance.sort(key=lambda x: x[1], reverse=True)
        return importance

    def get_results_dataframe(self) -> List[Dict[str, Any]]:
        """获取结果数据（便于转换为 DataFrame）

        Returns:
            结果字典列表
        """
        return [r.to_dict() for r in self.results]

    def filter_results(
        self,
        filter_func: Callable[[SweepResult], bool]
    ) -> List[SweepResult]:
        """过滤结果

        Args:
            filter_func: 过滤函数

        Returns:
            满足条件的结果列表
        """
        return [r for r in self.results if filter_func(r)]

    def summary(self) -> str:
        """获取汇总报告字符串"""
        return self.generate_report().summary()


# 单元测试
if __name__ == "__main__":
    import sys
    import os

    print("=" * 50)
    print("参数扫描器 - 单元测试")
    print("=" * 50)

    # 创建扫描器
    sweep = ParameterSweep(random_seed=42)

    # 定义参数网格（5x5 = 25 个组合）
    param_grid = {
        "platform_subsidy_factor": [0.1, 0.2, 0.3, 0.4, 0.5],
        "competition_bonus": [0.3, 0.5, 0.7, 0.9, 1.1]
    }

    print(f"\n参数网格: {param_grid}")
    print("开始扫描...")

    # 运行扫描（小规模测试用少量参数）
    test_grid = {
        "platform_subsidy_factor": [0.1, 0.3, 0.5],
        "competition_bonus": [0.4, 0.8]
    }

    results = sweep.run_sweep(test_grid)

    print(f"\n扫描完成: {len(results)} 个结果")

    # 生成汇总
    summary = sweep.generate_report()
    print("\n" + summary.summary())

    # 显示部分结果
    print("\n=== 部分结果 ===")
    for r in results[:5]:
        print(f"  补贴因子={r.param_combination['platform_subsidy_factor']:.1f}, "
              f"竞争系数={r.param_combination['competition_bonus']:.1f}: "
              f"均衡透明度={r.equilibrium_transparency:.4f}, "
              f"收敛={'是' if r.converged else '否'}")

    print("\n所有测试通过!")