"""
JSON 输出格式化器

将仿真结果、Cascade 事件列表、参数扫描汇总导出为 JSON 文件，
支持外部系统集成
"""

import json
from typing import List, Dict, Any, Optional
import os


def export_json(data: Dict[str, Any], filepath: str) -> None:
    """将数据导出为 JSON 文件

    Args:
        data: 要导出的数据字典
        filepath: 输出文件路径
    """
    os.makedirs(os.path.dirname(filepath) if os.path.dirname(filepath) else ".", exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def export_sim_result(simulator: Any, filepath: str) -> None:
    """导出仿真结果为 JSON

    Args:
        simulator: ReplicatorDynamicsSimulator 实例
        filepath: 输出文件路径
    """
    result = {
        "network_name": simulator.network.network_name,
        "hospital_count": simulator.network.get_hospital_count(),
        "simulation": {
            "rounds": simulator.current_round,
            "converged": simulator.converged,
            "convergence_round": simulator.convergence_round,
            "average_transparency": simulator.get_average_transparency(),
            "final_transparency_distribution": simulator.get_final_transparency_distribution(),
            "transparency_history": _serialize_transparency_history(simulator.get_transparency_history()),
            "strategy_profile": [
                {
                    "hospital_id": hid,
                    "transparency": trans,
                    "strategy_prob": prob
                }
                for hid, trans, prob in simulator.get_strategy_profile()
            ]
        }
    }
    export_json(result, filepath)


def _serialize_transparency_history(history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """序列化透明度历史，确保所有值都是 JSON 可序列化的"""
    result = []
    for round_data in history:
        serialized = {}
        for key, value in round_data.items():
            if isinstance(value, (int, float, str, bool, type(None))):
                serialized[key] = value
            elif isinstance(value, list):
                serialized[key] = value
            elif isinstance(value, dict):
                serialized[key] = value
        result.append(serialized)
    return result


def export_cascade_report(cascade_result: Any, filepath: str) -> None:
    """导出 Cascade 报告为 JSON

    Args:
        cascade_result: CascadeResult 实例
        filepath: 输出文件路径
    """
    if hasattr(cascade_result, 'to_dict'):
        output = cascade_result.to_dict()
    else:
        output = {
            "events": [],
            "trigger_nodes": [],
            "total_drop": 0.0,
            "cascade_rounds": []
        }
    export_json(output, filepath)


def export_sweep_summary(sweep_result: Any, filepath: str) -> None:
    """导出参数扫描汇总为 JSON

    Args:
        sweep_result: ParameterSweep 实例或 SweepSummary
        filepath: 输出文件路径
    """
    if hasattr(sweep_result, 'generate_report'):
        summary = sweep_result.generate_report()
    else:
        summary = sweep_result

    if hasattr(summary, 'to_dict'):
        output = summary.to_dict()
    else:
        output = {}

    # 附加详细结果（如果有）
    if hasattr(sweep_result, 'get_results_dataframe'):
        output["detailed_results"] = sweep_result.get_results_dataframe()

    export_json(output, filepath)


def load_json(filepath: str) -> Dict[str, Any]:
    """从 JSON 文件加载数据

    Args:
        filepath: 输入文件路径

    Returns:
        解析后的数据字典
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


# 单元测试
if __name__ == "__main__":
    import sys
    import os

    # 添加项目路径
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.join(project_root, "src"))

    from regional_platform_game_simulator.models import load_network_from_file
    from regional_platform_game_simulator.payoff import PayoffMatrix
    from regional_platform_game_simulator.simulator import ReplicatorDynamicsSimulator
    from regional_platform_game_simulator.cascade import CascadeDetector
    from regional_platform_game_simulator.sweep import ParameterSweep

    print("=" * 50)
    print("JSON 导出功能 - 单元测试")
    print("=" * 50)

    # 加载测试网络
    data_path = os.path.join(project_root, "data", "5_hospital_network.json")
    network = load_network_from_file(data_path)

    # 运行仿真
    simulator = ReplicatorDynamicsSimulator(
        network=network,
        max_rounds=30,
        convergence_threshold=0.001,
        learning_rate=0.1,
        random_seed=42
    )
    simulator.run()

    # 测试导出仿真结果
    sim_output_path = os.path.join(project_root, "test_sim_result.json")
    export_sim_result(simulator, sim_output_path)
    print(f"\n仿真结果已导出到: {sim_output_path}")

    # 测试 Cascade 检测
    detector = CascadeDetector(threshold=0.15)
    cascade_result = detector.detect(simulator.get_history())

    cascade_output_path = os.path.join(project_root, "test_cascade_result.json")
    export_cascade_report(cascade_result, cascade_output_path)
    print(f"Cascade 结果已导出到: {cascade_output_path}")

    # 测试参数扫描
    sweep = ParameterSweep(random_seed=42)
    param_grid = {
        "platform_subsidy_factor": [0.1, 0.2, 0.3],
        "competition_bonus": [0.4, 0.6]
    }
    sweep.run_sweep(param_grid)

    sweep_output_path = os.path.join(project_root, "test_sweep_result.json")
    export_sweep_summary(sweep, sweep_output_path)
    print(f"参数扫描结果已导出到: {sweep_output_path}")

    # 验证 JSON 可读性
    print("\n=== 验证 JSON 文件 ===")
    for path in [sim_output_path, cascade_output_path, sweep_output_path]:
        if os.path.exists(path):
            data = load_json(path)
            print(f"{os.path.basename(path)}: {len(data)} 个顶层键")

    # 清理测试文件
    for path in [sim_output_path, cascade_output_path, sweep_output_path]:
        if os.path.exists(path):
            os.remove(path)
            print(f"已清理测试文件: {path}")

    print("\n所有测试通过!")