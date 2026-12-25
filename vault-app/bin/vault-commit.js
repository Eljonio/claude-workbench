#!/usr/bin/env node
// vault-commit — снимок памяти в локальный git. Без него правка больших заметок идёт без страховки.
//
//   vault-commit                  обычный снимок (ничего не изменилось — молча выходит)
//   vault-commit "текст"          снимок со своим сообщением
//   vault-commit --before <файл>  снимок ПЕРЕД опасной правкой файла (вызывать до перезаписи)
//
// Репозиторий ЛОКАЛЬНЫЙ, remote у него быть не должно: в заметки может попасть что-то секретное.
'use strict';
const path = require('path');
const os = require('os');
const fs = require('fs');
const { spawnSync } = require('child_process');

const VAULT = process.env.VAULT_DIR || path.join(os.homedir(), 'claude-vault');
const git = (...a) => spawnSync('git', ['-C', VAULT, ...a], { encoding: 'utf8', windowsHide: true });

// причина одной строкой: git сначала может написать предупреждения, а сбой — это строка fatal: или error:
const fail = why => {
  const lines = String(why || 'git не ответил').trim().split('\n');
  console.error('vault-commit: ' + (lines.find(l => /^(fatal|error):/.test(l)) || lines[0]));
  process.exit(1);
};

if (!fs.existsSync(VAULT)) fail(`нет папки ${VAULT}`);
if (!fs.existsSync(path.join(VAULT, '.git'))) fail(`git не заведён (git init в ${VAULT})`);

const remotes = (git('remote').stdout || '').trim();
if (remotes) {
  console.error(`⚠ vault-commit: у репозитория памяти есть remote (${remotes.replace(/\n/g, ' ')}).`);
  console.error('  Пушить память наружу нельзя, пока в ней могут быть секреты.');
}

// Снимки — по очереди: хуки разных сессий срабатывают одновременно, и git падает на index.lock.
const GIT = (git('rev-parse', '--absolute-git-dir').stdout || '').trim() || path.join(VAULT, '.git');
const TURN = path.join(GIT, 'vault-commit.pid');
const olderThan = (file, ms) => { try { return Date.now() - fs.statSync(file).mtimeMs > ms; } catch { return false; } };
const gone = file => { // замок убитого снимка — ничей
  try { process.kill(+fs.readFileSync(file, 'utf8') || process.pid, 0); return false; } catch (e) { return e.code === 'ESRCH'; }
};
const taken = e => e.code === 'EEXIST' || (e.code === 'EPERM' && process.platform === 'win32'); // так Windows отвечает о файле, который сосед как раз удаляет
for (const until = Date.now() + 5000; ;) {
  try { fs.writeFileSync(TURN, String(process.pid), { flag: 'wx' }); break; } catch (e) { if (!taken(e)) fail(e.message); }
  if (gone(TURN) || olderThan(TURN, 60e3)) { fs.rmSync(TURN, { force: true }); continue; }
  if (Date.now() > until) fail('другой снимок идёт дольше 5 с');
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50);
}
process.on('exit', () => { try { fs.rmSync(TURN, { force: true }); } catch {} });
// index.lock старше 10 минут — след выключения посреди снимка; пока он лежит, git не запишет ничего
const INDEX_LOCK = path.join(GIT, 'index.lock');
if (olderThan(INDEX_LOCK, 10 * 60e3)) fs.rmSync(INDEX_LOCK, { force: true });

const args = process.argv.slice(2);
let msg = args[0] || '';
if (args[0] === '--before') msg = `перед правкой ${args[1] || '?'}`;

const added = git('add', '-A');
if (added.status !== 0) fail(added.stderr);
if (git('diff', '--cached', '--quiet').status === 0) process.exit(0); // нечего коммитить

const files = (git('diff', '--cached', '--name-only').stdout || '').split('\n').filter(Boolean).length;
const stat = (git('diff', '--cached', '--shortstat').stdout || '').trim();
if (!msg) msg = `память: ${files} файл(ов) изменено`;

// имя и почта для снимков — свои, локальные, чтобы не зависеть от глобальных настроек git
const r = git('-c', 'user.name=vault', '-c', 'user.email=vault@localhost', 'commit', '-q', '-m', msg, '-m', stat);
if (r.status !== 0) fail(r.stderr || r.stdout);
console.log(`✓ снимок: ${msg} (${stat})`);
