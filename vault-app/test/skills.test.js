'use strict';
// подсказка навыка: по слову из словаря, без ложных срабатываний
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');
const { tmpVault, tmpDir } = require('./helpers');
const { findSkills, skillLines, buildSkillIndex } = require('../lib/skills.js');

const vault = tmpVault(), skills = tmpDir('sk-');
const skill = (id, description) => { fs.mkdirSync(path.join(skills, id)); fs.writeFileSync(path.join(skills, id, 'SKILL.md'), `---\nname: ${id}\ndescription: ${description}\n---\n\n# ${id}\n`); };
skill('video-reach', 'Короткие ролики: «почему мало просмотров», длина и частота');
skill('office-network', '>-\n  Работа с сетью в офисе: роутер,\n  принтер, «медленный интернет»');
skill('invoices', 'Счета и оплата: просмотр, отправка, напоминания');
fs.writeFileSync(path.join(vault, 'facts', 'skill_words.md'), [
  '# слова', '',
  '- просмотров, охват → video-reach',
  '- роутер, принтер, сеть? → office-network',
  '- счёт?, выставить счёт → invoices',
  '- перевод → no-such-skill',
].join('\n'));
const ids = q => findSkills(q, { dir: skills, vaultDir: vault }).map(r => r.doc.id);

test('слово из словаря ведёт к навыку, описание — из строки или из блока YAML', () => {
  assert.deepEqual(ids('глянь, почему просмотров мало'), ['video-reach']);
  assert.deepEqual(ids('в офисе опять принтер не печатает'), ['office-network']);
  assert.deepEqual(ids('надо выставить счёт за хостинг'), ['invoices']);
  assert.match(skillLines(findSkills('роутер', { dir: skills, vaultDir: vault })), /^🛠 подходит навык office-network: Работа с сетью в офисе: роутер, принтер/);
});

test('не подсказывает зря: многозначное слово, слово из чужого описания, адрес, реплика пульта, навыка нет', () => {
  for (const q of ['сеть магазинов открылась', 'за чей счёт обед', 'медленный интернет', 'https://video.example/охват/7',
    '[ТИК АУДИТА 01:53 · таймер] просмотров мало', '[AUDIT TICK 01:53 · timer] роутер', 'перевод готов', '']) assert.deepEqual(ids(q), [], q);
});

test('нет словаря — нет подсказок', () => {
  assert.deepEqual(findSkills('роутер и принтер', { dir: skills, vaultDir: tmpVault() }), []);
});

test('хук: память и навык одним ответом; нечего сказать — молчит', () => {
  const env = { ...process.env, VAULT_DIR: vault, SKILLS_DIR: skills };
  const say = prompt => spawnSync(process.execPath, [path.join(__dirname, '..', 'bin', 'vault-recall'), '--hook'], { env, input: JSON.stringify({ prompt }), encoding: 'utf8' }).stdout;
  assert.match(say('что по мобилке и почему охват упал'), /desk_mobile[\s\S]*\n🛠 подходит навык video-reach/);
  assert.equal(say('ок'), '');
});

test('образец словаря ведёт к навыкам этого репозитория', { skip: !fs.existsSync(path.join(__dirname, '..', '..', 'claude', 'skills')) }, () => {
  const root = path.join(__dirname, '..', '..');
  const index = buildSkillIndex(path.join(root, 'claude', 'skills'), path.join(root, 'vault'));
  const found = q => findSkills(q, { index }).map(r => r.doc.id);
  const names = fs.readdirSync(path.join(root, 'claude', 'skills')).sort();
  assert.deepEqual(index.groups.map(g => g.targets[0]).sort(), names, 'у каждого навыка есть строка, лишних нет');
  assert.deepEqual(found('the landing page is boring'), ['landing-ux-motion']);
  assert.deepEqual(found('why do my reels get no reach'), ['instagram-algorithm']);
  assert.deepEqual(found('the wi-fi in the office drops'), ['field-network']);
  assert.deepEqual(found('was the server hacked?'), ['server-security']);
  assert.deepEqual(found('our crm looks like AI'), ['crm-ui-design']);
  for (const q of ['did we deploy the api?', 'fix the failing test', 'who pays for the domain', 'the network request fails']) assert.deepEqual(found(q), [], q);
});
