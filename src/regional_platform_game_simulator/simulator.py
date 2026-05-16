"""
离散事件仿真器（Replicator Dynamics）
Discrete Event Simulator using Replicator Dynamics

实现医院策略的演化博弈仿真，基于历史收益更新策略分布
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any
from .models import HospitalNetwork, HospitalNode
from .payoff import PayoffMatrix, PayoffParameters, SHARE, HIDE
import random


@dataclass
class HospitalState:
    """医院在仿真过程中的状态

    属性:
        hospital_id: 医院ID
        transparency: 当前透明度 (0-1)
        strategy_prob: 选择共享策略的概率 (0-1)
        cumulative_payoff: 累计收益
        payoff_history: 历史收益列表
    """
    hospital_id: str
    transparency: float
    strategy_prob: float = 0.5  # 初始选择共享策略的概率
    cumulative_payoff: float = 0.0
    payoff_history: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "hospital_id": self.hospital_id,
            "transparency": self.transparency,
            "strategy_prob": self.strategy_prob,
            "cumulative_payoff": self.cumulative_payoff,
            "payoff_history": self.payoff_history
        }


@dataclass
class SimulationSnapshot:
    """仿真过程的快照

    属性:
        round_number: 当前轮次
        hospital_states: 所有医院的状态
        average_transparency: 平均透明度
        convergence_status: 收敛状态
    """
    round_number: int
    hospital_states: List[HospitalState]
    average_transparency: float
    convergence_status: str  # "converged", "running", "max_rounds"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "round_number": self.round_number,
            "hospital_states": [s.to_dict() for s in self.hospital_states],
            "average_transparency": self.average_transparency,
            "convergence_status": self.convergence_status
        }


class ReplicatorDynamicsSimulator:
    """复制者动态博弈仿真器

    使用复制者动态（Replicator Dynamics）模拟多医院策略演化。
    每轮每个医院根据历史收益更新策略，迭代至Nash均衡或达到最大轮次。
    """

    def __init__(
        self,
        network: HospitalNetwork,
        payoff_matrix: Optional[PayoffMatrix] = None,
        max_rounds: int = 100,
        convergence_threshold: float = 0.001,
        learning_rate: float = 0.1,
        random_seed: Optional[int] = None
    ):
        """初始化仿真器

        Args:
            network: 医院网络
            payoff_matrix: 收益矩阵，如果为 None 则使用默认参数
            max_rounds: 最大仿真轮次
            convergence_threshold: 收敛阈值（策略变化小于此值认为收敛）
            learning_rate: 学习率（策略更新步长）
            random_seed: 随机种子，用于可复现性
        """
        self.network = network
        self.payoff_matrix = payoff_matrix or PayoffMatrix()
        self.max_rounds = max_rounds
        self.convergence_threshold = convergence_threshold
        self.learning_rate = learning_rate

        if random_seed is not None:
            random.seed(random_seed)

        # 初始化医院状态
        self.hospital_states: List[HospitalState] = []
        self._initialize_states()

        # 仿真历史
        self.history: List[SimulationSnapshot] = []

        # 当前轮次
        self.current_round: int = 0

        # 收敛状态
        self.converged: bool = False
        self.convergence_round: Optional[int] = None

    def _initialize_states(self) -> None:
        """初始化所有医院的状态"""
        self.hospital_states = []
        for hospital in self.network.hospitals:
            state = HospitalState(
                hospital_id=hospital.id,
                transparency=hospital.initial_transparency,
                strategy_prob=hospital.initial_transparency  # 初始策略概率 = 初始透明度
            )
            self.hospital_states.append(state)

    def _calculate_fitness(self, state: HospitalState) -> float:
        """计算医院的适应度（期望收益）

        基于当前策略概率和所有对手的平均策略计算期望收益

        Args:
            state: 医院状态

        Returns:
            期望收益（适应度）
        """
        hospital_idx = self._get_state_index(state.hospital_id)
        if hospital_idx is None:
            return 0.0

        # 获取该医院和所有对手的策略概率（使用sigmoid映射）
        my_prob = self.payoff_matrix._sigmoid(state.strategy_prob)
        opponent_probs = [
            self.payoff_matrix._sigmoid(s.strategy_prob)
            for i, s in enumerate(self.hospital_states)
            if i != hospital_idx
        ]

        if not opponent_probs:
            return 0.0

        # 双人博弈矩阵的基础收益（以任意一方为参照，计算对医院的收益）
        m = self.payoff_matrix._matrix
        # 使用 hospital_idx % 2 来选择是该医院在不同博弈中的角色
        # 实际上对于多人博弈，我们简化为：计算该医院面对"平均对手"时的收益
        payoff_ss = m[0][0][0]   # 双方共享时收益
        payoff_sh = m[0][1][0]   # 我共享对手隐藏时收益
        payoff_hs = m[1][0][0]   # 我隐藏对手共享时收益
        payoff_hh = m[1][1][0]   # 双方隐藏时收益

        # 计算面对所有对手的平均收益
        total_payoff = 0.0
        for opp_prob in opponent_probs:
            expected = (
                my_prob * opp_prob * payoff_ss +
                my_prob * (1 - opp_prob) * payoff_sh +
                (1 - my_prob) * opp_prob * payoff_hs +
                (1 - my_prob) * (1 - opp_prob) * payoff_hh
            )
            total_payoff += expected

        return total_payoff / len(opponent_probs)

    def _update_strategy(self, state: HospitalState, fitness: float, avg_fitness: float) -> None:
        """根据复制者动态更新策略

        复制者动态: p' = p + learning_rate * p * (fitness - avg_fitness)

        Args:
            state: 医院状态
            fitness: 当前适应度
            avg_fitness: 平均适应度
        """
        if avg_fitness == 0:
            return

        # 策略更新量
        delta = self.learning_rate * state.strategy_prob * (fitness - avg_fitness)

        # 更新策略概率
        new_prob = state.strategy_prob + delta

        # 限制在 [0, 1] 范围内
        new_prob = max(0.0, min(1.0, new_prob))

        # 更新透明度（透明度 = 策略概率）
        state.strategy_prob = new_prob
        state.transparency = new_prob

    def _get_state_index(self, hospital_id: str) -> Optional[int]:
        """根据医院ID获取状态索引"""
        for i, state in enumerate(self.hospital_states):
            if state.hospital_id == hospital_id:
                return i
        return None

    def step(self) -> bool:
        """执行一步仿真

        Returns:
            是否收敛（所有医院策略不再显著变化）
        """
        self.current_round += 1

        # 计算所有医院的适应度
        fitnesses = [self._calculate_fitness(state) for state in self.hospital_states]

        # 计算平均适应度
        avg_fitness = sum(fitnesses) / len(fitnesses) if fitnesses else 0.0

        # 记录上一轮的策略概率
        old_probs = [s.strategy_prob for s in self.hospital_states]

        # 更新所有医院的策略
        for i, state in enumerate(self.hospital_states):
            # 更新累计收益
            state.cumulative_payoff += fitnesses[i]
            state.payoff_history.append(fitnesses[i])

            # 更新策略
            self._update_strategy(state, fitnesses[i], avg_fitness)

        # 检查收敛
        max_change = 0.0
        for i, state in enumerate(self.hospital_states):
            change = abs(state.strategy_prob - old_probs[i])
            max_change = max(max_change, change)

        converged = max_change < self.convergence_threshold

        if converged:
            self.converged = True
            self.convergence_round = self.current_round

        # 记录快照
        self._record_snapshot("converged" if converged else ("running" if self.current_round < self.max_rounds else "max_rounds"))

        return converged

    def _record_snapshot(self, status: str) -> None:
        """记录当前仿真状态快照"""
        avg_transparency = sum(s.transparency for s in self.hospital_states) / len(self.hospital_states)

        snapshot = SimulationSnapshot(
            round_number=self.current_round,
            hospital_states=[HospitalState(
                hospital_id=s.hospital_id,
                transparency=s.transparency,
                strategy_prob=s.strategy_prob,
                cumulative_payoff=s.cumulative_payoff,
                payoff_history=s.payoff_history.copy()
            ) for s in self.hospital_states],
            average_transparency=avg_transparency,
            convergence_status=status
        )
        self.history.append(snapshot)

    def run(self) -> 'ReplicatorDynamicsSimulator':
        """运行完整仿真

        迭代执行 step() 直到收敛或达到最大轮次

        Returns:
            self（支持链式调用）
        """
        self.converged = False
        self.convergence_round = None

        # 记录初始状态
        self._record_snapshot("running")

        # 迭代仿真
        for _ in range(self.max_rounds):
            if self.step():
                break

        # 如果达到最大轮次仍未收敛
        if not self.converged:
            self.convergence_round = None
            if self.current_round >= self.max_rounds:
                self.history[-1] = SimulationSnapshot(
                    round_number=self.current_round,
                    hospital_states=[HospitalState(
                        hospital_id=s.hospital_id,
                        transparency=s.transparency,
                        strategy_prob=s.strategy_prob,
                        cumulative_payoff=s.cumulative_payoff,
                        payoff_history=s.payoff_history.copy()
                    ) for s in self.hospital_states],
                    average_transparency=sum(s.transparency for s in self.hospital_states) / len(self.hospital_states),
                    convergence_status="max_rounds"
                )

        return self

    def get_strategy_profile(self) -> List[Tuple[str, float, float]]:
        """获取当前策略分布

        Returns:
            [(医院ID, 透明度, 策略概率), ...]
        """
        return [
            (state.hospital_id, state.transparency, state.strategy_prob)
            for state in self.hospital_states
        ]

    def get_final_transparency_distribution(self) -> Dict[str, float]:
        """获取最终透明度分布

        Returns:
            {医院ID: 最终透明度}
        """
        return {state.hospital_id: state.transparency for state in self.hospital_states}

    def get_average_transparency(self) -> float:
        """获取平均透明度

        Returns:
            当前平均透明度
        """
        return sum(s.transparency for s in self.hospital_states) / len(self.hospital_states)

    def get_history(self) -> List[SimulationSnapshot]:
        """获取仿真历史

        Returns:
            快照列表
        """
        return self.history

    def get_transparency_history(self) -> List[Dict[str, Any]]:
        """获取透明度演化历史

        Returns:
            每轮的透明度数据
        """
        result = []
        for snapshot in self.history:
            round_data = {
                "round": snapshot.round_number,
                "average_transparency": snapshot.average_transparency,
                "convergence_status": snapshot.convergence_status
            }
            for state in snapshot.hospital_states:
                round_data[f"hospital_{state.hospital_id}"] = state.transparency
            result.append(round_data)
        return result

    def summary(self) -> str:
        """获取仿真摘要"""
        status = "已收敛" if self.converged else f"未收敛(已达{self.current_round}轮)"
        if self.convergence_round:
            status = f"已收敛于第{self.convergence_round}轮"

        lines = [
            f"=== 仿真摘要 ===",
            f"医院数量: {len(self.hospital_states)}",
            f"当前轮次: {self.current_round}",
            f"收敛状态: {status}",
            f"最终平均透明度: {self.get_average_transparency():.4f}",
            "",
            "各医院最终状态:",
        ]

        for state in self.hospital_states:
            lines.append(
                f"  {state.hospital_id}: 透明度={state.transparency:.4f}, "
                f"策略概率={state.strategy_prob:.4f}, 累计收益={state.cumulative_payoff:.4f}"
            )

        return "\n".join(lines)


# 单元测试
if __name__ == "__main__":
    import sys
    import os

    # 加载测试网络
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_path = os.path.join(project_root, "data", "5_hospital_network.json")

    print(f"测试网络: {data_path}")

    try:
        # 加载医院网络
        network = HospitalNetwork()
        network.load_from_json(data_path)
        print(f"网络加载成功: {network.network_name}, {network.get_hospital_count()} 家医院")

        # 创建仿真器
        simulator = ReplicatorDynamicsSimulator(
            network=network,
            max_rounds=50,
            convergence_threshold=0.001,
            learning_rate=0.1,
            random_seed=42
        )

        print("\n=== 初始状态 ===")
        for profile in simulator.get_strategy_profile():
            print(f"  {profile[0]}: 透明度={profile[1]:.4f}, 策略概率={profile[2]:.4f}")

        # 运行仿真
        print("\n=== 运行仿真 ===")
        simulator.run()

        print(f"\n仿真完成: {simulator.current_round} 轮")
        print(f"收敛状态: {'已收敛' if simulator.converged else '未收敛'}")
        if simulator.convergence_round:
            print(f"收敛轮次: {simulator.convergence_round}")

        print("\n=== 最终状态 ===")
        for profile in simulator.get_strategy_profile():
            print(f"  {profile[0]}: 透明度={profile[1]:.4f}, 策略概率={profile[2]:.4f}")

        print(f"\n平均透明度: {simulator.get_average_transparency():.4f}")

        # 输出摘要
        print("\n" + simulator.summary())

        print("\n所有测试通过!")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)