# 区域平台数据博弈透明度预测器

## 项目简介

将医院建模为博弈参与者，仿真区域平台从「高透明」到「低透明」的动态演化过程，检测 cascade（一家藏→多家藏→平台失效）触发条件，输出透明度演化报告和关键节点标注。

## 核心功能

- **博弈论仿真引擎**：基于复制者动态（Replicator Dynamics）模拟多医院策略演化
- **Cascade 检测**：检测透明度崩塌路径，标注触发节点和传导关系
- **参数扫描**：批量运行仿真，收集不同参数下的均衡透明度分布
- **敏感性分析**：测试初始透明度分布对最终均衡的影响
- **政策干预模拟**：测试强制透明度阈值、补贴奖惩机制等干预效果
- **CLI 工具**：丰富的命令行界面，支持仿真、检测、扫描等子命令
- **Web 可视化**：D3.js 交互式可视化看板

## 技术栈

- **Python**：核心引擎（博弈论 + 仿真）
- **TypeScript/Node.js**：CLI + D3.js Web 可视化
- **无外部 API 依赖**：纯仿真可离线运行

## 目录结构

```
regional-platform-game-simulator/
├── data/               # 示例医院网络数据
├── templates/          # HTML 报告模板
├── src/
│   ├── regional_platform_game_simulator/  # Python 源码
│   │   ├── models.py       # 医院网络数据模型
│   │   ├── payoff.py       # 博弈论收益矩阵
│   │   ├── simulator.py    # 复制者动态仿真器
│   │   ├── cascade.py      # Cascade 检测引擎
│   │   ├── sweep.py        # 参数扫描器
│   │   ├── sensitivity.py  # 敏感性分析
│   │   ├── intervention.py  # 政策干预模拟
│   │   ├── config_loader.py # 配置加载器
│   │   ├── export.py       # JSON/HTML 导出
│   │   └── cli.py          # CLI 主入口
│   └── visualizations/     # D3.js 可视化
├── public/              # Web 前端静态文件
├── dist/                # TypeScript 编译输出
├── tests/               # Python 单元测试
└── package.json
```

## 安装与使用

### Python 环境

```bash
pip install -r requirements.txt
python -m regional_platform_game_simulator.cli --help
```

### Node.js 环境

```bash
npm install
npm run build
npm start
```

### 快速开始

```bash
# 运行仿真
python -m regional_platform_game_simulator.cli simulate --config data/config_example.yaml

# 运行 Cascade 检测
python -m regional_platform_game_simulator.cli cascade --input result.json

# 运行参数扫描
python -m regional_platform_game_simulator.cli sweep --params subsidy_factor,competition_coefficient

# 启动 Web 服务
npm start
# 访问 http://localhost:3000
```

## 核心模块说明

### models.py - 医院网络数据模型

- `HospitalNode`：医院节点（id、name、bed_count、specialties、initial_transparency、hidden_cost_factor）
- `HospitalNetwork`：医院网络（节点列表、边权重矩阵）

### payoff.py - 博弈论收益矩阵

- 定义共享收益（平台红利 × 协作系数）
- 定义隐藏收益（竞争红利 - 被发现惩罚）
- sigmoid 函数映射策略选择概率

### simulator.py - 离散事件仿真器

- 基于复制者动态模拟策略演化
- 每个医院基于历史收益更新策略
- 迭代至 Nash 均衡或最大轮次

### cascade.py - Cascade 检测引擎

- 记录透明度跌幅 > threshold 的事件
- 标注触发节点和传导路径
- 输出 cascade 事件列表

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8qaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |