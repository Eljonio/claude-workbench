# panel — the session panel with an auditor

A desktop side panel for people who run several Claude Code sessions at once. It shows every open session with its
subagents, warns about conflicts between sessions, and runs a separate, locked-down Claude Code "auditor" session that
reviews what the others are doing and keeps a log of state-changing facts for the memory in [`../vault`](../vault).

The panel only reads Claude Code's local files, so watching sessions costs no tokens. Only the optional auditor uses
the API.

## Where to look first

| to check | open |
|---|---|
| session discovery from Claude Code's local files, the PID-reuse check, incremental transcript reading | [`claude_panel/collector.py`](claude_panel/collector.py), [`claude_panel/tail.py`](claude_panel/tail.py) |
| the auditor's sandbox: a `PreToolUse` guard with a whitelist of read-only commands | [`claude_panel/guard.py`](claude_panel/guard.py) |
| the auditor's instructions (in Russian) | [`auditor/prompt.md`](auditor/prompt.md) |
| what each session is told about the other sessions on every prompt | [`claude_panel/hookprompt.py`](claude_panel/hookprompt.py) |
| secret scrubbing, the session journal and the fact log | [`claude_panel/journal.py`](claude_panel/journal.py) |
| the window: terminal look, header buttons, auditor switch | [`claude_panel/panel.py`](claude_panel/panel.py) |
| what is tested | [`tests/`](tests) — 45 tests, `python3 -m unittest discover -s tests`; GTK tests skip without GTK/VTE |

## The problem

With five or more terminals running Claude Code, each with its own subagents, it gets hard to keep track:

- which session is waiting for an answer, and which subagent finished twenty minutes ago without anyone reading its
  report;
- two sessions editing the same repository at the same time;
- the same chat open in two terminals, so the answers get mixed up;
- risky steps (`git push`, deploys, `rm -rf`, POST requests to external APIs) taken without the user asking for them;
- results that never make it into long-term memory, because the session was closed or the machine rebooted.

## What it shows

A GTK3 window docked to the right edge of the screen. It stays on top, appears on all workspaces and is hidden from
the taskbar. It looks like a terminal: one monospace font, sessions as lines of text, no cards. Three colours only:
text (brighter or dimmer), orange for what is waiting for you, red for real trouble (a failed subagent, a high-level
remark). Colours and font come from your own system, see [Look from the system](#look-from-the-system).

- **Header**: a count such as "1 busy · 3 waiting for you", and three buttons: pin, collapse into a strip, hide.
- **Sessions**: chat title, status (`busy`, `idle`, `waiting` with the reason — a permission prompt, a question, a
  background shell), how long it has been in that status, the repository it is editing, the last prompt, Claude Code's
  away summary, and its subagents (running, silent, done, failed, killed) with type, model and description.
  Clicking a session focuses its terminal window.
- **Warnings**: one chat open in two terminals; two sessions editing the same repository or file within 20 minutes;
  a subagent that finished more than 10 minutes ago with no reply in the chat since.
- **Auditor block**: an on/off switch (`● on / ○ off`), "check now", restart, show or hide its terminal; under it,
  what the auditor is doing, how many remarks it has, and the remarks themselves (`high`, `warn`, `info`).
- **Auditor terminal**: an embedded VTE terminal running the auditor session. You can type to it directly.

**Pin** (`claude-panel pin | unpin`): maximized windows end at the panel's edge instead of going under it.
**Strip**: the collapse button folds the panel into a 24 px strip with one status dot per session.

### When it appears and goes away

- It **appears** with the first Claude Code terminal (the `SessionStart` hook starts it) and **closes** itself, with the
  auditor, `panel.autoclose_grace_s` (60 s) after the last one ends. Only interactive terminals count: `claude -p`
  called from scripts neither starts the panel nor keeps it open.
- **A new terminal brings back a panel you hid** (`panel.show_on_session_start`, on by default). "New" means the first
  `SessionStart` of a `claude` process: `/clear`, `/resume` and context compaction inside an open terminal don't.
- **Dock icon** (`claude-panel install-dock`, GNOME): adds a "Claude panel" launcher to the favourites. A click runs
  `claude-panel up` — the panel is on screen and expanded whatever state it was in. Right click: hide, check now,
  restart the auditor, pin or unpin. Added because a hidden panel is easy to lose if you forget the shortcut.

## Look from the system

Nothing about colours or fonts is hard-coded: on start the panel builds its look from the system of whoever installed it
(`claude_panel/theme.py`) and repaints itself when that changes. The first source that answers wins:

1. **Your own values in the config**: `panel.bg / fg / accent / danger / font_family / font_size`. Anything set there
   always wins; `"theme": "manual"` skips the system entirely.
2. **The terminal you open Claude Code in** (the SessionStart hook remembers it): background, text, the 16 ANSI colours and
   the font from GNOME Terminal, kitty (with `include`), Alacritty (with `import`), Konsole, Ghostty (theme by light or
   dark), Windows Terminal, iTerm2 and Terminal.app. A terminal with no colours in its config gives its built-in defaults.
3. **The OS theme**: how the GTK theme paints a terminal window (Ubuntu's Yaru gives aubergine `#300A24`), light or dark,
   and the system monospace font (GNOME, KDE, macOS, Windows).
4. Fallbacks: a neutral dark or light background and the Tango palette.

The two signal colours are the panel's own: amber for "waiting for you" and red for trouble. They are fitted to the
background with a check: contrast of at least 3:1, and far enough apart in hue to tell one from the other (where amber is
unreadable, the terminal's yellow is used; red is the candidate furthest from the amber). The font size is 10 pt, not the
terminal's own size: the panel is a dense side column. `claude-panel theme` prints what came from where.

Tested on sample configs of all eight terminals (`tests/test_theme.py`); on a live system only on Ubuntu 24.04 with
GNOME Terminal. The panel window itself still runs only on Linux with X11, see [Limitations](#limitations).

## How it works

```
Claude Code files (read-only)
  ~/.claude/sessions/<pid>.json          ─┐
  ~/.claude/projects/<slug>/<sid>.jsonl  ─┼─► collector ─► board.json ─┬─► GTK panel
  …/<sid>/subagents/agent-*.jsonl        ─┘                            └─► hook-prompt (UserPromptSubmit)

GTK panel ── ticks ──► auditor (sandboxed claude) ──► audit.json ──► panel ──► journal_auto.md
SessionStart / SessionEnd hooks ──► journal_sessions.md, live markers, review queue for the auditor
```

- **Collector** (`collector.py`, `tail.py`): finds live sessions from `~/.claude/sessions/<pid>.json`. It checks that
  the process exists and that `procStart` matches `/proc/<pid>/stat`, so a reused PID is not mistaken for a session.
  On first sight it reads the last 512 KB of the transcript, and after that only new bytes. If the title isn't in the
  tail, it finds it with one `mmap.rfind` pass over the whole file. A subagent counts as done on its final
  `end_turn` reply or a `SubagentHandback`; failed or killed status comes from the parent's `<task-notification>`.
  "Result not accepted" is raised only when there is no reply from Claude in the chat after the subagent's report.
- **Hook** (`hookprompt.py`): on every prompt it prints up to 10 lines about the *other* sessions, the auditor's
  remarks about this session (each shown once and only if less than an hour old), and up to 3 fresh facts that
  haven't been moved into memory yet. It takes about 40 ms and stays silent, with exit code 0, on any error.
- **Session journal** (`journal.py`): one line per session in `journal_sessions.md` — end time, `closed` or `dropped`,
  title, full session id for `claude --resume`, folder, what was left open (an unanswered question, an interrupted
  request, subagents that never reported back), and the last prompt with secrets removed. No LLM, no network.
  "Dropped" means `SessionEnd` fired with a non-normal reason, or the process died without `SessionEnd` at all; a
  live-session marker in `~/.local/state/claude-panel/live/` survives reboots, so such sessions are found later and
  queued for the auditor.
- **Bot sessions** (`claude -p` or the Agent SDK called from scripts) are recognized by Claude Code's `entrypoint`
  (`cli`, `claude-vscode` and `claude-desktop` count as human) and left out of the journal and the audit. A working
  directory under `/tmp` is a fallback signal.
- **Auditor** (`auditor.py`, `auditor/prompt.md`): a separate `claude --name auditor` in the embedded terminal. The
  panel sends it a one-line "tick" every 15 minutes (skipped when nothing changed) and on events (a subagent finished,
  a session closed, a duplicate chat, a repo conflict), batching events for 20 s, and only when the auditor is idle and
  you haven't typed into its terminal for 45 s. A tick points to `delta.txt` with new messages since the last tick
  (8 KB at most, secrets removed) and to digests of dropped sessions. The auditor rewrites `audit.json` with its open
  remarks and new facts; the panel appends the facts to `journal_auto.md` without duplicates. A fact still unchecked
  after 30 minutes goes back to the auditor, which checks whether it reached the notes and raises a remark if not.
- **Auditor sandbox**: user settings are not loaded (`--setting-sources=`). The auditor runs with
  `--tools Read,Grep,Glob,Write,Edit,Bash`, `--strict-mcp-config` and `--permission-mode dontAsk`, plus explicit
  allow and deny rules. A `PreToolUse` guard (`guard.py`) runs before the permission rules: it allows writing only
  `audit.json`, only a whitelist of read-only shell commands (no command substitution, no redirects except to
  `/dev/null`, no `find -exec`, read-only `git` subcommands), and blocks secret paths, network tools and MCP.
- **Secret scrubbing** (`journal.scrub`) runs before any text reaches the journal or the auditor: API tokens, JWTs,
  private keys, `user:pass@` in URLs, `echo … | sudo -S`, passwords, one-time codes and card numbers.

## Requirements

- Linux with an **X11** session. Docking, keep-above and window switching (libwnck) don't work under Wayland.
- `gnome-terminal`, used to find a session's window by its title.
- Python 3 (developed on 3.12) with PyGObject, GTK 3, VTE 2.91 and libwnck 3. On Ubuntu:
  `sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-wnck-3.0`
- Claude Code CLI, by default at `~/.local/bin/claude` (`auditor.claude_bin`).

There are no pip dependencies.

## Install and run

The workbench installer wires it up with `./install.sh --panel`. By hand:

```bash
ln -sf "$PWD/panel/bin/claude-panel" ~/.local/bin/claude-panel
claude-panel open        # start the panel (needs $DISPLAY)
claude-panel board       # text summary of all sessions, no GUI
claude-panel install-dock
```

Hooks in `~/.claude/settings.json` (the installer merges them without touching other settings):

```json
{
  "hooks": {
    "SessionStart":     [{ "hooks": [{ "type": "command", "command": "~/.local/bin/claude-panel hook-start" }] }],
    "SessionEnd":       [{ "hooks": [{ "type": "command", "command": "~/.local/bin/claude-panel hook-stop" }] }],
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "~/.local/bin/claude-panel hook-prompt" }] }]
  }
}
```

Inside the auditor's own session the hooks do nothing.

## Commands

```
claude-panel open | up | close | status
claude-panel collapse | expand | toggle
claude-panel hide | show | toggle-hidden     # remove the window entirely / bring it back; the panel keeps running
claude-panel pin | unpin                     # maximized windows stop at the panel's edge
claude-panel install-dock                    # GNOME launcher with a right-click menu
claude-panel auditor on|off|status           # same as the switch in the panel
claude-panel auditor show|hide               # show or hide the auditor terminal; the auditor keeps working
claude-panel restart-auditor | tick          # restart the auditor / send it a check now
claude-panel board                           # text summary without the GUI
claude-panel theme                           # where the look came from: terminal, OS theme or config.json
claude-panel journal-reap                    # find sessions that died without SessionEnd
claude-panel journal-backfill [YYYY-MM-DD]   # one-off: add past sessions to the journal
claude-panel journal-purge-bots [--archive] [--dry]
claude-panel hook-start | hook-stop | hook-prompt | guard   # used by Claude Code hooks
```

When the auditor is off, its process is stopped, no ticks are sent, no tokens are spent, and no remarks are shown.
The session overview, the hook and the session journal keep working; dropped sessions wait in the queue.

## Configuration

`~/.config/claude-panel/config.json` is merged over the defaults in `claude_panel/config.py`, section by section:

```json
{"panel":   {"width": 480, "refresh_s": 1.5, "autoclose_grace_s": 60, "show_on_session_start": true,
             "theme": "auto", "bg": "", "fg": "", "accent": "", "danger": "",
             "font_family": "", "font_size": 0},
 "board":   {"agents_recent_h": 2, "repo_window_min": 20, "unaccepted_min": 10, "conflict_ignore": []},
 "auditor": {"enabled": true, "window_visible": true, "model": null, "effort": null, "tick_min": 15,
             "event_debounce_s": 20, "cwd": "~", "risky_extra": []},
 "hook":    {"max_lines": 10, "max_chars": 1000, "facts_max": 3, "audit_max_age_min": 60},
 "journal": {"enabled": true, "max_kb": 40, "prompt_chars": 200, "review_kb": 150, "review_per_tick": 3,
             "unsynced_min": 30, "reap_s": 60}}
```

`auditor.risky_extra` adds your own regular expressions for "risky step" detection on top of the built-in ones.

| Variable | Default | Purpose |
|---|---|---|
| `VAULT_DIR` | `~/claude-vault` | notes folder for `project/journal_sessions.md`, `project/journal_auto.md` and the archive |
| `CLAUDE_PANEL_USER` | `Пользователь` | label for the human's messages in digests sent to the auditor |
| `XDG_RUNTIME_DIR`, `XDG_STATE_HOME`, `XDG_CONFIG_HOME` | standard | runtime files, live markers and queue, config |

The journal files are capped at 40 KB each; older lines move to monthly archive files.

## Limitations

- The panel window runs on Linux with X11 and GNOME Terminal only. The look is already read from other terminals and
  from macOS and Windows settings (see "Look from the system"), but there is no window for those systems yet.
- Jumping to a window works by title: Claude Code sets the terminal title to `✳ <chat title>`, and GNOME Terminal
  doesn't expose which window a tab belongs to. A session in an inactive tab can't be found.
- It reads Claude Code's internal, undocumented files (`~/.claude/sessions`, transcript JSONL). A Claude Code update
  can change their format.
- The UI, the hook output, the journal and the auditor prompt are in Russian.
- Auditor sessions are saved like normal chats and show up in `/resume` as "auditor".
