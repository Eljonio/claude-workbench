#!/usr/bin/env node
// install-settings — write the Vault hooks and the memory folder into Claude Code's settings.json, keeping everything else.
//
//   node install-settings.js <path to settings.json> <claude-workbench folder> <claude-vault folder> [--panel]
//
// --panel also adds the session panel's hooks (panel/bin/claude-panel hook-start / hook-stop / hook-prompt).
// Safe to re-run: this kit's previous hooks (commands containing /vault-app/bin/) are replaced, other hooks stay.
// The old file is kept next to it as settings.json.bak-<date>.
'use strict';
const fs = require('fs');
const path = require('path');

const argv = process.argv.slice(2);
const withPanel = argv.includes('--panel');
const [settingsPath, kitDir, vaultDir] = argv.filter(a => a !== '--panel');
if (!settingsPath || !kitDir || !vaultDir) {
  console.error('usage: node install-settings.js <settings.json> <claude-workbench> <claude-vault>');
  process.exit(1);
}
const fwd = p => path.resolve(p).replace(/\\/g, '/'); // forward slashes work in both Git Bash and PowerShell

let settings = {};
if (fs.existsSync(settingsPath)) {
  const raw = fs.readFileSync(settingsPath, 'utf8').replace(/^﻿/, '');
  try { settings = raw.trim() ? JSON.parse(raw) : {}; } catch (e) {
    console.error(`settings.json is not valid JSON (${e.message}). Fix it by hand and run again; the file was not changed.`);
    process.exit(2);
  }
  const stamp = new Date().toLocaleString('sv-SE').replace(/[-:]/g, '').replace(' ', '-');
  fs.copyFileSync(settingsPath, `${settingsPath}.bak-${stamp}`);
}

const bin = s => fwd(path.join(kitDir, 'vault-app', 'bin', s));
const cmd = (script, arg = '') => `node "${bin(script)}" ${arg}`.trimEnd();
const norm = h => (typeof h.command === 'string' ? h.command.replace(/\\/g, '/') : '');
const VAULT_HOOK = h => norm(h).includes('/vault-app/bin/');
const PANEL_HOOK = h => norm(h).includes('/panel/bin/claude-panel');

settings.autoMemoryDirectory = fwd(vaultDir);
settings.hooks = settings.hooks || {};
function put(event, hooks, ours = VAULT_HOOK) {
  const groups = (settings.hooks[event] || [])
    .map(g => ({ ...g, hooks: (g.hooks || []).filter(h => !ours(h)) }))
    .filter(g => g.hooks.length);
  groups.push({ hooks: [].concat(hooks).map(h => ({ type: 'command', ...h })) });
  settings.hooks[event] = groups;
}
put('SessionStart', { command: cmd('vaultctl.js', 'hook-start'), timeout: 20, statusMessage: 'Vault: starting' });
put('SessionEnd', { command: cmd('vaultctl.js', 'hook-stop'), timeout: 10 });
const guard = { command: cmd('compact-guard'), timeout: 5 };
put('UserPromptSubmit', [{ command: cmd('vault-recall', '--hook'), timeout: 5 }, guard]);
put('PostToolBatch', guard);
put('Stop', { command: cmd('action-log', '--hook'), timeout: 5 });
if (withPanel) {
  const panel = arg => `"${fwd(path.join(kitDir, 'panel', 'bin', 'claude-panel'))}" ${arg}`;
  put('SessionStart', { command: panel('hook-start'), timeout: 10 }, PANEL_HOOK);
  put('SessionEnd', { command: panel('hook-stop'), timeout: 10 }, PANEL_HOOK);
  put('UserPromptSubmit', { command: panel('hook-prompt'), timeout: 5 }, PANEL_HOOK);
}

fs.mkdirSync(path.dirname(settingsPath), { recursive: true });
fs.writeFileSync(settingsPath, JSON.stringify(settings, null, 2) + '\n', 'utf8'); // no BOM
console.log(`  [ok] settings.json: Vault hooks${withPanel ? ' + panel hooks' : ''}, autoMemoryDirectory = ${settings.autoMemoryDirectory}`);
