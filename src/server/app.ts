/**
 * Express Web Server for Regional Platform Game Simulator
 * 区域平台数据博弈透明度预测器 - Web 可视化 API 服务
 */

import express, { Express, Request, Response } from 'express';
import path from 'path';
import { spawn } from 'child_process';
import {
  TransparencyTimelineResponse,
  CascadeGraphResponse,
  SweepHeatmapResponse,
  HospitalNode
} from '../types';

// Port configuration
const PORT = process.env.PORT || 3000;
const HOST = process.env.HOST || 'localhost';

// Path configurations
const PYTHON_PKG_PATH = path.join(__dirname, '..', '..', 'src', 'regional_platform_game_simulator');
const DATA_DIR = path.join(__dirname, '..', '..', 'data');
const PUBLIC_DIR = path.join(__dirname, '..', '..', 'public');

// Helper function to run Python commands
// Note: Python CWD is src/regional_platform_game_simulator, so data is at ../../data/
function runPythonCommand(args: string[]): Promise<string> {
  return new Promise((resolve, reject) => {
    // Convert paths: absolute Windows paths to relative paths from Python CWD
    const processedArgs = args.map(arg => {
      // If absolute Windows path (C:\...), extract filename and convert to ../../data/filename
      if (arg && /^([A-Za-z]:[\\\/])/.test(arg)) {
        const filename = arg.replace(/^.*[\\\/]/, '');
        return `../../data/${filename}`;
      }
      // If just a filename containing hospital_network.json, convert to ../../data/filename
      if (arg && arg.includes('hospital_network.json')) {
        return `../../data/${arg}`;
      }
      return arg;
    });
    const pythonProcess = spawn('python', ['-m', 'regional_platform_game_simulator.cli', ...processedArgs], {
      cwd: PYTHON_PKG_PATH,
      shell: true
    });

    let stdout = '';
    let stderr = '';

    pythonProcess.stdout.on('data', (data) => {
      stdout += data.toString();
    });

    pythonProcess.stderr.on('data', (data) => {
      stderr += data.toString();
    });

    pythonProcess.on('close', (code) => {
      if (code === 0) {
        resolve(stdout);
      } else {
        reject(new Error(`Python process exited with code ${code}: ${stderr}`));
      }
    });

    pythonProcess.on('error', (err) => {
      reject(err);
    });
  });
}

// Helper to convert Python simulation result to API response format
function parseSimulationResult(output: string): TransparencyTimelineResponse {
  // Parse the JSON output from Python CLI
  try {
    const lines = output.split('\n');
    const jsonLine = lines.find(line => line.trim().startsWith('{') || line.trim().startsWith('['));
    if (jsonLine) {
      const data = JSON.parse(jsonLine);
      return {
        rounds: data.rounds || [],
        hospitalTransparencies: data.hospitalTransparencies || [],
        convergenceRound: data.convergenceRound
      };
    }
  } catch (e) {
    // Fallback: construct from plain text output
  }

  // Fallback: return empty result
  return {
    rounds: [],
    hospitalTransparencies: [],
    convergenceRound: undefined
  };
}

// Helper to run simulation and get result
async function runSimulation(networkFile: string, maxRounds: number = 50): Promise<TransparencyTimelineResponse> {
  const tmpFile = `/tmp/sim_result_${Date.now()}.json`;
  try {
    const output = await runPythonCommand([
      'simulate',
      '--network', networkFile,
      '--max-rounds', maxRounds.toString(),
      '--json-output', tmpFile
    ]);
    // Read the JSON file written by Python
    const fs = await import('fs');
    if (fs.existsSync(tmpFile)) {
      const data = JSON.parse(fs.readFileSync(tmpFile, 'utf-8'));
      fs.unlinkSync(tmpFile);
      return {
        rounds: data.simulation?.transparency_history?.map((h: any) => h.round) || [],
        hospitalTransparencies: buildHospitalTransparencies(data),
        convergenceRound: data.simulation?.converged ? data.simulation?.rounds : undefined
      };
    }
    return { rounds: [], hospitalTransparencies: [], convergenceRound: undefined };
  } catch (error) {
    console.error('Simulation error:', error);
    return { rounds: [], hospitalTransparencies: [], convergenceRound: undefined };
  }
}

function buildHospitalTransparencies(data: any): TransparencyTimelineResponse['hospitalTransparencies'] {
  if (!data.simulation?.transparency_history?.length) return [];
  const history = data.simulation.transparency_history;
  const hospitalIds = Object.keys(history[0]).filter(k => k.startsWith('hospital_'));
  return hospitalIds.map(hid => {
    const hospId = hid.replace('hospital_', '');
    return {
      hospitalId: hospId,
      hospitalName: hospId,
      transparencies: history.map((h: any) => h[hid])
    };
  });
}

// Helper to run cascade detection
async function runCascadeDetection(networkFile: string): Promise<CascadeGraphResponse> {
  try {
    const output = await runPythonCommand([
      'cascade',
      '--network', networkFile,
      '--json-output'
    ]);
    // Parse cascade output
    const lines = output.split('\n');
    const jsonLine = lines.find(line => line.trim().startsWith('{') || line.trim().startsWith('['));
    if (jsonLine) {
      const data = JSON.parse(jsonLine);
      return {
        nodes: data.nodes || [],
        edges: data.edges || []
      };
    }
  } catch (error) {
    console.error('Cascade detection error:', error);
  }
  return { nodes: [], edges: [] };
}

// Helper to run parameter sweep
async function runParameterSweep(
  paramX: string,
  valuesX: number[],
  paramY: string,
  valuesY: number[]
): Promise<SweepHeatmapResponse> {
  try {
    const output = await runPythonCommand([
      'sweep',
      '--param-x', paramX,
      '--values-x', valuesX.join(','),
      '--param-y', paramY,
      '--values-y', valuesY.join(','),
      '--json-output'
    ]);
    const lines = output.split('\n');
    const jsonLine = lines.find(line => line.trim().startsWith('{') || line.trim().startsWith('['));
    if (jsonLine) {
      const data = JSON.parse(jsonLine);
      return {
        paramX: paramX,
        paramY: paramY,
        valuesX: valuesX,
        valuesY: valuesY,
        matrix: data.matrix || []
      };
    }
  } catch (error) {
    console.error('Parameter sweep error:', error);
  }
  return {
    paramX,
    paramY,
    valuesX,
    valuesY,
    matrix: []
  };
}

// Create Express app
const app: Express = express();

// Middleware
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// CORS headers (for development)
app.use((req: Request, res: Response, next) => {
  res.header('Access-Control-Allow-Origin', '*');
  res.header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.header('Access-Control-Allow-Headers', 'Content-Type, Authorization');
  next();
});

// Static files
app.use(express.static(PUBLIC_DIR));

// API Routes

/**
 * GET /api/transparency-timeline
 * 获取透明度演化时间线数据
 * Query params:
 *   - network: network file name (default: 5_hospital_network.json)
 *   - maxRounds: max simulation rounds (default: 50)
 */
app.get('/api/transparency-timeline', async (req: Request, res: Response) => {
  try {
    const networkFile = (req.query.network as string) || '5_hospital_network.json';
    const maxRounds = parseInt(req.query.maxRounds as string) || 50;
    const networkPath = path.join(DATA_DIR, networkFile);

    const result = await runSimulation(networkPath, maxRounds);
    res.json(result);
  } catch (error) {
    console.error('Error in /api/transparency-timeline:', error);
    res.status(500).json({ error: 'Simulation failed', message: String(error) });
  }
});

/**
 * GET /api/cascade-graph
 * 获取 Cascade 图数据
 * Query params:
 *   - network: network file name (default: 5_hospital_network.json)
 */
app.get('/api/cascade-graph', async (req: Request, res: Response) => {
  try {
    const networkFile = (req.query.network as string) || '5_hospital_network.json';
    const networkPath = path.join(DATA_DIR, networkFile);

    const result = await runCascadeDetection(networkPath);
    res.json(result);
  } catch (error) {
    console.error('Error in /api/cascade-graph:', error);
    res.status(500).json({ error: 'Cascade detection failed', message: String(error) });
  }
});

/**
 * GET /api/sweep-heatmap
 * 获取参数扫描热力图数据
 * Query params:
 *   - paramX: X-axis parameter name
 *   - valuesX: X-axis values (comma-separated)
 *   - paramY: Y-axis parameter name
 *   - valuesY: Y-axis values (comma-separated)
 */
app.get('/api/sweep-heatmap', async (req: Request, res: Response) => {
  try {
    const paramX = (req.query.paramX as string) || 'platform_subsidy_factor';
    const valuesXStr = (req.query.valuesX as string) || '0.1,0.2,0.3,0.4,0.5';
    const paramY = (req.query.paramY as string) || 'competition_bonus';
    const valuesYStr = (req.query.valuesY as string) || '0.4,0.6,0.8,1.0,1.2';

    const valuesX = valuesXStr.split(',').map(parseFloat);
    const valuesY = valuesYStr.split(',').map(parseFloat);

    const result = await runParameterSweep(paramX, valuesX, paramY, valuesY);
    res.json(result);
  } catch (error) {
    console.error('Error in /api/sweep-heatmap:', error);
    res.status(500).json({ error: 'Parameter sweep failed', message: String(error) });
  }
});

/**
 * GET /api/hospitals
 * 获取医院网络中的医院列表
 * Query params:
 *   - network: network file name (default: 5_hospital_network.json)
 */
app.get('/api/hospitals', async (req: Request, res: Response) => {
  try {
    const networkFile = (req.query.network as string) || '5_hospital_network.json';
    const networkPath = path.join(DATA_DIR, networkFile);

    // Read network file directly
    const fs = await import('fs');
    const networkData = JSON.parse(fs.readFileSync(networkPath, 'utf-8'));

    const hospitals: HospitalNode[] = (networkData.hospitals || []).map((h: any) => ({
      id: h.id,
      name: h.name,
      bedCount: h.bed_count,
      specialties: h.specialties || [],
      transparency: h.initial_transparency || 0.5,
      strategy: 'share' as const,
      hiddenCostFactor: h.hidden_cost_factor || 0.3
    }));

    res.json({ hospitals });
  } catch (error) {
    console.error('Error in /api/hospitals:', error);
    res.status(500).json({ error: 'Failed to load hospitals', message: String(error) });
  }
});

/**
 * GET /api/networks
 * 获取可用的网络文件列表
 */
app.get('/api/networks', async (req: Request, res: Response) => {
  try {
    const fs = await import('fs');
    const files = fs.readdirSync(DATA_DIR).filter(f => f.endsWith('.json'));
    res.json({ networks: files });
  } catch (error) {
    console.error('Error in /api/networks:', error);
    res.status(500).json({ error: 'Failed to list networks', message: String(error) });
  }
});

/**
 * Health check endpoint
 */
app.get('/api/health', (req: Request, res: Response) => {
  res.json({ status: 'ok', timestamp: new Date().toISOString() });
});

/**
 * Fallback to index.html for SPA
 */
app.get('*', (req: Request, res: Response) => {
  const indexPath = path.join(PUBLIC_DIR, 'index.html');
  res.sendFile(indexPath, (err) => {
    if (err) {
      res.status(404).send('index.html not found. Please ensure the public/ directory exists.');
    }
  });
});

// Start server
app.listen(Number(PORT), HOST, () => {
  console.log(`=== 区域平台数据博弈透明度预测器 Web 服务 ===`);
  console.log(`服务地址: http://${HOST}:${PORT}`);
  console.log(`静态文件目录: ${PUBLIC_DIR}`);
  console.log(`数据目录: ${DATA_DIR}`);
  console.log('');
  console.log('可用 API 端点:');
  console.log('  GET /api/transparency-timeline - 透明度演化时间线');
  console.log('  GET /api/cascade-graph          - Cascade 传播路径图');
  console.log('  GET /api/sweep-heatmap          - 参数扫描热力图');
  console.log('  GET /api/hospitals              - 医院列表');
  console.log('  GET /api/networks               - 可用网络文件');
  console.log('  GET /api/health                - 健康检查');
  console.log('');
});

export default app;