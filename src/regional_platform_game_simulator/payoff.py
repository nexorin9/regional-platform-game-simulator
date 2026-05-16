"""
博弈论收益矩阵引擎
Game Theory Payoff Matrix Engine

实现医院间的博弈收益计算，支持双人博弈和多人混合策略博弈
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import math


# 策略枚举
SHARE = "share"  # 共享策略
HIDE = "hide"    # 隐藏策略

# 策略对索引 (0=share, 1=hide)
STRATEGY_INDEX = {SHARE: 0, HIDE: 1}


@dataclass
class PayoffParameters:
    """收益矩阵参数

    属性:
        platform_dividend: 平台红利（双方都选择共享时的基础收益）
        cooperation_coefficient: 协作系数（根据转诊权重等因素调整的协作强度）
        competition_bonus: 竞争红利（单方面隐藏时获得的竞争优势）
        discovery_penalty: 被发现惩罚（共享方发现隐藏方时的惩罚）
        erosion_risk: 侵蚀风险（双方都隐藏时平台长期衰退的风险）
        transparency_base_benefit: 透明度基础收益（共享行为本身带来的信誉等收益）
    """
    platform_dividend: float = 1.0
    cooperation_coefficient: float = 0.8
    competition_bonus: float = 0.6
    discovery_penalty: float = 0.4
    erosion_risk: float = 0.3
    transparency_base_benefit: float = 0.2


class PayoffMatrix:
    """博弈论收益矩阵

    实现医院间的双人博弈收益计算，支持混合策略的期望收益计算
    """

    def __init__(self, parameters: Optional[PayoffParameters] = None):
        """初始化收益矩阵

        Args:
            parameters: 收益参数，如果为 None 则使用默认参数
        """
        self.params = parameters or PayoffParameters()

        # 构建双人博弈收益矩阵
        # 矩阵结构: payoff[i][j] = (医院1收益, 医院2收益)
        # i = 医院1策略 (0=share, 1=hide)
        # j = 医院2策略 (0=share, 1=hide)
        self._matrix = self._build_matrix()

    def _build_matrix(self) -> List[List[Tuple[float, float]]]:
        """构建双人零和博弈收益矩阵

        Returns:
            2x2 收益矩阵，每个元素为 (收益I, 收益II) 元组
        """
        p = self.params

        # 双人博弈收益矩阵
        #            II共享           II隐藏
        # I共享    (合作收益,       (被暴露-损失,     获得竞争优势+惩罚对方)
        #           合作收益)
        # I隐藏    (竞争优势+惩罚,  (侵蚀风险,       竞争红利-侵蚀)
        #           被暴露-损失)      竞争红利)

        # 双方都共享：获得平台红利 × 协作系数 + 透明度基础收益
        both_share = (
            p.platform_dividend * p.cooperation_coefficient + p.transparency_base_benefit,
            p.platform_dividend * p.cooperation_coefficient + p.transparency_base_benefit
        )

        # I共享, II隐藏：I被暴露受损，II获得竞争红利并惩罚了I
        i_share_j_hide = (
            -p.discovery_penalty,
            p.competition_bonus + p.discovery_penalty * 0.5
        )

        # I隐藏, II共享：I获得竞争红利，II被暴露受损
        i_hide_j_share = (
            p.competition_bonus + p.discovery_penalty * 0.5,
            -p.discovery_penalty
        )

        # 双方都隐藏：II获得竞争红利，但平台侵蚀风险影响长期收益
        both_hide = (
            p.competition_bonus - p.erosion_risk,
            p.competition_bonus - p.erosion_risk
        )

        return [
            [both_share, i_share_j_hide],     # I 共享
            [i_hide_j_share, both_hide]        # I 隐藏
        ]

    def get_payoff(self, strategy_i: str, strategy_j: str) -> Tuple[float, float]:
        """获取双人博弈收益

        Args:
            strategy_i: 医院I的策略 ("share" 或 "hide")
            strategy_j: 医院II的策略 ("share" 或 "hide")

        Returns:
            (医院I收益, 医院II收益) 元组

        Raises:
            ValueError: 策略无效
        """
        if strategy_i not in STRATEGY_INDEX or strategy_j not in STRATEGY_INDEX:
            raise ValueError(f"无效策略: {strategy_i}, {strategy_j}，必须为 'share' 或 'hide'")

        i_idx = STRATEGY_INDEX[strategy_i]
        j_idx = STRATEGY_INDEX[strategy_j]

        return self._matrix[i_idx][j_idx]

    def get_payoff_matrix(self) -> List[List[Tuple[float, float]]]:
        """获取完整的收益矩阵

        Returns:
            2x2 收益矩阵
        """
        return self._matrix

    def print_matrix(self) -> str:
        """生成可读的矩阵字符串

        Returns:
            格式化的矩阵字符串
        """
        matrix_str = "=" * 50 + "\n"
        matrix_str += "收益矩阵 (医院I, 医院II)\n"
        matrix_str += "=" * 50 + "\n"
        matrix_str += f"{'':15} {'医院II共享':>15} {'医院II隐藏':>15}\n"
        matrix_str += "-" * 50 + "\n"

        strategies = ["医院I共享", "医院I隐藏"]
        for i, strat in enumerate(strategies):
            share_payoff, hide_payoff = self._matrix[i]
            matrix_str += f"{strat:15} {str(share_payoff):>15} {str(hide_payoff):>15}\n"

        return matrix_str

    def expected_payoff(
        self,
        hospital_idx: int,
        hospital_strategy_prob: float,
        opponent_strategy_prob: float
    ) -> float:
        """计算医院在混合策略下的期望收益

        使用 sigmoid 函数将策略选择概率映射到 [0,1] 区间

        Args:
            hospital_idx: 医院索引 (0 或 1)
            hospital_strategy_prob: 该医院选择共享策略的概率 (0-1)
            opponent_strategy_prob: 对手选择共享策略的概率 (0-1)

        Returns:
            期望收益值
        """
        # 使用 sigmoid 函数平滑策略概率
        p_share_i = self._sigmoid(hospital_strategy_prob)
        p_share_j = self._sigmoid(opponent_strategy_prob)

        # 四种策略组合的收益
        payoff_ss = self._matrix[0][0][hospital_idx]  # 双方都共享
        payoff_sh = self._matrix[0][1][hospital_idx]  # I共享 II隐藏
        payoff_hs = self._matrix[1][0][hospital_idx]  # I隐藏 II共享
        payoff_hh = self._matrix[1][1][hospital_idx]  # 双方都隐藏

        # 期望收益 = Σ(概率 × 收益)
        expected = (
            p_share_i * p_share_j * payoff_ss +
            p_share_i * (1 - p_share_j) * payoff_sh +
            (1 - p_share_i) * p_share_j * payoff_hs +
            (1 - p_share_i) * (1 - p_share_j) * payoff_hh
        )

        return expected

    def expected_payoff_vectorized(
        self,
        hospital_idx: int,
        strategy_probs: List[float]
    ) -> float:
        """向量化计算多人博弈中某医院的期望收益

        Args:
            hospital_idx: 医院索引
            strategy_probs: 所有医院选择共享策略的概率列表

        Returns:
            期望收益
        """
        if hospital_idx >= len(strategy_probs):
            raise ValueError(f"医院索引 {hospital_idx} 超出策略概率列表范围 {len(strategy_probs)}")

        # 该医院和其他医院的策略概率
        p_self = self._sigmoid(strategy_probs[hospital_idx])

        # 计算该医院面对所有其他医院的期望收益
        # 简化为：考虑平均对手策略
        other_probs = [self._sigmoid(p) for i, p in enumerate(strategy_probs) if i != hospital_idx]
        avg_opponent_prob = sum(other_probs) / len(other_probs) if other_probs else 0.5

        # 四种策略组合的收益
        payoff_ss = self._matrix[0][0][hospital_idx]
        payoff_sh = self._matrix[0][1][hospital_idx]
        payoff_hs = self._matrix[1][0][hospital_idx]
        payoff_hh = self._matrix[1][1][hospital_idx]

        expected = (
            p_self * avg_opponent_prob * payoff_ss +
            p_self * (1 - avg_opponent_prob) * payoff_sh +
            (1 - p_self) * avg_opponent_prob * payoff_hs +
            (1 - p_self) * (1 - avg_opponent_prob) * payoff_hh
        )

        return expected

    @staticmethod
    def _sigmoid(x: float) -> float:
        """Sigmoid 函数映射策略选择概率

        将原始概率 [0,1] 通过 sigmoid 映射到更平滑的区间，
        增加策略选择的渐进性

        Args:
            x: 原始概率值 [0, 1]

        Returns:
            Sigmoid 映射后的值 [0.27, 0.73] 附近
        """
        # 使用缩放的 sigmoid 增加区分度
        # 0.5 -> 0.5, 0/1 -> 0.27/0.73
        scaled_x = 3 * (x - 0.5)
        return 1 / (1 + math.exp(-scaled_x))

    def get_dominant_strategy(self) -> Optional[str]:
        """判断是否存在占优策略

        Returns:
            "share", "hide", 或 None（如果不存在占优策略）
        """
        # 检查隐藏是否是占优策略
        hide_vs_share = self._matrix[1][0][0] > self._matrix[0][0][0]  # I隐藏 vs I共享 when J共享
        hide_vs_hide = self._matrix[1][1][0] > self._matrix[0][1][0]  # I隐藏 vs I共享 when J隐藏

        if hide_vs_share and hide_vs_hide:
            return HIDE

        # 检查共享是否是占优策略
        share_vs_share = self._matrix[0][0][0] > self._matrix[1][0][0]
        share_vs_hide = self._matrix[0][1][0] > self._matrix[1][1][0]

        if share_vs_share and share_vs_hide:
            return SHARE

        return None

    def get_nash_equilibrium(self) -> List[Tuple[str, str]]:
        """求解 Nash 均衡点

        Returns:
            Nash 均衡策略对列表
        """
        equilibria = []

        # 纯策略 Nash 均衡
        # 检查 (隐藏, 隐藏) 是否为均衡
        if (self._matrix[1][0][0] <= self._matrix[0][0][0] or  # I改变到共享不增加收益
            self._matrix[1][1][1] <= self._matrix[1][0][1]):  # J改变到共享不增加收益
            pass
        else:
            equilibria.append((HIDE, HIDE))

        # 检查 (共享, 共享) 是否为均衡
        if (self._matrix[0][0][0] <= self._matrix[1][0][0] or  # I改变到隐藏不增加收益
            self._matrix[0][0][1] <= self._matrix[0][1][1]):  # J改变到隐藏不增加收益
            pass
        else:
            equilibria.append((SHARE, SHARE))

        # 混合策略均衡（如果纯策略没有均衡）
        if not equilibria:
            # 在均匀混合下求均衡
            equilibria.append((MIXED_STRATEGY, MIXED_STRATEGY))

        return equilibria

    def get_pareto_optimal(self) -> List[Tuple[str, str]]:
        """求解 Pareto 最优解

        Returns:
            Pareto 最优策略对列表
        """
        # 收益矩阵
        m = self._matrix

        pareto_optimal = []

        # 遍历所有策略对
        for i in range(2):
            for j in range(2):
                is_pareto = True
                current = (m[i][j][0], m[i][j][1])

                # 检查是否存在其他策略对支配当前策略对
                for x in range(2):
                    for y in range(2):
                        if x == i and y == j:
                            continue
                        other = (m[x][y][0], m[x][y][1])
                        # 如果 other 支配 current
                        if other[0] >= current[0] and other[1] >= current[1]:
                            if other[0] > current[0] or other[1] > current[1]:
                                is_pareto = False
                                break
                    if not is_pareto:
                        break

                if is_pareto:
                    strategy_pair = (
                        SHARE if i == 0 else HIDE,
                        SHARE if j == 0 else HIDE
                    )
                    pareto_optimal.append(strategy_pair)

        return pareto_optimal


# 混合策略占位符
MIXED_STRATEGY = "mixed"


# 单元测试
if __name__ == "__main__":
    import sys

    print("=" * 50)
    print("博弈论收益矩阵引擎 - 单元测试")
    print("=" * 50)

    # 创建默认收益矩阵
    payoff = PayoffMatrix()

    print("\n1. 收益矩阵结构:")
    print(payoff.print_matrix())

    print("\n2. 双人博弈收益测试:")
    test_cases = [
        (SHARE, SHARE, "双方共享"),
        (SHARE, HIDE, "I共享 II隐藏"),
        (HIDE, SHARE, "I隐藏 II共享"),
        (HIDE, HIDE, "双方隐藏")
    ]

    for s_i, s_j, desc in test_cases:
        p_i, p_j = payoff.get_payoff(s_i, s_j)
        print(f"  {desc}: I获得 {p_i:.3f}, II获得 {p_j:.3f}")

    print("\n3. 混合策略期望收益测试:")
    prob_pairs = [
        (0.5, 0.5, "双方50%概率共享"),
        (0.8, 0.2, "I大概率共享(0.8), II小概率共享(0.2)"),
        (0.2, 0.8, "I小概率共享(0.2), II大概率共享(0.8)"),
        (1.0, 1.0, "双方必然共享"),
        (0.0, 0.0, "双方必然隐藏")
    ]

    for p_i, p_j, desc in prob_pairs:
        exp_i = payoff.expected_payoff(0, p_i, p_j)
        exp_j = payoff.expected_payoff(1, p_i, p_j)
        print(f"  {desc}:")
        print(f"    I期望收益: {exp_i:.4f}, II期望收益: {exp_j:.4f}")

    print("\n4. 占优策略分析:")
    dominant = payoff.get_dominant_strategy()
    print(f"  占优策略: {dominant if dominant else '无占优策略'}")

    print("\n5. Nash 均衡:")
    equilibria = payoff.get_nash_equilibrium()
    for eq in equilibria:
        print(f"  {eq}")

    print("\n6. Pareto 最优解:")
    pareto = payoff.get_pareto_optimal()
    for p in pareto:
        payoff_val = payoff.get_payoff(p[0], p[1])
        print(f"  {p}: 收益 {payoff_val}")

    print("\n7. 自定义参数测试:")
    custom_params = PayoffParameters(
        platform_dividend=1.5,
        cooperation_coefficient=0.9,
        competition_bonus=0.5,
        discovery_penalty=0.6,
        erosion_risk=0.4
    )
    custom_payoff = PayoffMatrix(custom_params)
    print(custom_payoff.print_matrix())

    print("\n所有测试完成!")