"""
CLI 命令行主入口
Command-Line Interface Entry Point

提供 simulate、cascade、sweep 三个子命令
"""

import argparse
import sys
import os
import json
import importlib
from typing import List, Dict, Any

# 获取包根目录并添加到路径
_package_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(_package_root, "src"))

# Rich 库用于彩色输出
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich.text import Text
from rich import box

from regional_platform_game_simulator.models import HospitalNetwork, load_network_from_file
from regional_platform_game_simulator.payoff import PayoffMatrix, PayoffParameters
from regional_platform_game_simulator.simulator import ReplicatorDynamicsSimulator
from regional_platform_game_simulator.cascade import CascadeDetector, CascadeResult
from regional_platform_game_simulator.sweep import ParameterSweep, ParameterConfig
from regional_platform_game_simulator.config_loader import load_config, validate_config, AppConfig
from regional_platform_game_simulator.sensitivity import SensitivityAnalyzer, SensitivityReport
from regional_platform_game_simulator.cluster import ClusterNetwork, ClusterSimulator, create_cluster_network_from_hospitals

# 创建全局 Console 对象
console = Console()


# ============ 彩色报告生成函数 ============

def print_transparency_table(simulator: ReplicatorDynamicsSimulator) -> None:
    """打印透明度表格（使用 rich）"""
    table = Table(
        title="医院透明度状态",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan"
    )
    table.add_column("医院ID", style="green", width=12)
    table.add_column("当前透明度", justify="right", width=12)
    table.add_column("策略概率", justify="right", width=12)
    table.add_column("累计收益", justify="right", width=12)
    table.add_column("状态", width=10)

    for state in simulator.hospital_states:
        # 透明度状态着色
        transparency = state.transparency
        if transparency >= 0.7:
            status = "[green]高透明[/green]"
        elif transparency >= 0.4:
            status = "[yellow]中透明[/yellow]"
        else:
            status = "[red]低透明[/red]"

        table.add_row(
            state.hospital_id,
            f"{transparency:.4f}",
            f"{state.strategy_prob:.4f}",
            f"{state.cumulative_payoff:.2f}",
            status
        )

    # 添加平均行
    table.add_row(
        "[bold]平均[/bold]",
        f"[bold]{simulator.get_average_transparency():.4f}[/bold]",
        "-",
        "-",
        "-"
    )

    console.print(table)


def print_strategy_bar(simulator: ReplicatorDynamicsSimulator) -> None:
    """打印策略比例柱状图（使用 rich）"""
    console.print("\n[bold]策略分布（共享 vs 隐藏）[/bold]")

    for state in simulator.hospital_states:
        share_prob = state.strategy_prob
        hide_prob = 1 - state.strategy_prob

        # 生成条形图
        bar_length = 30
        share_blocks = int(share_prob * bar_length)
        hide_blocks = bar_length - share_blocks

        bar = "[green]" + "█" * share_blocks + "[/green]" + "[red]" + "█" * hide_blocks + "[/red]"

        console.print(f"  {state.hospital_id:12s} [{bar}] {share_prob:.2f}")


def print_cascade_report(result: CascadeResult) -> None:
    """打印 Cascade 报告（使用 rich）"""
    if not result.has_cascade():
        console.print("[yellow]未检测到 cascade 事件[/yellow]")
        return

    # 概览面板
    overview = Panel(
        f"[bold]Cascade 事件数:[/bold] {len(result.events)}\n"
        f"[bold]触发节点:[/bold] {', '.join(result.trigger_nodes)}\n"
        f"[bold]总体透明度跌幅:[/bold] {result.total_drop:.4f}\n"
        f"[bold]涉及轮次:[/bold] {result.cascade_rounds}",
        title="Cascade 检测报告",
        border_style="red",
        box=box.ROUNDED
    )
    console.print(overview)

    # 详细事件表格
    table = Table(
        title="Cascade 详细事件",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold red"
    )
    table.add_column("轮次", justify="right", width=8)
    table.add_column("医院ID", width=12)
    table.add_column("透明度变化", width=20)
    table.add_column("跌幅", justify="right", width=8)
    table.add_column("类型", width=15)
    table.add_column("严重程度", width=10)

    for event in result.events:
        # 严重程度着色
        severity = event.severity
        if severity == "critical":
            severity_str = "[bold red]严重[/bold red]"
        elif severity == "severe":
            severity_str = "[red]较重[/red]"
        elif severity == "moderate":
            severity_str = "[yellow]中等[/yellow]"
        else:
            severity_str = "[green]轻微[/green]"

        table.add_row(
            str(event.round),
            event.hospital_id,
            f"{event.transparency_before:.4f} → {event.transparency_after:.4f}",
            f"{event.drop幅度:.4f}",
            event.trigger_type.value,
            severity_str
        )

    console.print(table)

    # 传导路径
    if any(e.propagation_path for e in result.events):
        console.print("\n[bold]传导路径:[/bold]")
        for event in result.events:
            if event.propagation_path:
                console.print(f"  Round {event.round} {event.hospital_id} → {', '.join(event.propagation_path)}")


def print_convergence_status(simulator: ReplicatorDynamicsSimulator) -> None:
    """打印收敛状态（使用 rich）"""
    status_text = "[bold]收敛状态:[/bold] "

    if simulator.converged:
        status_text += "[green]已收敛[/green]"
        if simulator.convergence_round:
            status_text += f" 于第 [cyan]{simulator.convergence_round}[/cyan] 轮"
    else:
        status_text += f"[yellow]未收敛[/yellow]（已达 {simulator.current_round} 轮）"

    console.print(Panel(status_text, border_style="blue", box=box.ROUNDED))


def print_simulation_progress(simulator: ReplicatorDynamicsSimulator, round_num: int = None) -> None:
    """打印仿真进度条"""
    if round_num is None:
        round_num = simulator.current_round

    progress_text = (
        f"[bold]轮次:[/bold] {round_num}/{simulator.max_rounds} | "
        f"[bold]平均透明度:[/bold] {simulator.get_average_transparency():.4f} | "
        f"[bold]医院数:[/bold] {len(simulator.hospital_states)}"
    )
    console.print(progress_text)


def create_simulate_parser(subparsers):
    """创建 simulate 子命令解析器"""
    parser = subparsers.add_parser(
        'simulate',
        help='运行博弈仿真',
        description='加载医院网络，运行博弈仿真，输出结果'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        default=None,
        help='配置文件路径（JSON 或 YAML）'
    )
    parser.add_argument(
        '--network', '-n',
        type=str,
        default=None,
        help='医院网络数据文件路径（JSON）'
    )
    parser.add_argument(
        '--max-rounds',
        type=int,
        default=100,
        help='最大仿真轮次（默认 100）'
    )
    parser.add_argument(
        '--convergence-threshold',
        type=float,
        default=0.001,
        help='收敛阈值（默认 0.001）'
    )
    parser.add_argument(
        '--learning-rate',
        type=float,
        default=0.1,
        help='学习率（默认 0.1）'
    )
    parser.add_argument(
        '--random-seed',
        type=int,
        default=None,
        help='随机种子（用于可复现性）'
    )
    parser.add_argument(
        '--json-output', '-j',
        type=str,
        default=None,
        help='JSON 输出文件路径'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出模式'
    )
    return parser


def create_cascade_parser(subparsers):
    """创建 cascade 子命令解析器"""
    parser = subparsers.add_parser(
        'cascade',
        help='检测透明度崩塌 cascade',
        description='加载仿真历史，检测 cascade 事件，输出报告'
    )
    parser.add_argument(
        '--history', '-i',
        type=str,
        required=True,
        help='仿真历史 JSON 文件路径'
    )
    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=0.15,
        help='透明度跌幅阈值（默认 0.15）'
    )
    parser.add_argument(
        '--json-output', '-j',
        type=str,
        default=None,
        help='JSON 输出文件路径'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出模式'
    )
    return parser


def create_sweep_parser(subparsers):
    """创建 sweep 子命令解析器"""
    parser = subparsers.add_parser(
        'sweep',
        help='参数扫描',
        description='批量运行仿真，收集均衡透明度分布'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        default=None,
        help='配置文件路径（JSON 或 YAML）'
    )
    parser.add_argument(
        '--network', '-n',
        type=str,
        default=None,
        help='医院网络数据文件路径（JSON）'
    )
    parser.add_argument(
        '--param', '-p',
        type=str,
        nargs=2,
        action='append',
        default=[],
        help='参数扫描配置，格式: --param <参数名> <值1,值2,...>'
    )
    parser.add_argument(
        '--json-output', '-j',
        type=str,
        default=None,
        help='JSON 输出文件路径'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出模式'
    )
    return parser


def create_sensitivity_parser(subparsers):
    """创建 sensitivity 子命令解析器"""
    parser = subparsers.add_parser(
        'sensitivity',
        help='敏感性分析',
        description='测试不同参数对均衡透明度的影响，识别关键敏感参数'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        default=None,
        help='配置文件路径（JSON 或 YAML）'
    )
    parser.add_argument(
        '--network', '-n',
        type=str,
        default=None,
        help='医院网络数据文件路径（JSON）'
    )
    parser.add_argument(
        '--param', '-p',
        type=str,
        nargs=2,
        action='append',
        default=[],
        help='敏感性分析参数配置，格式: --param <参数名> <值1,值2,...>'
    )
    parser.add_argument(
        '--json-output', '-j',
        type=str,
        default=None,
        help='JSON 输出文件路径'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出模式'
    )
    return parser


def create_cluster_parser(subparsers):
    """创建 cluster 子命令解析器"""
    parser = subparsers.add_parser(
        'cluster',
        help='多院协作簇博弈仿真',
        description='使用医院簇模型进行双层博弈仿真（簇内高协作、簇间低协作）'
    )
    parser.add_argument(
        '--config', '-c',
        type=str,
        default=None,
        help='配置文件路径（JSON 或 YAML）'
    )
    parser.add_argument(
        '--network', '-n',
        type=str,
        default=None,
        help='簇网络数据文件路径（JSON）'
    )
    parser.add_argument(
        '--max-rounds',
        type=int,
        default=100,
        help='最大仿真轮次（默认 100）'
    )
    parser.add_argument(
        '--convergence-threshold',
        type=float,
        default=0.001,
        help='收敛阈值（默认 0.001）'
    )
    parser.add_argument(
        '--learning-rate',
        type=float,
        default=0.1,
        help='学习率（默认 0.1）'
    )
    parser.add_argument(
        '--random-seed',
        type=int,
        default=None,
        help='随机种子（用于可复现性）'
    )
    parser.add_argument(
        '--json-output', '-j',
        type=str,
        default=None,
        help='JSON 输出文件路径'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='详细输出模式'
    )
    return parser


def load_network(network_path: str) -> HospitalNetwork:
    """加载医院网络"""
    if network_path is None:
        # 默认路径 - 相对于项目根目录
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        network_path = os.path.join(project_root, "data", "5_hospital_network.json")

    if not os.path.exists(network_path):
        print(f"错误: 网络文件不存在 - {network_path}", file=sys.stderr)
        sys.exit(1)

    return load_network_from_file(network_path)


def run_simulate(args):
    """执行 simulate 命令"""
    # 从配置文件加载或使用命令行参数
    if args.config:
        # 使用配置文件
        config = load_config(args.config)
        errors = validate_config(config)
        if errors:
            console.print("[bold red]配置参数错误:[/bold red]")
            for error in errors:
                console.print(f"  - {error}")
            sys.exit(1)

        # 加载网络
        network_path = config.network.network_data_path or args.network
        network = load_network(network_path)

        # 使用配置中的仿真参数
        max_rounds = config.simulation.max_rounds
        convergence_threshold = config.simulation.convergence_threshold
        learning_rate = config.simulation.learning_rate
        random_seed = config.simulation.random_seed
        verbose = config.output.verbose
    else:
        # 使用命令行参数
        network = load_network(args.network)
        max_rounds = args.max_rounds
        convergence_threshold = args.convergence_threshold
        learning_rate = args.learning_rate
        random_seed = args.random_seed
        verbose = args.verbose

    # 创建收益矩阵（使用默认参数或从配置加载）
    payoff_matrix = PayoffMatrix()

    # 创建仿真器
    simulator = ReplicatorDynamicsSimulator(
        network=network,
        payoff_matrix=payoff_matrix,
        max_rounds=max_rounds,
        convergence_threshold=convergence_threshold,
        learning_rate=learning_rate,
        random_seed=random_seed
    )

    # 运行仿真（带进度条）
    if verbose:
        console.print(f"[bold blue]开始仿真:[/bold blue] {network.get_hospital_count()} 家医院")

    # 初始化进度条
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("({task.completed}/{task.total})"),
        console=console
    ) as progress:
        task = progress.add_task(
            f"[cyan]仿真运行中",
            total=max_rounds
        )

        # 初始化仿真状态
        simulator.converged = False
        simulator.convergence_round = None
        simulator._record_snapshot("running")

        # 迭代仿真
        for _ in range(simulator.max_rounds):
            if simulator.step():
                # 已收敛
                progress.update(task, completed=simulator.current_round, description=f"[green]已收敛 @ 轮 {simulator.convergence_round}")
                break
            progress.update(task, completed=simulator.current_round)

        # 如果未收敛但达到最大轮次
        if not simulator.converged:
            progress.update(task, completed=simulator.max_rounds, description=f"[yellow]未收敛 (已达 {simulator.max_rounds} 轮)")

    # 打印彩色报告
    print_convergence_status(simulator)

    if verbose:
        print_transparency_table(simulator)
        print_strategy_bar(simulator)

    # 最终概览（始终显示）
    status = "已收敛" if simulator.converged else f"未收敛(已达{simulator.current_round}轮)"
    if simulator.convergence_round:
        status = f"已收敛于第{simulator.convergence_round}轮"

    overview = Panel(
        f"[bold]网络:[/bold] {network.network_name}\n"
        f"[bold]医院数量:[/bold] {network.get_hospital_count()}\n"
        f"[bold]仿真轮次:[/bold] {simulator.current_round}\n"
        f"[bold]收敛状态:[/bold] {status}\n"
        f"[bold]最终平均透明度:[/bold] {simulator.get_average_transparency():.4f}",
        title="仿真结果",
        border_style="green",
        box=box.ROUNDED
    )
    console.print(overview)

    # 详细透明度表格
    if verbose:
        print_transparency_table(simulator)

    # JSON 输出
    if args.json_output:
        result = {
            "network_name": network.network_name,
            "hospital_count": network.get_hospital_count(),
            "simulation": {
                "rounds": simulator.current_round,
                "converged": simulator.converged,
                "convergence_round": simulator.convergence_round,
                "average_transparency": simulator.get_average_transparency(),
                "final_transparency_distribution": simulator.get_final_transparency_distribution(),
                "transparency_history": simulator.get_transparency_history()
            }
        }
        with open(args.json_output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        console.print(f"\n[green]结果已保存到:[/green] {args.json_output}")


def run_cascade(args):
    """执行 cascade 命令"""
    # 加载仿真历史
    if not os.path.exists(args.history):
        console.print(f"[bold red]错误:[/bold red] 历史文件不存在 - {args.history}", stderr=True)
        sys.exit(1)

    with open(args.history, 'r', encoding='utf-8') as f:
        history_data = json.load(f)

    # 转换为 SimulationSnapshot 列表（简化处理）
    from .simulator import SimulationSnapshot, HospitalState

    snapshots = []
    for round_data in history_data.get("transparency_history", []):
        states = []
        for key, value in round_data.items():
            if key.startswith("hospital_"):
                hospital_id = key.replace("hospital_", "")
                states.append(HospitalState(
                    hospital_id=hospital_id,
                    transparency=value,
                    strategy_prob=value,
                    cumulative_payoff=0.0,
                    payoff_history=[]
                ))

        snapshots.append(SimulationSnapshot(
            round_number=round_data.get("round", 0),
            hospital_states=states,
            average_transparency=round_data.get("average_transparency", 0.0),
            convergence_status=round_data.get("convergence_status", "unknown")
        ))

    # 检测 cascade
    detector = CascadeDetector(threshold=args.threshold)
    result = detector.detect(snapshots)

    # 使用 rich 打印彩色报告
    print_cascade_report(result)

    # JSON 输出
    if args.json_output:
        output = result.to_dict()
        with open(args.json_output, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        console.print(f"\n[green]结果已保存到:[/green] {args.json_output}")


def run_sweep(args):
    """执行 sweep 命令"""
    # 加载网络
    network = load_network(args.network) if args.network else None

    # 创建扫描器
    sweep = ParameterSweep(
        network_template=network,
        random_seed=args.random_seed if hasattr(args, 'random_seed') else None
    )

    # 解析参数网格
    param_grid = {}
    for param_name, param_values in args.param:
        # 解析逗号分隔的值
        values = [float(v) if '.' in v else int(v) for v in param_values.split(',')]
        param_grid[param_name] = values

    if not param_grid:
        console.print("[bold red]错误:[/bold red] 必须指定至少一个参数进行扫描", stderr=True)
        sys.exit(1)

    if args.verbose:
        console.print(f"[bold blue]参数网格:[/bold blue] {param_grid}")

    # 运行扫描
    results = sweep.run_sweep(param_grid)

    # 生成汇总
    summary = sweep.generate_report()

    # 使用 rich 打印彩色报告
    console.print(Panel(
        f"[bold]总参数组合数:[/bold] {summary.total_combinations}\n"
        f"[bold]成功运行:[/bold] {summary.successful_runs}\n"
        f"[bold]失败运行:[/bold] {summary.failed_runs}",
        title="参数扫描汇总",
        border_style="cyan",
        box=box.ROUNDED
    ))

    console.print("\n[bold]均衡透明度统计:[/bold]")
    console.print(f"  平均值: [yellow]{summary.avg_equilibrium_transparency:.4f}[/yellow]")
    console.print(f"  最小值: [red]{summary.min_equilibrium_transparency:.4f}[/red]")
    console.print(f"  最大值: [green]{summary.max_equilibrium_transparency:.4f}[/green]")

    if summary.param_importance:
        table = Table(
            title="参数重要性排序",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan"
        )
        table.add_column("参数", width=20)
        table.add_column("重要性", justify="right", width=12)

        for param, importance in summary.param_importance[:5]:
            table.add_row(param, f"{importance:.4f}")

        console.print(table)

    # JSON 输出
    if args.json_output:
        output = {
            "summary": summary.to_dict(),
            "results": sweep.get_results_dataframe()
        }
        with open(args.json_output, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        console.print(f"\n[green]结果已保存到:[/green] {args.json_output}")


def run_sensitivity(args):
    """执行 sensitivity 命令"""
    # 加载网络
    network = load_network(args.network) if args.network else None

    # 创建分析器
    analyzer = SensitivityAnalyzer(
        network_path=args.network,
        random_seed=args.random_seed if hasattr(args, 'random_seed') else None
    )

    # 解析参数网格
    param_grid = {}
    for param_name, param_values in args.param:
        # 解析逗号分隔的值
        # 初始透明度范围是元组格式，如 "(0.3,0.5)"
        if param_name == "initial_transparency_range":
            values = []
            for v in param_values.split(','):
                v = v.strip()
                if v.startswith('(') and v.endswith(')'):
                    # 解析元组格式
                    inner = v[1:-1]
                    parts = inner.split(',')
                    values.append((float(parts[0].strip()), float(parts[1].strip())))
                else:
                    # 普通数值
                    values.append(float(v) if '.' in v else int(v))
            param_grid[param_name] = values
        else:
            values = [float(v) if '.' in v else int(v) for v in param_values.split(',')]
            param_grid[param_name] = values

    if not param_grid:
        console.print("[bold red]错误:[/bold red] 必须指定至少一个参数进行分析", stderr=True)
        sys.exit(1)

    if args.verbose:
        console.print(f"[bold blue]参数网格:[/bold blue] {param_grid}")

    # 运行敏感性分析
    report = analyzer.run_full_analysis(param_grid)

    # 使用 rich 打印报告
    console.print(Panel(
        f"[bold]分析参数数:[/bold] {len(report.results)}\n"
        f"[bold]整体敏感性:[/bold] {report.overall_sensitivity:.4f}\n"
        f"[bold]最敏感参数:[/bold] {report.most_sensitive_param or 'N/A'}\n"
        f"[bold]最不敏感参数:[/bold] {report.least_sensitive_param or 'N/A'}",
        title="敏感性分析报告",
        border_style="cyan",
        box=box.ROUNDED
    ))

    # 详细结果表格
    if report.results:
        table = Table(
            title="参数敏感性详情",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan"
        )
        table.add_column("参数", width=25)
        table.add_column("敏感性分数", justify="right", width=12)
        table.add_column("趋势", width=15)
        table.add_column("基线均衡", justify="right", width=12)

        for result in report.results:
            # 趋势着色
            trend_color = {
                "increasing": "[green]上升[/green]",
                "decreasing": "[red]下降[/red]",
                "non-monotonic": "[yellow]非单调[/yellow]",
                "unknown": "[gray]未知[/gray]"
            }.get(result.monotonicity, result.monotonicity)

            table.add_row(
                result.param_name,
                f"{result.sensitivity_score:.4f}",
                trend_color,
                f"{result.baseline_equilibrium:.4f}"
            )

        console.print(table)

    # 建议
    if report.recommendations:
        console.print("\n[bold]建议:[/bold]")
        for rec in report.recommendations:
            console.print(f"  - {rec}")

    # JSON 输出
    if args.json_output:
        output = report.to_dict()
        with open(args.json_output, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        console.print(f"\n[green]结果已保存到:[/green] {args.json_output}")


def load_cluster_network(network_path: str) -> ClusterNetwork:
    """加载簇网络"""
    if network_path is None:
        # 默认路径
        project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        network_path = os.path.join(project_root, "data", "cluster_network.json")

    if not os.path.exists(network_path):
        print(f"[bold red]错误:[/bold red] 簇网络文件不存在 - {network_path}", file=sys.stderr)
        sys.exit(1)

    cluster_network = ClusterNetwork()
    cluster_network.load_from_json(network_path)
    return cluster_network


def print_cluster_transparency_table(simulator: ClusterSimulator) -> None:
    """打印簇透明度表格（使用 rich）"""
    table = Table(
        title="医院簇透明度状态",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan"
    )
    table.add_column("簇ID", style="green", width=12)
    table.add_column("簇名称", width=15)
    table.add_column("当前透明度", justify="right", width=12)
    table.add_column("策略概率", justify="right", width=12)
    table.add_column("累计收益", justify="right", width=12)
    table.add_column("状态", width=10)

    for state in simulator.cluster_states:
        cluster = simulator.cluster_network.get_cluster(state.cluster_id)
        cluster_name = cluster.cluster_name if cluster else state.cluster_id

        # 透明度状态着色
        transparency = state.transparency
        if transparency >= 0.7:
            status = "[green]高透明[/green]"
        elif transparency >= 0.4:
            status = "[yellow]中透明[/yellow]"
        else:
            status = "[red]低透明[/red]"

        table.add_row(
            state.cluster_id,
            cluster_name,
            f"{transparency:.4f}",
            f"{state.strategy_prob:.4f}",
            f"{state.cumulative_payoff:.2f}",
            status
        )

    # 添加平均行
    table.add_row(
        "[bold]平均[/bold]",
        "-",
        f"[bold]{simulator.get_average_transparency():.4f}[/bold]",
        "-",
        "-",
        "-"
    )

    console.print(table)


def run_cluster(args):
    """执行 cluster 命令"""
    # 加载簇网络
    cluster_network = load_cluster_network(args.network)

    if args.verbose:
        console.print(f"[bold blue]加载簇网络:[/bold blue] {cluster_network.network_name}")
        console.print(f"[bold]簇数量:[/bold] {cluster_network.get_cluster_count()}")

    # 创建簇仿真器
    simulator = ClusterSimulator(
        cluster_network=cluster_network,
        max_rounds=args.max_rounds,
        convergence_threshold=args.convergence_threshold,
        learning_rate=args.learning_rate,
        random_seed=args.random_seed
    )

    # 运行仿真（带进度条）
    if args.verbose:
        console.print(f"[bold blue]开始簇博弈仿真:[/bold blue] {cluster_network.get_cluster_count()} 个簇")

    # 初始化进度条
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TextColumn("({task.completed}/{task.total})"),
        console=console
    ) as progress:
        task = progress.add_task(
            f"[cyan]簇博弈仿真运行中",
            total=args.max_rounds
        )

        # 初始化仿真状态
        simulator.converged = False
        simulator.convergence_round = None
        simulator._record_snapshot("running")

        # 迭代仿真
        for _ in range(simulator.max_rounds):
            if simulator.step():
                # 已收敛
                progress.update(task, completed=simulator.current_round, description=f"[green]已收敛 @ 轮 {simulator.convergence_round}")
                break
            progress.update(task, completed=simulator.current_round)

        # 如果未收敛但达到最大轮次
        if not simulator.converged:
            progress.update(task, completed=simulator.max_rounds, description=f"[yellow]未收敛 (已达 {simulator.max_rounds} 轮)")

    # 打印彩色报告
    print_convergence_status(simulator)

    if args.verbose:
        print_cluster_transparency_table(simulator)

    # 最终概览（始终显示）
    status = "已收敛" if simulator.converged else f"未收敛(已达{simulator.current_round}轮)"
    if simulator.convergence_round:
        status = f"已收敛于第{simulator.convergence_round}轮"

    overview = Panel(
        f"[bold]网络:[/bold] {cluster_network.network_name}\n"
        f"[bold]簇数量:[/bold] {cluster_network.get_cluster_count()}\n"
        f"[bold]仿真轮次:[/bold] {simulator.current_round}\n"
        f"[bold]收敛状态:[/bold] {status}\n"
        f"[bold]最终平均透明度:[/bold] {simulator.get_average_transparency():.4f}",
        title="簇博弈仿真结果",
        border_style="green",
        box=box.ROUNDED
    )
    console.print(overview)

    # 详细透明度表格
    if args.verbose:
        print_cluster_transparency_table(simulator)

    # JSON 输出
    if args.json_output:
        result = {
            "network_name": cluster_network.network_name,
            "cluster_count": cluster_network.get_cluster_count(),
            "simulation": {
                "rounds": simulator.current_round,
                "converged": simulator.converged,
                "convergence_round": simulator.convergence_round,
                "average_transparency": simulator.get_average_transparency(),
                "cluster_transparency_distribution": simulator.get_cluster_transparency_distribution(),
                "history": [s.to_dict() for s in simulator.history]
            }
        }
        with open(args.json_output, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        console.print(f"\n[green]结果已保存到:[/green] {args.json_output}")


def main():
    """CLI 主入口"""
    parser = argparse.ArgumentParser(
        prog='regional-platform-game-simulator',
        description='区域平台数据博弈透明度预测器 - 仿真区域平台从「高透明」到「低透明」的动态演化过程'
    )
    parser.add_argument(
        '--version', '-V',
        action='version',
        version='%(prog)s 0.1.0'
    )

    # 创建子命令解析器
    subparsers = parser.add_subparsers(
        title='子命令',
        dest='command',
        help='可用子命令'
    )

    # 添加子命令
    create_simulate_parser(subparsers)
    create_cascade_parser(subparsers)
    create_sweep_parser(subparsers)
    create_sensitivity_parser(subparsers)
    create_cluster_parser(subparsers)

    # 解析参数
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    # 执行对应子命令
    if args.command == 'simulate':
        run_simulate(args)
    elif args.command == 'cascade':
        run_cascade(args)
    elif args.command == 'sweep':
        run_sweep(args)
    elif args.command == 'sensitivity':
        run_sensitivity(args)
    elif args.command == 'cluster':
        run_cluster(args)


if __name__ == "__main__":
    main()