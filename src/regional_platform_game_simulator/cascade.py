"""
Cascade 检测引擎
Cascade Detection Engine

检测透明度崩塌路径：记录每次状态转移中透明度跌幅 > threshold 的事件，
标注触发节点和传导路径，输出 cascade 事件列表
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Tuple
from enum import Enum


class TriggerType(Enum):
    """Cascade 触发类型"""
    SUDDEN_DROP = "sudden_drop"  # 突然下跌
    GRADUAL_ACCUMULATION = "gradual_accumulation"  # 渐进累积触发
    CROSS_INFECTION = "cross_infection"  # 交叉感染（邻居医院传导）
    PLATFORM_EFFECT = "platform_effect"  # 平台效应（整体下滑）


@dataclass
class CascadeEvent:
    """Cascade 事件数据类

    属性:
        round: 发生轮次
        hospital_id: 医院ID
        transparency_before: 触发前透明度
        transparency_after: 触发后透明度
        drop幅度: 透明度跌幅
        trigger_type: 触发类型
        propagation_path: 传导路径（传播到的其他医院ID列表）
    """
    round: int
    hospital_id: str
    transparency_before: float
    transparency_after: float
    drop幅度: float
    trigger_type: TriggerType
    propagation_path: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "round": self.round,
            "hospital_id": self.hospital_id,
            "transparency_before": self.transparency_before,
            "transparency_after": self.transparency_after,
            "drop": self.drop幅度,
            "trigger_type": self.trigger_type.value,
            "propagation_path": self.propagation_path
        }

    @property
    def severity(self) -> str:
        """严重程度评级"""
        if self.drop幅度 > 0.5:
            return "critical"
        elif self.drop幅度 > 0.3:
            return "severe"
        elif self.drop幅度 > 0.15:
            return "moderate"
        else:
            return "minor"


@dataclass
class CascadeResult:
    """Cascade 检测结果

    属性:
        events: Cascade 事件列表
        trigger_nodes: 触发节点列表（按时间顺序）
        total_drop: 总体透明度跌幅
        cascade_rounds: Cascade 涉及轮次
    """
    events: List[CascadeEvent] = field(default_factory=list)
    trigger_nodes: List[str] = field(default_factory=list)
    total_drop: float = 0.0
    cascade_rounds: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "events": [e.to_dict() for e in self.events],
            "trigger_nodes": self.trigger_nodes,
            "total_drop": self.total_drop,
            "cascade_rounds": self.cascade_rounds
        }

    def has_cascade(self) -> bool:
        """是否存在 cascade"""
        return len(self.events) > 0

    def summary(self) -> str:
        """生成摘要报告"""
        if not self.has_cascade():
            return "未检测到 cascade 事件"

        lines = [
            f"=== Cascade 检测报告 ===",
            f"Cascade 事件数: {len(self.events)}",
            f"触发节点: {', '.join(self.trigger_nodes)}",
            f"总体透明度跌幅: {self.total_drop:.4f}",
            f"涉及轮次: {self.cascade_rounds}",
            "",
            "详细事件:"
        ]

        for event in self.events:
            lines.append(
                f"  Round {event.round}: {event.hospital_id} "
                f"[{event.transparency_before:.4f} -> {event.transparency_after:.4f}] "
                f"跌幅={event.drop幅度:.4f} ({event.trigger_type.value})"
            )

        return "\n".join(lines)


class CascadeDetector:
    """Cascade 检测器

    从仿真历史中检测透明度崩塌模式
    """

    def __init__(self, threshold: float = 0.15):
        """初始化 Cascade 检测器

        Args:
            threshold: 透明度跌幅阈值（超过此值认为是 cascade），默认 0.15
        """
        self.threshold = threshold
        self._cascade_events: List[CascadeEvent] = []
        self._trigger_nodes: List[str] = []

    def detect(self, simulator_history: List[Any]) -> CascadeResult:
        """从仿真历史中检测 cascade

        Args:
            simulator_history: 仿真快照列表（SimulationSnapshot）

        Returns:
            CascadeResult 检测结果
        """
        if len(simulator_history) < 2:
            return CascadeResult()

        # 收集所有 cascade 事件
        events: List[CascadeEvent] = []
        trigger_nodes: List[str] = []
        cascade_rounds: List[int] = set()

        # 遍历每一轮（跳过第一轮，因为需要计算差值）
        for i in range(1, len(simulator_history)):
            prev_snapshot = simulator_history[i - 1]
            curr_snapshot = simulator_history[i]

            # 遍历当前轮所有医院状态
            for curr_state in curr_snapshot.hospital_states:
                # 在上一轮找到同一医院的状态
                prev_state = self._find_hospital_state(prev_snapshot, curr_state.hospital_id)

                if prev_state is None:
                    continue

                # 计算透明度变化
                drop = prev_state.transparency - curr_state.transparency

                # 超过阈值，检测为 cascade
                if drop > self.threshold:
                    # 判断触发类型
                    trigger_type = self._classify_trigger(
                        prev_snapshot,
                        curr_snapshot,
                        curr_state,
                        drop,
                        i
                    )

                    # 查找传导路径（同一轮透明度的邻居医院）
                    propagation = self._find_propagation(
                        simulator_history,
                        i,
                        curr_state.hospital_id,
                        curr_state.transparency
                    )

                    event = CascadeEvent(
                        round=curr_snapshot.round_number,
                        hospital_id=curr_state.hospital_id,
                        transparency_before=prev_state.transparency,
                        transparency_after=curr_state.transparency,
                        drop幅度=drop,
                        trigger_type=trigger_type,
                        propagation_path=propagation
                    )

                    events.append(event)
                    cascade_rounds.add(curr_snapshot.round_number)

                    # 记录触发节点（首次出现）
                    if curr_state.hospital_id not in trigger_nodes:
                        trigger_nodes.append(curr_state.hospital_id)

        # 按轮次排序事件
        events.sort(key=lambda e: e.round)

        # 计算总体跌幅
        total_drop = sum(e.drop幅度 for e in events)

        return CascadeResult(
            events=events,
            trigger_nodes=trigger_nodes,
            total_drop=total_drop,
            cascade_rounds=sorted(list(cascade_rounds))
        )

    def _find_hospital_state(self, snapshot: Any, hospital_id: str) -> Optional[Any]:
        """在快照中查找医院状态"""
        for state in snapshot.hospital_states:
            if state.hospital_id == hospital_id:
                return state
        return None

    def _classify_trigger(
        self,
        prev_snapshot: Any,
        curr_snapshot: Any,
        curr_state: Any,
        drop: float,
        round_index: int
    ) -> TriggerType:
        """分类 cascade 触发类型"""
        # 如果平均透明度也在下降，且幅度接近，可能是平台效应
        avg_drop = prev_snapshot.average_transparency - curr_snapshot.average_transparency
        if abs(drop - avg_drop) < 0.05:
            return TriggerType.PLATFORM_EFFECT

        # 如果跌幅很大（> 0.3），认为是突然下跌
        if drop > 0.3:
            return TriggerType.SUDDEN_DROP

        # 如果邻居医院在之前轮次有大幅下跌，可能是交叉感染
        for prev_state in prev_snapshot.hospital_states:
            if prev_state.hospital_id == curr_state.hospital_id:
                continue
            # 查找当前轮次该邻居医院的状态
            curr_neighbor = self._find_hospital_state(curr_snapshot, prev_state.hospital_id)
            if curr_neighbor:
                neighbor_drop = prev_state.transparency - curr_neighbor.transparency
                if neighbor_drop > self.threshold and curr_neighbor.transparency < curr_state.transparency:
                    return TriggerType.CROSS_INFECTION

        return TriggerType.GRADUAL_ACCUMULATION

    def _find_propagation(
        self,
        simulator_history: List[Any],
        round_index: int,
        source_hospital_id: str,
        source_transparency: float
    ) -> List[str]:
        """查找传导路径（同轮次透明度的医院）"""
        if round_index >= len(simulator_history):
            return []

        curr_snapshot = simulator_history[round_index]
        propagation: List[str] = []

        for state in curr_snapshot.hospital_states:
            if state.hospital_id == source_hospital_id:
                continue
            # 传导到的医院透明度低于源医院（说明被影响）
            if state.transparency < source_transparency:
                propagation.append(state.hospital_id)

        return propagation

    def get_trigger_nodes(self) -> List[str]:
        """获取触发节点列表

        Returns:
            最早触发崩溃的医院列表（按时间顺序）
        """
        return self._trigger_nodes

    def get_cascade_rounds(self) -> List[int]:
        """获取 cascade 涉及轮次列表"""
        return sorted(list(set(e.round for e in self._cascade_events)))


# 单元测试
if __name__ == "__main__":
    import sys
    import os

    # 添加项目路径
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, project_root)

    from regional_platform_game_simulator.models import HospitalNetwork, load_network_from_file
    from regional_platform_game_simulator.simulator import ReplicatorDynamicsSimulator

    print("=" * 50)
    print("Cascade 检测引擎 - 单元测试")
    print("=" * 50)

    # 加载测试网络
    data_path = os.path.join(project_root, "data", "5_hospital_network.json")
    print(f"\n测试网络: {data_path}")

    try:
        # 加载医院网络
        network = load_network_from_file(data_path)
        print(f"网络加载成功: {network.network_name}")

        # 创建仿真器（使用特殊参数触发 cascade）
        simulator = ReplicatorDynamicsSimulator(
            network=network,
            max_rounds=50,
            convergence_threshold=0.001,
            learning_rate=0.2,  # 较大学习率可能触发 cascade
            random_seed=42
        )

        print("\n=== 运行仿真 ===")
        simulator.run()
        print(f"仿真完成: {simulator.current_round} 轮")

        # 获取仿真历史
        history = simulator.get_history()
        print(f"历史快照数: {len(history)}")

        # 检测 cascade
        print("\n=== Cascade 检测 ===")
        detector = CascadeDetector(threshold=0.15)
        result = detector.detect(history)

        print(result.summary())

        if result.has_cascade():
            print("\n=== Cascade 事件详情 ===")
            for event in result.events:
                print(
                    f"  Round {event.round}: {event.hospital_id} "
                    f"透明度 {event.transparency_before:.4f} -> {event.transparency_after:.4f} "
                    f"(跌幅: {event.drop幅度:.4f}, 类型: {event.trigger_type.value})"
                )
                if event.propagation_path:
                    print(f"    传导路径: {event.propagation_path}")

        print("\n所有测试通过!")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)