# claude-workbench

[![tests](https://github.com/Eljonio/claude-workbench/actions/workflows/test.yml/badge.svg)](https://github.com/Eljonio/claude-workbench/actions/workflows/test.yml)

My daily setup for Claude Code, packed so that another person can install it with one script. It gives the agent a
memory that survives between sessions, working rules with the reason behind each one, and a panel that shows all open
sessions on one screen.

## The problem

I run several Claude Code sessions at once. The same things kept going wrong:

- the agent forgot what we had decided the day before;
- it repeated an old status as if it were still true;
- a long chat was compacted, and a decision made in it was gone;
- it said "done" without checking the result where the user sees it;
- two sessions edited the same files and did not know about each other.

## How it works

```
      your prompt
           |
           v
     recall hook  <------  facts and notes in ~/claude-vault
           |                (Markdown files, local git)
           | adds up to 1 KB           ^
           v                           |  vault fact set
   Claude Code session  ---------------+
           |
           | session files, read only
           v
   panel: all sessions, conflicts between them, auditor
```

| part | what it does |
|---|---|
| [`vault-app/`](vault-app) | Memory. Notes in Markdown, and facts that have a state, a source and a history. A hook adds the matching ones to every prompt and names the skill to open first. Other hooks warn before a long chat is compacted and keep a journal of the day. Runs locally, without network calls and without an LLM. Node.js. |
| [`panel/`](panel) | All open sessions and their subagents on one screen. Warns when two sessions edit the same repository. On Linux with X11 it also runs an auditor: a second Claude Code session that reviews the others, with a hook that limits what it can run. Python. |
| [`rules/`](rules) | 70 working rules. Each one has the real mistake that caused it and the steps that prevent it. |
| [`claude/skills/`](claude/skills) | 8 guides the agent opens when a task needs them: server security, CRM screens, field networks and others. |

## Try it in a minute

You need Node.js 20 or newer and git. The second line opens a shell with a temporary home folder, so your own
`~/.claude` stays untouched.

```bash
git clone https://github.com/Eljonio/claude-workbench && cd claude-workbench
HOME=$(mktemp -d) VAULT_PORT=4177 bash
./install.sh
export PATH="$HOME/.local/bin:$PATH"
vault fact set api_deploy title='API in production' status='1.4.2 is live since Tuesday' state=done src='curl /api/version'
vault-recall "did we deploy the api?"
vaultctl kill      # stops the memory server
exit
```

`vault-recall` finds the fact by the words of the question and prints it together with its source. In a real session a
hook does this for every prompt.

To install it for real, run `./install.sh` in your normal shell (`./install.sh --panel` adds the panel). On Windows:
`powershell -ExecutionPolicy Bypass -File install.ps1`. An existing `CLAUDE.md`, memory folder or skill is not
overwritten, and `settings.json` gets a backup copy.

The day journal keeps your requests and Claude's answers, shortened and with passwords masked, in the memory folder on
your machine. If you don't want it, remove the `Stop` hook from `settings.json`.

## How it is tested

- 232 automated tests: 89 for the memory (`npm test` in `vault-app/`) and 143 for the panel
  (`python3 -m unittest discover -s tests` in `panel/`).
- GitHub Actions runs them, the installer and the installed hooks on Linux, Windows and macOS on every push.
- I use it on Linux every day. A live Claude Code session on Windows or macOS has not been tested.

## Limits

- The messages, the web page and the journal headings of the memory tool are in Russian. The panel speaks English and
  Russian.
- The panel, the journal and the compaction warning read session files that Claude Code does not document, so an update
  can break them.
- The panel window and the auditor work only on Linux with X11. The terminal version works everywhere.
- One user, one machine, no login. The memory server listens on 127.0.0.1 only.

[`docs/DETAILS.md`](docs/DETAILS.md) has the rest: hooks, memory layout, what the installer changes, how to remove it.

MIT license.
