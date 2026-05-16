/**
 * TypeScript CLI Main Entry Point
 * 区域平台数据博弈透明度预测器 - TypeScript CLI 主入口
 *
 * 使用 commander.js 解析命令，调用 Python 子进程执行核心引擎
 */

import { Command } from 'commander';
import { spawn } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';

// Package info
const packageInfo = {
  name: 'regional-platform-game-simulator',
  version: '1.0.0'
};

/**
 * 调用 Python 引擎子进程
 */
function runPythonCommand(
  pythonArgs: string[],
  options: {
    verbose?: boolean;
    jsonOutput?: boolean;
    stdin?: string;
  }
): Promise<{ stdout: string; stderr: string; exitCode: number }> {
  return new Promise((resolve, reject) => {
    const pythonExe = process.platform === 'win32' ? 'python' : 'python3';
    const child = spawn(pythonExe, pythonArgs, {
      cwd: path.resolve(__dirname, '../..'),
      shell: true,
      stdio: options.stdin ? ['pipe', 'pipe', 'pipe'] : ['inherit', 'pipe', 'pipe']
    });

    let stdout = '';
    let stderr = '';

    child.stdout?.on('data', (data) => {
      const text = data.toString();
      stdout += text;
      if (options.jsonOutput && options.verbose) {
        process.stdout.write(text);
      }
    });

    child.stderr?.on('data', (data) => {
      stderr += data.toString();
      process.stderr.write(data);
    });

    child.on('close', (code) => {
      resolve({ stdout, stderr, exitCode: code ?? 0 });
    });

    child.on('error', (err) => {
      reject(err);
    });

    if (options.stdin) {
      child.stdin?.write(options.stdin);
      child.stdin?.end();
    }
  });
}

/**
 * 确保 Python 环境可用
 */
async function checkPythonEnvironment(): Promise<boolean> {
  try {
    const result = await runPythonCommand(
      ['-c', 'import sys; print(sys.version)'],
      {}
    );
    return result.exitCode === 0;
  } catch {
    return false;
  }
}

/**
 * 构建 simulate 命令参数
 */
function buildSimulateArgs(options: {
  config?: string;
  network?: string;
  maxRounds?: number;
  convergenceThreshold?: number;
  learningRate?: number;
  randomSeed?: number;
  jsonOutput?: string;
  verbose?: boolean;
}): string[] {
  const args = ['-m', 'regional_platform_game_simulator.cli', 'simulate'];

  if (options.network) {
    args.push('--network', options.network);
  }
  if (options.maxRounds !== undefined) {
    args.push('--max-rounds', options.maxRounds.toString());
  }
  if (options.convergenceThreshold !== undefined) {
    args.push('--convergence-threshold', options.convergenceThreshold.toString());
  }
  if (options.learningRate !== undefined) {
    args.push('--learning-rate', options.learningRate.toString());
  }
  if (options.randomSeed !== undefined) {
    args.push('--random-seed', options.randomSeed.toString());
  }
  if (options.jsonOutput) {
    args.push('--json-output', options.jsonOutput);
  }
  if (options.verbose) {
    args.push('--verbose');
  }

  return args;
}

/**
 * 构建 cascade 命令参数
 */
function buildCascadeArgs(options: {
  history: string;
  threshold?: number;
  jsonOutput?: string;
  verbose?: boolean;
}): string[] {
  const args = ['-m', 'regional_platform_game_simulator.cli', 'cascade', '--history', options.history];

  if (options.threshold !== undefined) {
    args.push('--threshold', options.threshold.toString());
  }
  if (options.jsonOutput) {
    args.push('--json-output', options.jsonOutput);
  }
  if (options.verbose) {
    args.push('--verbose');
  }

  return args;
}

/**
 * 构建 sweep 命令参数
 */
function buildSweepArgs(options: {
  config?: string;
  network?: string;
  params?: { name: string; values: string }[];
  jsonOutput?: string;
  verbose?: boolean;
}): string[] {
  const args = ['-m', 'regional_platform_game_simulator.cli', 'sweep'];

  if (options.network) {
    args.push('--network', options.network);
  }
  if (options.params) {
    for (const p of options.params) {
      args.push('--param', p.name, p.values);
    }
  }
  if (options.jsonOutput) {
    args.push('--json-output', options.jsonOutput);
  }
  if (options.verbose) {
    args.push('--verbose');
  }

  return args;
}

/**
 * 创建 CLI 程序
 */
function createCLI(): Command {
  const program = new Command();

  program
    .name(packageInfo.name)
    .description('区域平台数据博弈透明度预测器 - 仿真区域平台从「高透明」到「低透明」的动态演化过程')
    .version(packageInfo.version);

  // simulate 子命令
  program
    .command('simulate')
    .description('运行博弈仿真')
    .option('-n, --network <path>', '医院网络数据文件路径（JSON）')
    .option('-c, --config <path>', '配置文件路径（JSON 或 YAML）')
    .option('--max-rounds <number>', '最大仿真轮次（默认 100）', '100')
    .option('--convergence-threshold <number>', '收敛阈值（默认 0.001）', '0.001')
    .option('--learning-rate <number>', '学习率（默认 0.1）', '0.1')
    .option('--random-seed <number>', '随机种子（用于可复现性）')
    .option('-j, --json-output <path>', 'JSON 输出文件路径')
    .option('-v, --verbose', '详细输出模式')
    .action(async (options) => {
      try {
        const pythonOk = await checkPythonEnvironment();
        if (!pythonOk) {
          console.error('错误: 无法找到 Python 环境');
          console.error('请确保 Python 已安装并可在 PATH 中访问');
          process.exit(1);
        }

        const args = buildSimulateArgs({
          network: options.network,
          maxRounds: options.maxRounds ? parseInt(options.maxRounds) : undefined,
          convergenceThreshold: options.convergenceThreshold ? parseFloat(options.convergenceThreshold) : undefined,
          learningRate: options.learningRate ? parseFloat(options.learningRate) : undefined,
          randomSeed: options.randomSeed ? parseInt(options.randomSeed) : undefined,
          jsonOutput: options.jsonOutput,
          verbose: options.verbose
        });

        if (options.verbose) {
          console.log('调用 Python 引擎:', args.join(' '));
        }

        const result = await runPythonCommand(args, {
          verbose: options.verbose,
          jsonOutput: !!options.jsonOutput
        });

        if (result.exitCode !== 0) {
          process.exit(result.exitCode);
        }

        if (options.jsonOutput && fs.existsSync(options.jsonOutput)) {
          const jsonContent = fs.readFileSync(options.jsonOutput, 'utf-8');
          console.log('\n--- JSON 输出 ---\n');
          console.log(jsonContent);
        }
      } catch (error) {
        console.error('执行错误:', error);
        process.exit(1);
      }
    });

  // cascade 子命令
  program
    .command('cascade')
    .description('检测透明度崩塌 cascade')
    .requiredOption('-i, --history <path>', '仿真历史 JSON 文件路径')
    .option('-t, --threshold <number>', '透明度跌幅阈值（默认 0.15）', '0.15')
    .option('-j, --json-output <path>', 'JSON 输出文件路径')
    .option('-v, --verbose', '详细输出模式')
    .action(async (options) => {
      try {
        const pythonOk = await checkPythonEnvironment();
        if (!pythonOk) {
          console.error('错误: 无法找到 Python 环境');
          process.exit(1);
        }

        const args = buildCascadeArgs({
          history: options.history,
          threshold: options.threshold ? parseFloat(options.threshold) : undefined,
          jsonOutput: options.jsonOutput,
          verbose: options.verbose
        });

        if (options.verbose) {
          console.log('调用 Python 引擎:', args.join(' '));
        }

        const result = await runPythonCommand(args, {
          verbose: options.verbose,
          jsonOutput: !!options.jsonOutput
        });

        if (result.exitCode !== 0) {
          process.exit(result.exitCode);
        }
      } catch (error) {
        console.error('执行错误:', error);
        process.exit(1);
      }
    });

  // sweep 子命令
  program
    .command('sweep')
    .description('参数扫描 - 批量运行仿真，收集均衡透明度分布')
    .option('-n, --network <path>', '医院网络数据文件路径（JSON）')
    .option('-c, --config <path>', '配置文件路径（JSON 或 YAML）')
    .option('-p, --param <name> <values>', '参数扫描配置，格式: -p subsidyFactor 0.1,0.2,0.3')
    .option('-j, --json-output <path>', 'JSON 输出文件路径')
    .option('-v, --verbose', '详细输出模式')
    .action(async (options) => {
      try {
        const pythonOk = await checkPythonEnvironment();
        if (!pythonOk) {
          console.error('错误: 无法找到 Python 环境');
          process.exit(1);
        }

        // 解析 params
        const params: { name: string; values: string }[] = [];
        if (options.param) {
          // params 是数组，每两个元素为一组 [name, values]
          for (let i = 0; i < options.param.length; i += 2) {
            params.push({ name: options.param[i], values: options.param[i + 1] });
          }
        }

        const args = buildSweepArgs({
          network: options.network,
          params,
          jsonOutput: options.jsonOutput,
          verbose: options.verbose
        });

        if (options.verbose) {
          console.log('调用 Python 引擎:', args.join(' '));
        }

        const result = await runPythonCommand(args, {
          verbose: options.verbose,
          jsonOutput: !!options.jsonOutput
        });

        if (result.exitCode !== 0) {
          process.exit(result.exitCode);
        }
      } catch (error) {
        console.error('执行错误:', error);
        process.exit(1);
      }
    });

  return program;
}

// 主入口
const cli = createCLI();
cli.parse(process.argv);