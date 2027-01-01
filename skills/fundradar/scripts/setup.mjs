// FundRadar · LicenseRef-MITNC-1.0. Requires Node.js 22.20+, no npm dependencies.
import { createHash } from 'node:crypto';
import { chmodSync, copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { spawnSync } from 'node:child_process';

const tag = 'v0.7.0-beta';
const installerHash = '550d69d94ef7b15e92d506f6c244522d85e5391a032cda9a297ba92ecaffa19e';
const digest = 'b278ff0408cac40ae347d58a04105b1e83dd08cf665db2e8e4b7c532e874f9b8';
const win = process.platform === 'win32';
const base = join(homedir(), '.fundradar', 'agents', tag);
const python = join(base, 'runtime', win ? 'Scripts/python.exe' : 'bin/python');
const ready = join(base, 'ready');
const wheels = {
  "linux": {
    "url": "https://files.pythonhosted.org/packages/3d/aa/26d64642d808de4a652579ef950d7cd2d37f080a8babf9c67c6b75fc4c3f/uv-0.13.9-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
    "hash": "d7f459fe4fd247d830351c75686d3996ace3c6f3f728eb0e85a30b7ada0cef19"
  },
  "musl": {
    "url": "https://files.pythonhosted.org/packages/fe/fe/794884de0efd3ac77a427cab21aa72c0483e100c55a42cd5cbb02c141b84/uv-0.13.9-py3-none-musllinux_1_1_x86_64.whl",
    "hash": "2c45530751517d6c3bbc69a19473f6effe47cce047bede01ffd8af7ea7b36b25"
  },
  "win32": {
    "url": "https://files.pythonhosted.org/packages/dd/ef/ceeabf3631117f7354787d9fb1ffe943899e59ed4b887a696ed547e47e76/uv-0.13.9-py3-none-win_amd64.whl",
    "hash": "6a44b2ed8111d2f60d2b92627c5dccda3f7ed7570b18ce115e569cd68c28246b"
  }
};

function run(file, args, options = {}) {
  const child = spawnSync(file, args, {stdio: 'inherit', shell: false, ...options});
  if (child.error) throw child.error;
  if (child.status !== 0) throw new Error('命令未完成，请检查上方错误。');
}

function verify(file, hash) {
  if (createHash('sha256').update(readFileSync(file)).digest('hex') !== hash)
    throw new Error('SHA-256 校验失败，已停止安装。');
}

function system(name) {
  return win ? join(process.env.SystemRoot, 'System32', name + '.exe') : '/usr/bin/' + name;
}

function download(work, url, file, hash) {
  run(system('curl'), ['-q', '--fail', '--silent', '--show-error', '--proto', '=https',
    '--connect-timeout', '20', '--max-time', '240', '--output', file, url], {cwd:work});
  verify(file, hash);
}

function ensureUV(work, env) {
  const cmd = win ? 'uv.exe' : 'uv';
  const probe = spawnSync(cmd, ['--version'], {cwd:work, env, encoding:'utf8'});
  if (probe.status === 0 && /^uv \d+\./.test(probe.stdout)) return cmd;
  const platform = !win && !process.report.getReport().header.glibcVersionRuntime ? 'musl' : process.platform;
  const zip = join(work, 'uv.zip');
  const member = 'uv-0.13.9.data/scripts/' + cmd;
  const {url, hash} = wheels[platform];
  download(work, url, zip, hash);
  if (win) run(system('tar'), ['-xf', zip, '-C', work, member], {cwd:work});
  else run(system('unzip'), ['-q', zip, member, '-d', work], {cwd:work});
  const dir = join(work, 'uv-0.13.9.data', 'scripts');
  const exe = join(dir, cmd);
  chmodSync(exe, 0o700);
  const key = Object.keys(env).find(k => k.toUpperCase() === 'PATH') || 'PATH';
  env[key] = dir + (win ? ';' : ':') + (env[key] || '');
  return exe;
}

function install(bundle) {
  console.error('准备 FundRadar ' + tag + '，首次安装需要联网下载依赖。');
  const work = mkdtempSync(join(tmpdir(), 'fundradar-'));
  try {
    const file = join(work, 'install.py');
    if (bundle) {
      copyFileSync(join(bundle, 'install.py'), file);
      verify(file, installerHash);
    }
    else download(work, 'https://raw.githubusercontent.com/daojiancha/FundRadar/' + tag + '/tools/install.py', file, installerHash);
    const env = {...process.env, UV_SYSTEM_CERTS:'true', UV_NO_CONFIG:'1'};
    delete env.VIRTUAL_ENV;
    const uv = ensureUV(work, env);
    const args = ['run','--no-project','--no-config','--no-env-file','--python','3.12','python','-I','-X','utf8',file,'setup'];
    if (bundle) args.push('--archive', join(bundle,'source.zip'));
    run(uv,args,{cwd:work,env});
  } finally {
    rmSync(work, {recursive:true,force:true,maxRetries:3});
  }
}

function main([action, ...args]) {
  if (!action || ['--help','-h'].includes(action)) {
    console.log('node scripts/setup.mjs setup | ask "问题" [--on-demand] | configure --fund 161725 --stock 000333 [--dry-run] | status | schedule --at HH:MM --confirm-network | pause | ui | monitor | connect CLIENT | disconnect CLIENT');
    return;
  }
  if (!['win32','linux'].includes(process.platform) || process.arch !== 'x64')
    throw new Error('仅支持 Windows x64 和 Linux x86_64。');
  const installed = existsSync(ready) && readFileSync(ready,'utf8').trim() === digest && existsSync(python);
  if (action === 'setup') {
    if (args.length && !(args.length === 2 && args[0] === '--bundle')) throw new Error('setup [--bundle DIR]');
    if (!installed) return install(args.length ? resolve(args[1]) : null);
  }
  if (!installed) throw new Error('尚未安装，请在获得授权后先执行 setup。');
  const prefix = ['-I','-X','utf8','-m'];
  if (action === 'connect' || action === 'disconnect') {
    if (!args.length || args[0].startsWith('-')) throw new Error('请指定目标客户端。');
    return run(python, [...prefix,'fundradar.installer',action === 'connect' ? 'install' : 'remove',...args,'--mcp-only']);
  }
  run(python, [...prefix,'fundradar.onboard',action,...args]);
}

try { main(process.argv.slice(2)); }
catch (error) { console.error('FundRadar · ' + error.message); process.exitCode = 1; }
