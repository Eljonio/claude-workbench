'use strict';
// Проверка после установки: каждый хук памяти из ~/.claude/settings.json запускается ровно той командой, что туда записана,
// и отвечает на поддельный ввод. В npm test не входит — нужен установленный комплект:  node test/installed-hooks.js
// Журнал и отметки пишутся во временную папку, настоящая память остаётся как была.
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'installed-hooks-'));
const hooks = JSON.parse(fs.readFileSync(path.join(os.homedir(), '.claude', 'settings.json'), 'utf8')).hooks;
const now = new Date().toISOString();
const chat = path.join(tmp, 'chats', '-demo', 'demo0000.jsonl');
fs.mkdirSync(path.dirname(chat), { recursive: true });
fs.writeFileSync(chat, [
  { type: 'user', timestamp: now, message: { role: 'user', content: 'pay for the domain' } },
  { type: 'assistant', timestamp: now, message: { model: 'claude-opus-5-6', content: [{ type: 'text', text: 'Paid until May.' }], usage: { input_tokens: 304000, output_tokens: 10 } } },
].map(o => JSON.stringify(o)).join('\n') + '\n');

// настройки сжатия — по умолчанию, что бы ни стояло у того, кто запускает
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !/^(CLAUDE_|DISABLE_)/.test(k)));
Object.assign(env, { XDG_STATE_HOME: path.join(tmp, 'state'), CLAUDE_CONFIG_DIR: tmp, CHATS_DIR: path.join(tmp, 'chats') });
function fire(event, more = {}) {
  const ours = (hooks[event] || []).flatMap(g => g.hooks).filter(h => h.command.replace(/\\/g, '/').includes('/vault-app/bin/'));
  assert.ok(ours.length, `${event}: хук не установлен`);
  const input = JSON.stringify({ session_id: 'installed-hooks', transcript_path: chat, hook_event_name: event, prompt: 'what are the open tasks?' });
  return ours.map(h => {
    const r = spawnSync(h.command, { shell: true, input, encoding: 'utf8', timeout: 60000, env: { ...env, ...more } });
    assert.equal(r.status, 0, `${event}: ${h.command}\n${r.stderr}`);
    assert.equal(r.stderr, '', `${event}: ${h.command}`);
    return r.stdout;
  }).join('\n');
}

(async () => {
  assert.equal(fire('SessionStart').trim(), '', 'сбоев нет — на старте тишина');
  const prompt = fire('UserPromptSubmit');
  assert.match(prompt, /project_open_tasks/, 'подсказка из памяти');
  assert.match(prompt, /304 из 367 тыс\./, 'предупреждение о сжатии чата');
  assert.equal(fire('PostToolBatch').trim(), '', 'второй раз о том же пороге не говорит');

  const vault = path.join(tmp, 'vault');
  fs.mkdirSync(vault);
  fire('Stop', { VAULT_DIR: vault });
  const journal = () => fs.readdirSync(vault, { recursive: true }).map(String).find(f => f.endsWith('.md'));
  for (let i = 0; i < 100 && !journal(); i++) await new Promise(r => setTimeout(r, 100));
  assert.match(fs.readFileSync(path.join(vault, journal()), 'utf8'), /pay for the domain[^]*Paid until May\./, 'журнал дня');
  fire('SessionEnd');
  fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); // Windows отпускает файлы не сразу
  console.log('хуки отвечают: ' + ['SessionStart', 'UserPromptSubmit', 'PostToolBatch', 'Stop', 'SessionEnd'].join(', '));
})();
