# Regional Platform Data Game Transparency Predictor

## Project Overview

Model hospitals as game-theoretic players, simulate the regional platform's dynamic evolution from "high transparency" to "low transparency", detect cascade triggers (one hides → many hide → platform failure), and output a transparency evolution report with key node annotations.

## Core Features

- **Game Theory Simulation Engine**: Simulates multi-hospital strategy evolution based on Replicator Dynamics
- **Cascade Detection**: Detects transparency collapse paths, annotates trigger nodes and transmission relationships
- **Parameter Sweeping**: Batch runs simulations, collects equilibrium transparency distribution under different parameters
- **Sensitivity Analysis**: Tests the impact of initial transparency distribution on final equilibrium
- **Policy Intervention Simulation**: Tests intervention effects such as mandatory transparency thresholds, subsidy/reward mechanisms
- **CLI Tools**: Rich command-line interface with subcommands for simulation, detection, sweeping, etc.
- **Web Visualization**: D3.js interactive visualization dashboard

## Tech Stack

- **Python**: Core engine (game theory + simulation)
- **TypeScript/Node.js**: CLI + D3.js Web visualization
- **No external API dependencies**: Pure simulation runs offline

## Directory Structure

```
regional-platform-game-simulator/
├── data/               # Sample hospital network data
├── templates/          # HTML report templates
├── src/
│   ├── regional_platform_game_simulator/  # Python source code
│   │   ├── models.py       # Hospital network data model
│   │   ├── payoff.py       # Game-theoretic payoff matrix
│   │   ├── simulator.py    # Replicator dynamics simulator
│   │   ├── cascade.py      # Cascade detection engine
│   │   ├── sweep.py        # Parameter sweeper
│   │   ├── sensitivity.py  # Sensitivity analysis
│   │   ├── intervention.py  # Policy intervention simulation
│   │   ├── config_loader.py # Config loader
│   │   ├── export.py       # JSON/HTML export
│   │   └── cli.py          # CLI main entry
│   └── visualizations/     # D3.js visualizations
├── public/              # Web frontend static files
├── dist/                # TypeScript compilation output
├── tests/               # Python unit tests
└── package.json
```

## Installation & Usage

### Python Environment

```bash
pip install -r requirements.txt
python -m regional_platform_game_simulator.cli --help
```

### Node.js Environment

```bash
npm install
npm run build
npm start
```

### Quick Start

```bash
# Run simulation
python -m regional_platform_game_simulator.cli simulate --config data/config_example.yaml

# Run Cascade detection
python -m regional_platform_game_simulator.cli cascade --input result.json

# Run parameter sweep
python -m regional_platform_game_simulator.cli sweep --params subsidy_factor,competition_coefficient

# Start web service
npm start
# Visit http://localhost:3000
```

## Core Module Descriptions

### models.py - Hospital Network Data Model

- `HospitalNode`: Hospital node (id, name, bed_count, specialties, initial_transparency, hidden_cost_factor)
- `HospitalNetwork`: Hospital network (node list, edge weight matrix)

### payoff.py - Game-Theoretic Payoff Matrix

- Defines shared benefits (platform dividend × collaboration coefficient)
- Defines hidden benefits (competition dividend - discovery penalty)
- Sigmoid function maps strategy selection probability

### simulator.py - Discrete Event Simulator

- Simulates strategy evolution based on Replicator Dynamics
- Each hospital updates strategy based on historical payoffs
- Iterates until Nash equilibrium or maximum rounds

### cascade.py - Cascade Detection Engine

- Records events where transparency drop > threshold
- Annotates trigger nodes and transmission paths
- Outputs cascade event list

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
