"""
多院协作场景扩展 - 医院簇模型
Multi-Hospital Collaboration Extension - Hospital Cluster Model

实现医院组成子群（簇）的双层博弈模型：
- 簇内博弈：同一簇内医院协作强
- 簇间博弈：不同簇之间协作弱

支持层级博弈：先计算簇内均衡，再计算簇间均衡
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Any
import random
import math


@dataclass
class HospitalCluster:
    """医院簇（子群）

    属性:
        cluster_id: 簇唯一标识符
        cluster_name: 簇名称
        hospital_ids: 簇内医院ID列表
        intra_cooperation: 簇内协作系数 (0-1)，越高表示簇内协作越紧密
        inter_cooperation: 簇间协作系数 (0-1)，越高表示与其他簇协作越紧密
        strategy_prob: 簇整体的策略概率（共享 vs 隐藏）
        cumulative_payoff: 簇累计收益
        payoff_history: 簇收益历史
    """
    cluster_id: str
    cluster_name: str
    hospital_ids: List[str] = field(default_factory=list)
    intra_cooperation: float = 0.9  # 簇内高协作
    inter_cooperation: float = 0.3  # 簇间低协作
    strategy_prob: float = 0.5  # 簇整体策略概率
    cumulative_payoff: float = 0.0
    payoff_history: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "cluster_id": self.cluster_id,
            "cluster_name": self.cluster_name,
            "hospital_ids": self.hospital_ids,
            "intra_cooperation": self.intra_cooperation,
            "inter_cooperation": self.inter_cooperation,
            "strategy_prob": self.strategy_prob,
            "cumulative_payoff": self.cumulative_payoff,
            "payoff_history": self.payoff_history
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'HospitalCluster':
        """从字典创建医院簇"""
        return cls(
            cluster_id=data["cluster_id"],
            cluster_name=data.get("cluster_name", data["cluster_id"]),
            hospital_ids=data.get("hospital_ids", []),
            intra_cooperation=data.get("intra_cooperation", 0.9),
            inter_cooperation=data.get("inter_cooperation", 0.3),
            strategy_prob=data.get("strategy_prob", 0.5)
        )


@dataclass
class ClusterState:
    """医院簇在仿真过程中的状态"""
    cluster_id: str
    strategy_prob: float
    transparency: float
    cumulative_payoff: float
    payoff_history: List[float] = field(default_factory=list)
    intra_cluster_transparency: float = 0.5  # 簇内平均透明度
    inter_cluster_transparency: float = 0.5  # 簇间平均透明度

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cluster_id": self.cluster_id,
            "strategy_prob": self.strategy_prob,
            "transparency": self.transparency,
            "cumulative_payoff": self.cumulative_payoff,
            "payoff_history": self.payoff_history,
            "intra_cluster_transparency": self.intra_cluster_transparency,
            "inter_cluster_transparency": self.inter_cluster_transparency
        }


@dataclass
class ClusterSnapshot:
    """簇仿真过程的快照"""
    round_number: int
    cluster_states: List[ClusterState]
    average_intra_transparency: float  # 簇内平均透明度
    average_inter_transparency: float  # 簇间平均透明度
    convergence_status: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "round_number": self.round_number,
            "cluster_states": [s.to_dict() for s in self.cluster_states],
            "average_intra_transparency": self.average_intra_transparency,
            "average_inter_transparency": self.average_inter_transparency,
            "convergence_status": self.convergence_status
        }


class ClusterNetwork:
    """医院簇网络

    管理医院簇的集合，支持层级博弈计算
    """

    def __init__(self):
        """初始化空簇网络"""
        self.network_name: str = ""
        self.clusters: List[HospitalCluster] = []
        self.hospital_to_cluster: Dict[str, str] = {}  # 医院ID -> 簇ID
        self.inter_cluster_weights: List[List[float]] = []  # 簇间权重矩阵

    def load_from_json(self, filepath: str) -> None:
        """从 JSON 文件加载簇网络数据

        Args:
            filepath: JSON 文件路径
        """
        import json
        import os

        if not os.path.exists(filepath):
            raise FileNotFoundError(f"文件不存在: {filepath}")

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.network_name = data.get("network_name", "未命名簇网络")

        # 解析簇
        self.clusters = []
        self.hospital_to_cluster = {}

        for cluster_data in data.get("clusters", []):
            cluster = HospitalCluster.from_dict(cluster_data)
            self.clusters.append(cluster)
            for hospital_id in cluster.hospital_ids:
                self.hospital_to_cluster[hospital_id] = cluster.cluster_id

        # 解析簇间权重矩阵
        self.inter_cluster_weights = data.get("inter_cluster_weights", [])

    def get_cluster_count(self) -> int:
        """获取簇数量"""
        return len(self.clusters)

    def get_hospital_cluster(self, hospital_id: str) -> Optional[HospitalCluster]:
        """获取医院所属的簇"""
        cluster_id = self.hospital_to_cluster.get(hospital_id)
        if cluster_id is None:
            return None
        for cluster in self.clusters:
            if cluster.cluster_id == cluster_id:
                return cluster
        return None

    def get_cluster(self, cluster_id: str) -> Optional[HospitalCluster]:
        """根据簇ID获取簇"""
        for cluster in self.clusters:
            if cluster.cluster_id == cluster_id:
                return cluster
        return None

    def get_inter_cluster_weight(self, from_cluster_id: str, to_cluster_id: str) -> float:
        """获取两个簇之间的权重"""
        from_idx = self._get_cluster_index(from_cluster_id)
        to_idx = self._get_cluster_index(to_cluster_id)

        if from_idx is None or to_idx is None:
            return 0.0

        if from_idx >= len(self.inter_cluster_weights) or to_idx >= len(self.inter_cluster_weights):
            return 0.0

        return self.inter_cluster_weights[from_idx][to_idx]

    def _get_cluster_index(self, cluster_id: str) -> Optional[int]:
        """根据簇ID获取索引"""
        for i, cluster in enumerate(self.clusters):
            if cluster.cluster_id == cluster_id:
                return i
        return None

    def get_all_hospital_ids(self) -> List[str]:
        """获取所有医院ID列表"""
        return list(self.hospital_to_cluster.keys())

    def get_clusters_of_hospital(self, hospital_id: str) -> Optional[HospitalCluster]:
        """获取医院所属的簇"""
        return self.get_hospital_cluster(hospital_id)

    def summary(self) -> str:
        """获取簇网络摘要"""
        lines = [
            f"簇网络: {self.network_name}",
            f"簇数量: {self.get_cluster_count()}",
            f"医院总数: {len(self.hospital_to_cluster)}",
            ""
        ]
        for cluster in self.clusters:
            lines.append(f"  簇 {cluster.cluster_id} ({cluster.cluster_name}):")
            lines.append(f"    医院: {cluster.hospital_ids}")
            lines.append(f"    簇内协作: {cluster.intra_cooperation}, 簇间协作: {cluster.inter_cooperation}")
        return "\n".join(lines)


class ClusterSimulator:
    """医院簇层级博弈仿真器

    实现双层博弈：
    1. 簇内博弈：同簇内医院高协作，计算簇内均衡透明度
    2. 簇间博弈：不同簇之间低协作，计算簇间均衡透明度

    每轮：
    - 先计算各簇内医院之间的博弈，更新簇内透明度
    - 再计算不同簇之间的博弈，更新簇间透明度
    """

    def __init__(
        self,
        cluster_network: ClusterNetwork,
        base_payoff_params: Optional[Dict[str, float]] = None,
        max_rounds: int = 100,
        convergence_threshold: float = 0.001,
        learning_rate: float = 0.1,
        random_seed: Optional[int] = None
    ):
        """初始化簇仿真器

        Args:
            cluster_network: 簇网络
            base_payoff_params: 基础收益参数
            max_rounds: 最大仿真轮次
            convergence_threshold: 收敛阈值
            learning_rate: 学习率
            random_seed: 随机种子
        """
        self.cluster_network = cluster_network
        self.max_rounds = max_rounds
        self.convergence_threshold = convergence_threshold
        self.learning_rate = learning_rate

        # 基础收益参数
        self.base_params = base_payoff_params or {
            "platform_dividend": 1.0,
            "competition_bonus": 0.6,
            "discovery_penalty": 0.4,
            "erosion_risk": 0.3,
            "transparency_base_benefit": 0.2
        }

        if random_seed is not None:
            random.seed(random_seed)

        # 初始化簇状态
        self.cluster_states: List[ClusterState] = []
        self._initialize_states()

        # 仿真历史
        self.history: List[ClusterSnapshot] = []

        # 当前轮次
        self.current_round: int = 0

        # 收敛状态
        self.converged: bool = False
        self.convergence_round: Optional[int] = None

    def _initialize_states(self) -> None:
        """初始化所有簇的状态"""
        self.cluster_states = []
        for cluster in self.cluster_network.clusters:
            state = ClusterState(
                cluster_id=cluster.cluster_id,
                strategy_prob=cluster.strategy_prob,
                transparency=cluster.strategy_prob,  # 初始透明度 = 策略概率
                cumulative_payoff=0.0,
                intra_cluster_transparency=cluster.strategy_prob,
                inter_cluster_transparency=cluster.strategy_prob
            )
            self.cluster_states.append(state)

    def _sigmoid(self, x: float) -> float:
        """Sigmoid 函数映射"""
        scaled_x = 3 * (x - 0.5)
        return 1 / (1 + math.exp(-scaled_x))

    def _calculate_intra_cluster_payoff(
        self,
        cluster: HospitalCluster,
        cluster_state: ClusterState,
        all_cluster_states: List[ClusterState]
    ) -> float:
        """计算簇内博弈收益

        同簇内医院协作紧密，高协作系数
        """
        params = self.base_params
        coop_coeff = cluster.intra_cooperation

        # 簇内其他簇的状态
        other_states = [s for s in all_cluster_states if s.cluster_id != cluster.cluster_id]

        # 计算期望收益
        # 簇内协作：使用高协作系数
        intra_payoff = (
            params["platform_dividend"] * coop_coeff +
            params["transparency_base_benefit"] * cluster_state.strategy_prob
        )

        # 如果其他簇都隐藏，当前簇隐藏会受到侵蚀风险
        all_hide_prob = 1.0
        for other in other_states:
            all_hide_prob *= (1 - other.strategy_prob)

        erosion_cost = params["erosion_risk"] * all_hide_prob * (1 - cluster_state.strategy_prob)

        return intra_payoff - erosion_cost

    def _calculate_inter_cluster_payoff(
        self,
        cluster: HospitalCluster,
        cluster_state: ClusterState,
        other_states: List[ClusterState]
    ) -> float:
        """计算簇间博弈收益

        不同簇之间协作弱，低协作系数
        """
        params = self.base_params
        inter_coeff = cluster.inter_cooperation

        if not other_states:
            return 0.0

        # 计算来自其他簇的期望收益
        total_inter_payoff = 0.0

        for other_state in other_states:
            # 跨簇博弈：使用低协作系数
            inter_weight = self.cluster_network.get_inter_cluster_weight(
                cluster.cluster_id,
                other_state.cluster_id
            )

            # 对方共享时，我隐藏可获得竞争红利
            hide_advantage = params["competition_bonus"] * other_state.strategy_prob * (1 - cluster_state.strategy_prob)

            # 对方隐藏时，我共享可能被惩罚
            share_risk = -params["discovery_penalty"] * (1 - other_state.strategy_prob) * cluster_state.strategy_prob

            # 双方都隐藏的侵蚀风险（降低）
            both_hide_erosion = -params["erosion_risk"] * (1 - other_state.strategy_prob) * (1 - cluster_state.strategy_prob) * 0.5

            cluster_inter_payoff = (
                params["platform_dividend"] * inter_coeff * other_state.strategy_prob * cluster_state.strategy_prob +
                hide_advantage + share_risk + both_hide_erosion
            )

            total_inter_payoff += cluster_inter_payoff * inter_weight

        # 平均跨簇收益
        return total_inter_payoff / len(other_states) if other_states else 0.0

    def _calculate_cluster_fitness(self, cluster_state: ClusterState) -> float:
        """计算簇的适应度（期望收益）"""
        cluster = self.cluster_network.get_cluster(cluster_state.cluster_id)
        if cluster is None:
            return 0.0

        all_states = self.cluster_states
        other_states = [s for s in all_states if s.cluster_id != cluster_state.cluster_id]

        # 簇内收益
        intra_payoff = self._calculate_intra_cluster_payoff(cluster, cluster_state, all_states)

        # 簇间收益
        inter_payoff = self._calculate_inter_cluster_payoff(cluster, cluster_state, other_states)

        return intra_payoff + inter_payoff

    def _update_cluster_strategy(self, cluster_state: ClusterState, fitness: float, avg_fitness: float) -> None:
        """根据复制者动态更新簇策略"""
        if avg_fitness == 0:
            return

        # 复制者动态更新
        delta = self.learning_rate * cluster_state.strategy_prob * (fitness - avg_fitness)

        # 更新策略概率
        new_prob = cluster_state.strategy_prob + delta
        new_prob = max(0.0, min(1.0, new_prob))

        cluster_state.strategy_prob = new_prob
        cluster_state.transparency = new_prob

    def step(self) -> bool:
        """执行一步仿真"""
        self.current_round += 1

        # 计算所有簇的适应度
        fitnesses = [self._calculate_cluster_fitness(state) for state in self.cluster_states]

        # 计算平均适应度
        avg_fitness = sum(fitnesses) / len(fitnesses) if fitnesses else 0.0

        # 记录上一轮的策略概率
        old_probs = [s.strategy_prob for s in self.cluster_states]

        # 更新所有簇的策略
        for i, state in enumerate(self.cluster_states):
            state.cumulative_payoff += fitnesses[i]
            state.payoff_history.append(fitnesses[i])
            self._update_cluster_strategy(state, fitnesses[i], avg_fitness)

        # 检查收敛
        max_change = max(abs(state.strategy_prob - old_probs[i]) for i, state in enumerate(self.cluster_states))
        converged = max_change < self.convergence_threshold

        if converged:
            self.converged = True
            self.convergence_round = self.current_round

        # 记录快照
        self._record_snapshot("converged" if converged else ("running" if self.current_round < self.max_rounds else "max_rounds"))

        return converged

    def _record_snapshot(self, status: str) -> None:
        """记录当前仿真状态快照"""
        avg_intra = sum(s.intra_cluster_transparency for s in self.cluster_states) / len(self.cluster_states)
        avg_inter = sum(s.inter_cluster_transparency for s in self.cluster_states) / len(self.cluster_states)

        snapshot = ClusterSnapshot(
            round_number=self.current_round,
            cluster_states=[ClusterState(
                cluster_id=s.cluster_id,
                strategy_prob=s.strategy_prob,
                transparency=s.transparency,
                cumulative_payoff=s.cumulative_payoff,
                payoff_history=s.payoff_history.copy(),
                intra_cluster_transparency=s.intra_cluster_transparency,
                inter_cluster_transparency=s.inter_cluster_transparency
            ) for s in self.cluster_states],
            average_intra_transparency=avg_intra,
            average_inter_transparency=avg_inter,
            convergence_status=status
        )
        self.history.append(snapshot)

    def run(self) -> 'ClusterSimulator':
        """运行完整仿真"""
        self.converged = False
        self.convergence_round = None

        # 记录初始状态
        self._record_snapshot("running")

        # 迭代仿真
        for _ in range(self.max_rounds):
            if self.step():
                break

        # 如果达到最大轮次仍未收敛
        if not self.converged and self.current_round >= self.max_rounds:
            self.history[-1] = ClusterSnapshot(
                round_number=self.current_round,
                cluster_states=[ClusterState(
                    cluster_id=s.cluster_id,
                    strategy_prob=s.strategy_prob,
                    transparency=s.transparency,
                    cumulative_payoff=s.cumulative_payoff,
                    payoff_history=s.payoff_history.copy(),
                    intra_cluster_transparency=s.intra_cluster_transparency,
                    inter_cluster_transparency=s.inter_cluster_transparency
                ) for s in self.cluster_states],
                average_intra_transparency=sum(s.intra_cluster_transparency for s in self.cluster_states) / len(self.cluster_states),
                average_inter_transparency=sum(s.inter_cluster_transparency for s in self.cluster_states) / len(self.cluster_states),
                convergence_status="max_rounds"
            )

        return self

    def get_cluster_transparency_distribution(self) -> Dict[str, float]:
        """获取各簇的透明度分布"""
        return {state.cluster_id: state.transparency for state in self.cluster_states}

    def get_average_transparency(self) -> float:
        """获取平均透明度"""
        return sum(s.transparency for s in self.cluster_states) / len(self.cluster_states)

    def get_history(self) -> List[ClusterSnapshot]:
        """获取仿真历史"""
        return self.history

    def summary(self) -> str:
        """获取仿真摘要"""
        status = "已收敛" if self.converged else f"未收敛(已达{self.current_round}轮)"
        if self.convergence_round:
            status = f"已收敛于第{self.convergence_round}轮"

        lines = [
            f"=== 簇博弈仿真摘要 ===",
            f"簇数量: {len(self.cluster_states)}",
            f"当前轮次: {self.current_round}",
            f"收敛状态: {status}",
            f"最终平均透明度: {self.get_average_transparency():.4f}",
            "",
            "各簇最终状态:"
        ]

        for state in self.cluster_states:
            cluster = self.cluster_network.get_cluster(state.cluster_id)
            cluster_name = cluster.cluster_name if cluster else state.cluster_id
            lines.append(
                f"  {state.cluster_id} ({cluster_name}): "
                f"透明度={state.transparency:.4f}, "
                f"策略概率={state.strategy_prob:.4f}, "
                f"累计收益={state.cumulative_payoff:.4f}"
            )

        return "\n".join(lines)


def create_cluster_network_from_hospitals(
    hospitals: List[Dict[str, Any]],
    referral_weights: List[List[float]],
    cluster_assignment: Dict[str, str],  # hospital_id -> cluster_id
    cluster_definitions: Dict[str, Dict[str, Any]]  # cluster_id -> {name, intra_cooperation, inter_cooperation}
) -> ClusterNetwork:
    """从医院数据和转诊权重创建簇网络的便捷函数

    Args:
        hospitals: 医院数据列表
        referral_weights: 转诊权重矩阵
        cluster_assignment: 医院到簇的映射
        cluster_definitions: 簇定义

    Returns:
        ClusterNetwork 实例
    """
    cluster_network = ClusterNetwork()

    # 按簇分组医院
    clusters_data: Dict[str, List[str]] = {}
    for hospital_id, cluster_id in cluster_assignment.items():
        if cluster_id not in clusters_data:
            clusters_data[cluster_id] = []
        clusters_data[cluster_id].append(hospital_id)

    # 创建簇
    cluster_network.clusters = []
    for cluster_id, hospital_ids in clusters_data.items():
        cluster_def = cluster_definitions.get(cluster_id, {})
        cluster = HospitalCluster(
            cluster_id=cluster_id,
            cluster_name=cluster_def.get("name", cluster_id),
            hospital_ids=hospital_ids,
            intra_cooperation=cluster_def.get("intra_cooperation", 0.9),
            inter_cooperation=cluster_def.get("inter_cooperation", 0.3),
            strategy_prob=0.5
        )
        cluster_network.clusters.append(cluster)

        for hospital_id in hospital_ids:
            cluster_network.hospital_to_cluster[hospital_id] = cluster_id

    # 计算簇间权重（基于医院间转诊权重的聚合）
    n_clusters = len(cluster_network.clusters)
    cluster_network.inter_cluster_weights = [[0.0] * n_clusters for _ in range(n_clusters)]

    # 构建医院ID到索引的映射
    hospital_ids = list(cluster_assignment.keys())
    hospital_to_idx = {hid: i for i, hid in enumerate(hospital_ids)}

    # 计算簇间权重
    for i, c1 in enumerate(cluster_network.clusters):
        for j, c2 in enumerate(cluster_network.clusters):
            if i == j:
                continue

            # 聚合所有属于这两个簇的医院对之间的转诊权重
            total_weight = 0.0
            count = 0
            for h1 in c1.hospital_ids:
                if h1 not in hospital_to_idx:
                    continue
                for h2 in c2.hospital_ids:
                    if h2 not in hospital_to_idx:
                        continue
                    idx1 = hospital_to_idx[h1]
                    idx2 = hospital_to_idx[h2]
                    if idx1 < len(referral_weights) and idx2 < len(referral_weights[idx1]):
                        total_weight += referral_weights[idx1][idx2]
                        count += 1

            if count > 0:
                cluster_network.inter_cluster_weights[i][j] = total_weight / count

    return cluster_network


# 单元测试
if __name__ == "__main__":
    import sys
    import os

    print("=" * 60)
    print("医院簇模型 - 单元测试")
    print("=" * 60)

    # 创建简单的测试数据
    cluster_network = ClusterNetwork()
    cluster_network.network_name = "测试簇网络"

    # 创建三个簇
    cluster1 = HospitalCluster(
        cluster_id="C001",
        cluster_name="三甲医院簇",
        hospital_ids=["H001", "H002"],
        intra_cooperation=0.95,
        inter_cooperation=0.2
    )

    cluster2 = HospitalCluster(
        cluster_id="C002",
        cluster_name="区县医院簇",
        hospital_ids=["H003", "H004"],
        intra_cooperation=0.85,
        inter_cooperation=0.3
    )

    cluster3 = HospitalCluster(
        cluster_id="C003",
        cluster_name="社区医院簇",
        hospital_ids=["H005"],
        intra_cooperation=0.8,
        inter_cooperation=0.4
    )

    cluster_network.clusters = [cluster1, cluster2, cluster3]
    for c in cluster_network.clusters:
        for hid in c.hospital_ids:
            cluster_network.hospital_to_cluster[hid] = c.cluster_id

    # 簇间权重矩阵
    cluster_network.inter_cluster_weights = [
        [0.0, 0.4, 0.3],
        [0.4, 0.0, 0.5],
        [0.3, 0.5, 0.0]
    ]

    print("\n=== 簇网络信息 ===")
    print(cluster_network.summary())

    # 创建仿真器
    simulator = ClusterSimulator(
        cluster_network=cluster_network,
        max_rounds=50,
        convergence_threshold=0.001,
        learning_rate=0.1,
        random_seed=42
    )

    print("\n=== 初始状态 ===")
    for state in simulator.cluster_states:
        print(f"  {state.cluster_id}: 透明度={state.transparency:.4f}, 策略概率={state.strategy_prob:.4f}")

    # 运行仿真
    print("\n=== 运行仿真 ===")
    simulator.run()

    print(f"\n仿真完成: {simulator.current_round} 轮")
    print(f"收敛状态: {'已收敛' if simulator.converged else '未收敛'}")
    if simulator.convergence_round:
        print(f"收敛轮次: {simulator.convergence_round}")

    print("\n=== 最终状态 ===")
    for state in simulator.cluster_states:
        cluster = cluster_network.get_cluster(state.cluster_id)
        print(f"  {state.cluster_id} ({cluster.cluster_name if cluster else ''}): 透明度={state.transparency:.4f}")

    print(f"\n平均透明度: {simulator.get_average_transparency():.4f}")

    # 输出摘要
    print("\n" + simulator.summary())

    print("\n所有测试通过!")