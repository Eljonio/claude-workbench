# claude-workbench in detail

The short version is in the [README](../README.md). This page has the full description: what is inside, how the memory is organised, the installer, checks and limits.

The setup one person uses to work with Claude Code every day, with the personal parts taken out: working rules for the
agent, each with the real mistake behind it; a long-term memory wired into Claude Code's hooks; method skills; and a
session panel (a desktop window on Linux, a terminal view on any OS) that watches all open sessions and runs a read-only
auditor over them. It installs into your home folder
with one script and starts with an empty memory that fills up as you work.

It is for people who use Claude Code across many projects and sessions, and keep running into the same problems: the
agent forgets what was decided yesterday, reports stale status with confidence, says "done" without checking where you
will look, does more than it was asked, or takes an irreversible step without a rehearsal.

## Where to look first

| to check | open |
|---|---|
| 70 rules in 9 topics, each as rule / why (the incident) / how to apply | [`rules/`](../rules) (index in [`rules/README.md`](../rules/README.md)) |
| the short form Claude Code loads in every session, and how memory is explained to a fresh agent | [`claude/CLAUDE.md`](../claude/CLAUDE.md) |
| method skills: event chains, CRM interfaces, landing pages and motion, server security, field networks, TikTok, Instagram | [`claude/skills/`](../claude/skills) |
| the session panel (in a terminal on any OS; as a desktop window with a sandboxed auditor on Linux, X11) | [`panel/`](../panel) ([`panel/README.md`](../panel/README.md)) |
| the memory layout an agent starts from, and note templates with frontmatter | [`vault/`](../vault), [`templates/`](../templates) |
| how the hooks are merged into an existing `settings.json` without touching other settings | [`vault-app/bin/install-settings.js`](../vault-app/bin/install-settings.js), [`claude/settings.example.json`](../claude/settings.example.json) |
| one memory server for any number of sessions, and finding the Claude Code process on Windows / Linux / macOS | [`vault-app/bin/vaultctl.js`](../vault-app/bin/vaultctl.js), [`vault-app/lib/platform.js`](../vault-app/lib/platform.js) |
| the guard that rejects requests sent to the local server by other sites through the browser | `guard()` in [`vault-app/server.js`](../vault-app/server.js) |
| whether the memory is used at all: read-only measurements over your own chats | [`vault-app/scripts/skill-usage/`](../vault-app/scripts/skill-usage) |
| what is tested | [`vault-app/test/`](../vault-app/test): 89 tests, `npm test`; [`panel/tests/`](../panel/tests): 143 tests, `python3 -m unittest discover -s tests`; throwaway folders, no network |

## The problem

Claude Code starts every session with an empty context. It has two built-in ways to carry knowledge over: `CLAUDE.md`
files that you write, and auto memory that Claude writes (a `MEMORY.md` index plus topic notes, per repository).
Used as is, a few things go wrong over weeks of real work:

- **Memory is split per repository** and nothing checks it. A status written in three notes goes stale in two of them.
- **Rules without reasons don't hold.** "Always verify before saying done" gets bent the first time a case looks
  slightly different. A rule that carries the incident it came from survives that case.
- **Nothing makes the agent look.** Relevant memory exists, but the agent answers from the current context.
- **Notes grow.** Project logs reach hundreds of kilobytes; reading them whole wastes the context window.
- **Long chats get compacted.** Claude Code replaces the chat with a summary, and a decision that was only in the chat is
  gone; after 30 days the transcript itself is deleted.
- **Several sessions at once lose track of each other.** Two sessions edit one repository, a subagent's report goes
  unread, a session closes with a fact that never reached memory.

The workbench addresses these with:

1. **Rules with reasons** ([`rules/`](../rules)): memory and facts, verification, scope, irreversible actions,
   subagents, communication, other people's systems, problem solving, code changes. Every rule has a "why" taken from
   an actual failure (names and projects removed), and a "how to apply".
2. **One memory for all projects**: `autoMemoryDirectory` points Claude Code's auto memory at `~/claude-vault`, a plain
   Markdown folder in a local git repository (it can be opened in Obsidian).
3. **Facts**: statuses ("submitted", "deployed", "paid") are records with a state, a source, a date, an edit history and
   a re-check period, instead of sentences copied between notes.
4. **Recall**: a `UserPromptSubmit` hook adds up to 1 KB of the most relevant facts and notes to each prompt, and names
   the skill to open first when you use one of your words for it. It runs locally, without network calls or an LLM.
5. **A navigator**: `vault find → vault toc → vault show <note> '#section'`, so large notes are read one section at a
   time, plus a local web UI. Search matches word forms and a synonyms file.
6. **Method skills** ([`claude/skills/`](../claude/skills)): the result of research trips the agent took when it lacked
   the know-how, written so the next session starts from them instead of from zero.
7. **Nothing is lost with the chat**: a warning about ten minutes before the chat is compacted, so that decisions get
   written down in time, and a day journal: what you asked, why Claude did it that way, the steps, the answer.
8. **A session panel with an auditor** ([`panel/`](../panel), optional; in any terminal, or as a desktop window on Linux/X11): every open session and its subagents
   on one screen, warnings about conflicts, a journal of every session, and a sandboxed Claude Code session that
   reviews the others and logs state-changing facts for memory.

## Working rules: what "like the owner" means

The point is that someone else can work with Claude Code the way the owner does, without the owner's data. That
comes down to four things, all in this repository:
- the **principles** at the top of [`claude/CLAUDE.md`](../claude/CLAUDE.md): no problem is unsolvable until the
  four-step ladder is done; ask for a research trip when you lack taste, and write what you learned into a skill;
- the **70 rules** with their incidents ([`rules/`](../rules));
- **memory that is written without being asked**, with statuses as facts (`vault fact`);
- **the panel's auditor**, which catches what a busy session misses.

## What's inside

```
rules/                 70 rules, rule / why / how to apply, one file per topic (English)
claude/
  CLAUDE.md            → ~/.claude/CLAUDE.md: principles, how memory works, the rules in short form
  settings.example.json  the hooks and autoMemoryDirectory the installer writes
  skills/              → ~/.claude/skills/:
    vault-memory/        how the agent uses the memory tools
    event-chains/        "event → who is forced to buy or sell → when", checked with data
    crm-ui-design/       a CRM or admin that looks like real software, with numbers and a measured check
    landing-ux-motion/   landing-page hierarchy, animation timing, scroll scenes, lead forms
    server-security/     read-only audit, changes with automatic rollback, hardening `claude -p` in production
    field-network/       on-site network work, with network-doctor.sh
    tiktok-algorithm/    how TikTok distributes views, a video template, analytics
    instagram-algorithm/ how Instagram distributes reach, SEO, Trial Reels, posting time
panel/                 the session panel with the auditor (Python; a terminal view anywhere, a GTK 3 window on Linux/X11)
vault/                 → ~/claude-vault: empty memory (index, folders, open tasks, test checklist, facts files)
templates/             notes (user, feedback, project state, project log, reference), agent, agent desk, skill
vault-app/             memory server, CLI, facts, recall (a cross-platform copy of vault-app, see below)
bin/                   vault, vault-recall, vault-commit, vaultctl, action-log, claude-panel wrappers for Git Bash (sh) and cmd/PowerShell (.cmd)
install.sh             installer for Linux and macOS
install.ps1            installer for Windows
```

## How the memory is organized

```
~/claude-vault/
  MEMORY.md            index: one line per note; Claude Code loads its first 200 lines / 25 KB into every session
  user/                who the user is, how they like to work
  feedback/            how to work: corrections and confirmed approaches; ⚡ marks the important ones
  project/             goals, state, deadlines; project_open_tasks, project_test_checklist, desk_<agent>
  reference/           where things are: services, hosts, dashboards (names of secrets, never values)
  facts/
    facts.json         facts with state, source, history (written only through `vault fact`)
    FACTS.md           generated readable view
    synonyms.md        your words for things → which facts and notes recall should bring up
    skill_words.md     your words for tasks → which skill to open before starting
    memory-pins.md     notes pinned to the short index built by `vault index --build`
  logs/YYYY-MM/        day journals, one file per day, written by the program
  closed/              optional: topics you are done with. Found by `vault find`, never suggested, not checked by `vault issues`
```

- **Notes** have frontmatter (`name`, `description`, `metadata.type`), link with `[[note_name]]`, and carry
  `Last updated: **YYYY-MM-DD**`. `feedback` and `project` notes always have **Why:** and **How to apply:**.
- **Large topics are a pair**: `project_x` holds the current state and is edited in place (closed items deleted,
  refuted claims moved to a "Refuted" block); `project_x_log` is append-only, newest entry on top, with headings
  `## ✅|⏳|⛔ YYYY-MM-DD — summary` that the navigator reads as a timeline.
- **Facts** are written the moment state changes, without the user asking:
  `vault fact set api_v2_deploy status='deployed, 1.4.2 live' state=done src='curl /api/version'`.
  A note shows the live value with `{{fact:api_v2_deploy}}`. Values that look like credentials are rejected.
- **Agents** that work on an area across sessions get `~/.claude/agents/<name>.md` and a desk note
  `project/desk_<name>.md` (state, open tasks, what waits for a decision).

The hooks the installer adds to `~/.claude/settings.json`:

| hook | command | what it does |
|---|---|---|
| `SessionStart` | `vaultctl.js hook-start` | starts the memory server if it isn't running (one per machine), registers the session with the Claude Code PID, snapshots the vault to git; tells you if one of these hooks has been failing |
| `SessionEnd` | `vaultctl.js hook-stop` | snapshots again, unregisters the session, stops the server after the last one; the server also exits by itself when no registered Claude Code process is alive |
| `UserPromptSubmit` | `vault-recall --hook` | prints up to 1 KB of matching facts and notes and up to two skill names, which Claude Code adds to the prompt as context; says nothing when it isn't sure |
| `UserPromptSubmit`, `PostToolBatch` | `compact-guard` | reads the size of the chat from its transcript and speaks twice: when the chat is big enough to be compacted while you are away (200K tokens), and about ten minutes before the limit |
| `Stop` | `action-log --hook` | rebuilds today's journal in `logs/` in the background; phrases listed in `hide.json` are left out |

A failing hook never blocks the chat. The reason is kept in `~/.local/state/vault-app/*.err` (on Windows
`%LOCALAPPDATA%\vault-app`), shown at the next session start and removed after the first success.

The journal holds your requests and Claude's answers, shortened, with passwords and tokens masked, and it stays in your
memory folder and its local git until you delete it. If you don't want it, remove the `Stop` hook from `settings.json`;
running the installer again puts it back.

To keep something out of the journal, list it in `~/.local/state/action-log/hide.json` as
`[["regular expression", "replacement"]]`. The journal is rebuilt from the chat after every answer, so manual edits do
not last.

## Making the hints yours

Recall works by words, so it gets better when it knows yours:

- **`facts/synonyms.md`**: how you call things. `- crm, admin?, kanban → desk_crm`. A `?` marks a word with other
  meanings: on its own it brings nothing up. `vault-recall --why "phrase"` shows which words matched and the scores.
- **`facts/skill_words.md`**: the same format, the target is a skill folder in `~/.claude/skills`. A skill is suggested
  only by a word from this file. The installer doesn't touch an existing memory, so after an update copy the sample
  from [`vault/facts/skill_words.md`](../vault/facts/skill_words.md) yourself.
- **`node vault-app/scripts/chat-freq.js`** counts how often you use each word in your prompts, so that words you say
  every day stop counting as a topic. The result is personal and stays in `vault-app/lib/chat-freq.json`, which git
  ignores; without it all words weigh the same. Run it once in a couple of months.

Then check that it helped: [`vault-app/scripts/skill-usage/`](../vault-app/scripts/skill-usage) counts how often the
hook brought what Claude needed.

| variable | meaning |
|---|---|
| `VAULT_SSH_HOSTS=name,name` | servers `vault verify` may read over ssh (names from `~/.ssh/config`) for facts with an `ssh_grep` check. Empty by default: no connections |
| `VAULT_EVERYDAY=name,name` | notes that everything links to; recall leaves them out of the "nearby" line |
| `VAULT_CHAT_FREQ` | another place for the word frequencies |
| `VAULT_DIR`, `SKILLS_DIR`, `CHATS_DIR` | memory, skills and chat transcripts, if they aren't in the usual folders; the journal and the compaction warning also respect `CLAUDE_CONFIG_DIR` |
| `VAULT_PORT` | port of the memory server, 4040 by default. A copy on another port keeps its own run folder, so it can't stop the main one |

## Install

Requirements: [Claude Code](https://code.claude.com/docs), Node.js 20 or newer, git. For the panel: Python 3.9 or newer;
its desktop window also needs Linux with X11, GNOME Terminal, GTK 3, VTE and libwnck (`sudo apt install python3-gi
gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-wnck-3.0`).

```bash
# Linux / macOS
git clone https://github.com/Eljonio/claude-workbench && cd claude-workbench
./install.sh                      # options: --owner "Name", --force, --panel
```

```powershell
# Windows (PowerShell or cmd, no administrator rights)
powershell -ExecutionPolicy Bypass -File install.ps1      # options: -Owner "Name", -Force
```

What the installer does, in order: checks Node and git; copies the workbench to `~/claude-workbench` (rules, templates
and the panel are read from there); installs `~/.claude/CLAUDE.md`; installs the skills; creates `~/claude-vault` with
a local git repository; adds the hooks from the table above and `autoMemoryDirectory` to `~/.claude/settings.json` (with `--panel`,
the panel's three hooks too); puts the commands on PATH (`~/.local/bin` symlinks on Linux/macOS,
`%USERPROFILE%\claude-workbench\bin` on the user PATH on Windows; with `--panel`, `claude-panel` as well); starts the
memory server once to check it.

With `--panel` on Linux with X11, the panel window starts with the first interactive Claude Code session and closes
60 s after the last one. On Wayland, macOS and Windows open the panel in a terminal: `claude-panel tui`
(`claude-panel.cmd tui` on Windows, which needs Python).
`claude-panel install-dock` adds a GNOME launcher; `claude-panel auditor off` turns the auditor off (it is the only
part that spends tokens). Details: [`panel/README.md`](../panel/README.md).

It doesn't overwrite anything silently:
- an existing `~/claude-vault` is never touched;
- an existing, different `CLAUDE.md` stays; the workbench's version is written next to it as `CLAUDE.kit.md` to merge by
  hand (`--force` / `-Force` replaces it and keeps a `.bak-<date>` copy);
- an existing skill with the same name stays unless `--force`;
- `settings.json` keeps all other keys and hooks, the old file is saved as `settings.json.bak-<date>`, and re-running
  replaces the workbench's own hooks instead of adding duplicates. Invalid JSON stops the installer without changing the file.

To install by hand instead: copy `claude/CLAUDE.md` and `claude/skills/` into `~/.claude/`, copy `vault/` to
`~/claude-vault` and `git init` it, and merge `claude/settings.example.json` into `~/.claude/settings.json`.

After installing, in a new terminal: `vault issues` and `vault fact ls` should answer, and in a Claude Code session
`http://127.0.0.1:4040` shows the web UI. If you want the long rules in context at all times rather than opened on
demand, copy `rules/*.md` into `~/.claude/rules/` (Claude Code loads every `.md` file there in each session; about
50 KB).

To update: `git pull`, then run the installer again. New hooks are added, your memory and settings stay.

To remove: delete the hooks whose command contains `/vault-app/bin/` and `autoMemoryDirectory` from `~/.claude/settings.json` (or restore a
`.bak-<date>` copy), delete `~/claude-workbench`, the symlinks in `~/.local/bin` (or the PATH entry on Windows), and
the installed skills in `~/.claude/skills/`. `~/claude-vault` is your data; keep it or delete it.

## Relationship to vault-app

The memory server, CLI, facts, recall and hooks are [vault-app](https://github.com/Eljonio/vault-app). The workbench
bundles a copy of it with the same features (as of 2026-12-25) instead of depending on that repository, because
vault-app's helper scripts are bash and use `flock`, `ss` and `curl`, so it runs only on Linux, while the workbench has
to install on Windows from one folder without network access.

What differs in the copy:
- `bin/vaultctl.js` and `bin/vault-commit.js` replace the bash `vaultctl` and `vault-commit`: a lock file instead of
  `flock`, an HTTP check instead of `ss`/`curl`, and Claude Code process detection through
  [`lib/platform.js`](../vault-app/lib/platform.js) (`/proc` on Linux, `ps` on macOS, `Get-CimInstance` on Windows).
- `lib/platform.js` also opens links with the system default program (`explorer`, `open`, `xdg-open`) and puts runtime
  files in the OS temp folder when `XDG_RUNTIME_DIR` is unset.
- `bin/install-settings.js` is new: it merges the hooks into `settings.json`.
- New notes created from the web UI start with "Last updated" instead of the Russian "Последнее обновление".
- `VAULT_OWNER` (set by the Windows installer) works as an alias of `VAULT_USER`.
- `bin/install-settings.js --panel` also merges the panel's hooks.
- `test/kit.test.js` covers the parts above; the vault-app tests are the same, except that they start the scripts
  through `node` so they don't depend on the shebang.

Everything else, including `guard()` (Host allow-list against DNS rebinding, `Origin` / `Sec-Fetch-Site` checks on
`/api/` and `/file/`, JSON-only POST bodies) and its test, is the same as in vault-app.

## What was verified

- `npm test` in `vault-app/`: 89 tests, 89 pass (Linux, Node 24).
- `python3 -m unittest discover -s tests` in `panel/`: 143 tests, 143 pass (Linux, Python 3.12, with GTK and VTE).
- `install.sh` in a throwaway `HOME` on Linux: fresh install, re-run, install over an existing `CLAUDE.md` and
  `settings.json` with foreign hooks, `--force`. Then [`installed-hooks.js`](../vault-app/test/installed-hooks.js), which
  runs every hook command exactly as written into `settings.json` with a made-up prompt and chat: the server started,
  recall and the compaction warning answered, the journal was written, the server stopped after `SessionEnd`.
- `install.ps1` with PowerShell 7 on Linux, in a throwaway `HOME`: completed. The PATH and `VAULT_OWNER` steps write
  the Windows user environment, which PowerShell on Linux doesn't have, so they weren't exercised.
- On every push, GitHub Actions runs the vault-app tests, the installer, `vault issues` / `vault fact ls` and the installed hooks on GitHub-hosted
  Linux, Windows (Server 2025) and macOS machines, and the panel tests plus a one-shot `claude-panel tui` on Linux, Windows and macOS with Python 3.12 and on Linux with
  Python 3.9 ([workflow](../.github/workflows/test.yml)).
- Not verified: a live Claude Code session on Windows or macOS (the hooks firing inside Claude Code), and desktop
  Windows 10/11.

## Limitations

- **Windows and macOS are covered by CI only.** The tests and the installer pass on GitHub-hosted Windows Server and
  macOS machines; nobody has used the workbench with a live Claude Code session there day to day.
- **vault-app speaks Russian**: its UI, CLI messages, recall output, the compaction warning and the headings of the day
  journal are in Russian. The panel follows the system language (English or Russian). English queries work; English
  stemming is minimal. The rules, templates, `CLAUDE.md` and the skills are in English.
- **The panel's desktop window and auditor are Linux/X11/GNOME Terminal only**; elsewhere the panel runs in a terminal,
  without the auditor. It reads Claude Code's undocumented session files, which an update can change.
- **The skills are snapshots of research done in 2026** (platform algorithms, security flags of `claude -p`, browser
  support). Re-check numbers and flags against current sources before relying on them.
- **Recall is lexical** (stems plus a hand-written synonyms file), not semantic. Words from the text of a note and the
  word frequencies are used for Russian and Kazakh only: in notes, Latin letters are too often logins and passwords.
  English notes are found by name, description, facts and synonyms.
- **The compaction warning is an estimate.** It follows the documented rules and your `~/.claude/settings.json`; a window
  set in project settings, or with `claude --autocompact`, isn't visible to a hook.
- **Single-user, local, no authentication.** The server listens on 127.0.0.1 only; any local process can call its API.
  Don't expose the port.
- **The rules come from one person's work.** They are generalized, but a few reflect that person's preferences
  (numbered options, short answers first, a strict learning mode, voice input). Edit or delete what doesn't fit.
- **It depends on Claude Code features**: hooks, `autoMemoryDirectory`, the `MEMORY.md` limits, `~/.claude/rules/`,
  automatic compaction. These were checked against the Claude Code documentation on 2026-11-20, hooks and compaction
  again on 2026-12-25 (Claude Code 2.1.x). The day journal and the compaction warning read chat transcripts, whose
  format is undocumented and can change with an update.

## License

MIT, see [LICENSE](../LICENSE).

**Provenance.** Exported on 2026-12-18 from private working copies; it replaces the earlier `claude-code-kit` and
`claude-panel` exports of 2026-11-20. The memory part and the panel were updated on 2026-12-25. The owner's own notes, facts, personal settings, names of people, clients and
projects, server details, and the rules and skills that only made sense for one client or one machine were removed,
so the public history starts with the export.
