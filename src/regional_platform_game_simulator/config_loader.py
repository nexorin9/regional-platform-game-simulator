"""
配置文件加载器
Configuration Loader

支持 YAML 和 JSON 配置文件读取与校验
"""

import os
import json
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field


@dataclass
class SimulationConfig:
    """仿真参数配置"""
    max_rounds: int = 100
    convergence_threshold: float = 0.001
    learning_rate: float = 0.1
    random_seed: Optional[int] = None


@dataclass
class NetworkConfig:
    """网络参数配置"""
    network_name: str = "default_network"
    network_size: int = 5
    platform_subsidy_factor: float = 0.15
    network_data_path: Optional[str] = None  # JSON network data file path


@dataclass
class PayoffConfig:
    """博弈收益参数配置"""
    platform_bonus: float = 1.0
    collaboration_coefficient: float = 0.5
    competition_bonus: float = 0.8
    detection_penalty: float = 2.0
    erosion_risk: float = 0.3


@dataclass
class OutputConfig:
    """输出格式配置"""
    json_output: Optional[str] = None
    verbose: bool = False
    show_table: bool = True
    show_bar: bool = True


@dataclass
class AppConfig:
    """完整应用配置"""
    simulation: SimulationConfig = field(default_factory=SimulationConfig)
    network: NetworkConfig = field(default_factory=NetworkConfig)
    payoff: PayoffConfig = field(default_factory=PayoffConfig)
    output: OutputConfig = field(default_factory=OutputConfig)


def load_config(filepath: str) -> AppConfig:
    """
    从文件加载配置

    Args:
        filepath: 配置文件路径（支持 .yaml, .yml, .json）

    Returns:
        AppConfig 配置对象

    Raises:
        FileNotFoundError: 配置文件不存在
        ValueError: 配置文件格式错误
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"配置文件不存在: {filepath}")

    file_ext = os.path.splitext(filepath)[1].lower()

    if file_ext in ['.yaml', '.yml']:
        config_data = _load_yaml(filepath)
    elif file_ext == '.json':
        config_data = _load_json(filepath)
    else:
        raise ValueError(f"不支持的配置文件格式: {file_ext}，仅支持 .yaml, .yml, .json")

    return _parse_config(config_data)


def _load_yaml(filepath: str) -> Dict[str, Any]:
    """加载 YAML 配置文件"""
    try:
        import yaml
        with open(filepath, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        raise ImportError("请安装 pyyaml 库: pip install pyyaml")


def _load_json(filepath: str) -> Dict[str, Any]:
    """加载 JSON 配置文件"""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def _parse_config(config_data: Dict[str, Any]) -> AppConfig:
    """解析配置数据为 AppConfig 对象"""
    # 解析仿真配置
    sim_data = config_data.get('simulation', {})
    simulation = SimulationConfig(
        max_rounds=sim_data.get('max_rounds', 100),
        convergence_threshold=sim_data.get('convergence_threshold', 0.001),
        learning_rate=sim_data.get('learning_rate', 0.1),
        random_seed=sim_data.get('random_seed')
    )

    # 解析网络配置
    net_data = config_data.get('network', {})
    network = NetworkConfig(
        network_name=net_data.get('network_name', 'default_network'),
        network_size=net_data.get('network_size', 5),
        platform_subsidy_factor=net_data.get('platform_subsidy_factor', 0.15),
        network_data_path=net_data.get('network_data_path')
    )

    # 解析收益配置
    payoff_data = config_data.get('payoff', {})
    payoff = PayoffConfig(
        platform_bonus=payoff_data.get('platform_bonus', 1.0),
        collaboration_coefficient=payoff_data.get('collaboration_coefficient', 0.5),
        competition_bonus=payoff_data.get('competition_bonus', 0.8),
        detection_penalty=payoff_data.get('detection_penalty', 2.0),
        erosion_risk=payoff_data.get('erosion_risk', 0.3)
    )

    # 解析输出配置
    output_data = config_data.get('output', {})
    output = OutputConfig(
        json_output=output_data.get('json_output'),
        verbose=output_data.get('verbose', False),
        show_table=output_data.get('show_table', True),
        show_bar=output_data.get('show_bar', True)
    )

    return AppConfig(
        simulation=simulation,
        network=network,
        payoff=payoff,
        output=output
    )


def validate_config(config: AppConfig) -> List[str]:
    """
    校验配置参数合法性

    Args:
        config: AppConfig 配置对象

    Returns:
        错误消息列表（空列表表示配置合法）
    """
    errors = []

    # 校验仿真参数
    if config.simulation.max_rounds <= 0:
        errors.append("simulation.max_rounds 必须大于 0")
    if config.simulation.max_rounds > 10000:
        errors.append("simulation.max_rounds 不能超过 10000")

    if config.simulation.convergence_threshold <= 0:
        errors.append("simulation.convergence_threshold 必须大于 0")
    if config.simulation.convergence_threshold >= 1:
        errors.append("simulation.convergence_threshold 必须小于 1")

    if config.simulation.learning_rate <= 0:
        errors.append("simulation.learning_rate 必须大于 0")
    if config.simulation.learning_rate > 1:
        errors.append("simulation.learning_rate 不能超过 1")

    # 校验网络参数
    if config.network.network_size <= 0:
        errors.append("network.network_size 必须大于 0")
    if config.network.network_size > 1000:
        errors.append("network.network_size 不能超过 1000")

    if config.network.platform_subsidy_factor < 0:
        errors.append("network.platform_subsidy_factor 不能为负数")
    if config.network.platform_subsidy_factor > 1:
        errors.append("network.platform_subsidy_factor 不能超过 1")

    # 校验收益参数
    if config.payoff.platform_bonus < 0:
        errors.append("payoff.platform_bonus 不能为负数")

    if config.payoff.collaboration_coefficient < 0:
        errors.append("payoff.collaboration_coefficient 不能为负数")
    if config.payoff.collaboration_coefficient > 1:
        errors.append("payoff.collaboration_coefficient 不能超过 1")

    if config.payoff.competition_bonus < 0:
        errors.append("payoff.competition_bonus 不能为负数")

    if config.payoff.detection_penalty < 0:
        errors.append("payoff.detection_penalty 不能为负数")

    if config.payoff.erosion_risk < 0:
        errors.append("payoff.erosion_risk 不能为负数")
    if config.payoff.erosion_risk > 1:
        errors.append("payoff.erosion_risk 不能超过 1")

    return errors


def config_to_dict(config: AppConfig) -> Dict[str, Any]:
    """将配置对象转换为字典"""
    return {
        'simulation': {
            'max_rounds': config.simulation.max_rounds,
            'convergence_threshold': config.simulation.convergence_threshold,
            'learning_rate': config.simulation.learning_rate,
            'random_seed': config.simulation.random_seed
        },
        'network': {
            'network_name': config.network.network_name,
            'network_size': config.network.network_size,
            'platform_subsidy_factor': config.network.platform_subsidy_factor,
            'network_data_path': config.network.network_data_path
        },
        'payoff': {
            'platform_bonus': config.payoff.platform_bonus,
            'collaboration_coefficient': config.payoff.collaboration_coefficient,
            'competition_bonus': config.payoff.competition_bonus,
            'detection_penalty': config.payoff.detection_penalty,
            'erosion_risk': config.payoff.erosion_risk
        },
        'output': {
            'json_output': config.output.json_output,
            'verbose': config.output.verbose,
            'show_table': config.output.show_table,
            'show_bar': config.output.show_bar
        }
    }


def dict_to_config(config_dict: Dict[str, Any]) -> AppConfig:
    """从字典转换为配置对象"""
    return _parse_config(config_dict)