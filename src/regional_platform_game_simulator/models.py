"""
医院网络数据模型
Hospital Network Data Model

定义医院节点和医院网络的结构
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import json
import os


@dataclass
class HospitalNode:
    """医院节点数据类

    属性:
        id: 医院唯一标识符
        name: 医院名称
        bed_count: 床位数
        specialties: 专科列表
        initial_transparency: 初始透明度 (0-1)
        hidden_cost_factor: 隐藏成本因子 (0-1)
    """
    id: str
    name: str
    bed_count: int
    specialties: List[str] = field(default_factory=list)
    initial_transparency: float = 0.5
    hidden_cost_factor: float = 0.3

    def __post_init__(self):
        """验证数据合法性"""
        if not 0 <= self.initial_transparency <= 1:
            raise ValueError(f"initial_transparency 必须在 [0, 1] 范围内: {self.initial_transparency}")
        if not 0 <= self.hidden_cost_factor <= 1:
            raise ValueError(f"hidden_cost_factor 必须在 [0, 1] 范围内: {self.hidden_cost_factor}")
        if self.bed_count < 0:
            raise ValueError(f"bed_count 不能为负数: {self.bed_count}")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "id": self.id,
            "name": self.name,
            "bed_count": self.bed_count,
            "specialties": self.specialties,
            "initial_transparency": self.initial_transparency,
            "hidden_cost_factor": self.hidden_cost_factor
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'HospitalNode':
        """从字典创建医院节点"""
        return cls(
            id=data["id"],
            name=data["name"],
            bed_count=data["bed_count"],
            specialties=data.get("specialties", []),
            initial_transparency=data.get("initial_transparency", 0.5),
            hidden_cost_factor=data.get("hidden_cost_factor", 0.3)
        )


class HospitalNetwork:
    """医院网络

    管理医院节点集合和转诊权重矩阵，支持从 JSON 文件加载
    """

    def __init__(self):
        """初始化空医院网络"""
        self.network_name: str = ""
        self.hospitals: List[HospitalNode] = []
        self.referral_weights: List[List[float]] = []  # 转诊权重矩阵
        self.platform_subsidy_factor: float = 0.15

    def load_from_json(self, filepath: str) -> None:
        """从 JSON 文件加载医院网络数据

        Args:
            filepath: JSON 文件路径

        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 数据格式错误
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"文件不存在: {filepath}")

        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 解析网络元数据
        self.network_name = data.get("network_name", "未命名网络")
        self.platform_subsidy_factor = data.get("platform_subsidy_factor", 0.15)

        # 解析医院节点
        self.hospitals = []
        for h_data in data.get("hospitals", []):
            self.hospitals.append(HospitalNode.from_dict(h_data))

        # 解析转诊权重矩阵
        self.referral_weights = data.get("referral_weights", [])

        # 验证矩阵维度
        n = len(self.hospitals)
        if len(self.referral_weights) != n:
            raise ValueError(f"转诊权重矩阵行数 ({len(self.referral_weights)}) 与医院数量 ({n}) 不匹配")

        for i, row in enumerate(self.referral_weights):
            if len(row) != n:
                raise ValueError(f"转诊权重矩阵第 {i+1} 行列数 ({len(row)}) 与医院数量 ({n}) 不匹配")

    def get_hospital_count(self) -> int:
        """获取医院数量

        Returns:
            医院节点数量
        """
        return len(self.hospitals)

    def get_hospital(self, hospital_id: str) -> Optional[HospitalNode]:
        """根据 ID 获取医院节点

        Args:
            hospital_id: 医院 ID

        Returns:
            医院节点，如果不存在则返回 None
        """
        for hospital in self.hospitals:
            if hospital.id == hospital_id:
                return hospital
        return None

    def get_all_hospital_ids(self) -> List[str]:
        """获取所有医院 ID 列表

        Returns:
            医院 ID 列表
        """
        return [h.id for h in self.hospitals]

    def get_referral_weight(self, from_hospital_id: str, to_hospital_id: str) -> float:
        """获取两家医院间的转诊权重

        Args:
            from_hospital_id: 转出医院 ID
            to_hospital_id: 转入医院 ID

        Returns:
            转诊权重值，如果医院不存在则返回 0.0
        """
        from_index = self._get_hospital_index(from_hospital_id)
        to_index = self._get_hospital_index(to_hospital_id)

        if from_index is None or to_index is None:
            return 0.0

        return self.referral_weights[from_index][to_index]

    def get_adjacency_matrix(self) -> List[List[float]]:
        """获取转诊权重矩阵（邻接矩阵）

        Returns:
            二维权重矩阵
        """
        return self.referral_weights

    def get_neighbors(self, hospital_id: str) -> List[tuple[str, float]]:
        """获取某医院的所有邻居及权重

        Args:
            hospital_id: 医院 ID

        Returns:
            邻居列表 [(邻居医院ID, 转诊权重), ...]
        """
        from_index = self._get_hospital_index(hospital_id)
        if from_index is None:
            return []

        neighbors = []
        for i, weight in enumerate(self.referral_weights[from_index]):
            if weight > 0 and i != from_index:  # 排除自己到自己
                neighbors.append((self.hospitals[i].id, weight))

        return neighbors

    def get_total_referral_weight(self, hospital_id: str) -> float:
        """计算某医院的转诊权重总和

        Args:
            hospital_id: 医院 ID

        Returns:
            转诊权重总和
        """
        neighbors = self.get_neighbors(hospital_id)
        return sum(weight for _, weight in neighbors)

    def _get_hospital_index(self, hospital_id: str) -> Optional[int]:
        """根据医院 ID 获取索引

        Args:
            hospital_id: 医院 ID

        Returns:
            索引值，如果不存在则返回 None
        """
        for i, hospital in enumerate(self.hospitals):
            if hospital.id == hospital_id:
                return i
        return None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "network_name": self.network_name,
            "platform_subsidy_factor": self.platform_subsidy_factor,
            "hospitals": [h.to_dict() for h in self.hospitals],
            "referral_weights": self.referral_weights
        }

    def summary(self) -> str:
        """获取网络摘要信息

        Returns:
            摘要字符串
        """
        return (
            f"网络: {self.network_name}\n"
            f"医院数量: {self.get_hospital_count()}\n"
            f"平台补贴因子: {self.platform_subsidy_factor}\n"
            f"医院列表: {[h.name for h in self.hospitals]}"
        )


def load_network_from_file(filepath: str) -> HospitalNetwork:
    """从文件加载医院网络的便捷函数

    Args:
        filepath: JSON 文件路径

    Returns:
        加载了数据的 HospitalNetwork 实例
    """
    network = HospitalNetwork()
    network.load_from_json(filepath)
    return network


# 单元测试
if __name__ == "__main__":
    import sys

    # 获取项目根目录的 data 路径
    # 假设从 regional-platform-game-simulator/src/regional_platform_game_simulator/ 运行
    # 需要上3级到 regional-platform-game-simulator/，然后进入 data/
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    data_path = os.path.join(project_root, "data", "5_hospital_network.json")

    print(f"测试加载: {data_path}")

    try:
        network = load_network_from_file(data_path)
        print("\n=== 网络加载成功 ===")
        print(network.summary())

        # 测试节点查询
        print("\n=== 节点查询测试 ===")
        h = network.get_hospital("H001")
        if h:
            print(f"H001: {h.name}, 床位数: {h.bed_count}, 透明度: {h.initial_transparency}")

        # 测试邻居查询
        print("\n=== 邻居查询测试 ===")
        neighbors = network.get_neighbors("H001")
        print(f"H001 的邻居: {neighbors}")

        # 测试转诊权重
        print("\n=== 转诊权重测试 ===")
        weight = network.get_referral_weight("H001", "H002")
        print(f"H001 -> H002 转诊权重: {weight}")

        # 测试邻接矩阵
        print("\n=== 邻接矩阵 ===")
        adj = network.get_adjacency_matrix()
        for i, row in enumerate(adj):
            print(f"  {network.hospitals[i].id}: {row}")

        print("\n所有测试通过!")

    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)