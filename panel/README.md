# panel — the session panel with an auditor

A side panel for people who run several Claude Code sessions at once. It shows every open session with its
subagents, warns about conflicts between sessions, and runs a separate, locked-down Claude Code "auditor" session that
reviews what the others are doing and keeps a log of state-changing facts for the memory in [`../vault`](../vault).

On Linux with X11 it is a window docked to the edge of the screen. Everywhere else (Wayland, macOS, Windows) the same
view runs inside your terminal: `claude-panel tui`. The interface is in English or Russian and follows the system
language.

The panel only reads Claude Code's local files, so watching sessions costs no tokens. Only the optional auditor uses
the API.

## Where to look first

| to check | open |
|---|---|
| session discovery from Claude Code's local files, the PID-reuse check, incremental transcript reading | [`claude_panel/collector.py`](claude_panel/collector.py), [`claude_panel/tail.py`](claude_panel/tail.py) |
| the auditor's sandbox: a `PreToolUse` guard with a whitelist of read-only commands | [`claude_panel/guard.py`](claude_panel/guard.py) |
| the auditor's instructions, in English and Russian | [`auditor/prompt.en.md`](auditor/prompt.en.md), [`auditor/prompt.md`](auditor/prompt.md) |
| what each session is told about the other sessions on every prompt | [`claude_panel/hookprompt.py`](claude_panel/hookprompt.py) |
| secret scrubbing, the session journal and the fact log | [`claude_panel/journal.py`](claude_panel/journal.py) |
| the window: terminal look, header buttons, auditor switch | [`claude_panel/panel.py`](claude_panel/panel.py) |
| what is tested | [`tests/`](tests): 143 tests, `python3 -m unittest discover -s tests`; GTK tests skip without GTK/VTE |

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

## The panel in a terminal

`claude-panel tui` draws the same panel inside the terminal you already have open: sessions, subagents, warnings and
the auditor's remarks. It needs only Python's standard library, so it runs where the window can't: Linux with Wayland,
macOS, Windows, a remote machine over ssh.

- **Colours**: it sets none of its own. Text and background are the terminal's defaults, "waiting for you" is the
  terminal's yellow, trouble is its red, so the panel matches your theme without any settings. `NO_COLOR` turns the
  colours off.
- **Keys**: `q` quit, `r` refresh now, `↑` `↓` or `j` `k` scroll, `PgUp` `PgDn`, `Home` `End`.
- **One frame**: `claude-panel tui --once` prints the panel once and exits; the same happens when the output is piped.
- **Hooks keep working**: when no panel window is running, the terminal panel keeps `board.json` fresh, so the
  `hook-prompt` hook still tells each session what the others are doing.
- **Text from sessions is sanitised**: chat titles and prompts are printed without control characters, so a session
  can't send escape sequences to your terminal through the panel.
- **The auditor lives in the window.** The terminal panel shows its remarks while the window is running; it doesn't
  start an auditor of its own yet.

## Language

English or Russian. The order: `CLAUDE_PANEL_LANG=ru|en`, then `"lang"` in the `panel` section of `config.json`
(`"auto"`, `"ru"`, `"en"`), then the system language (a Russian locale gives Russian, anything else English).
A running window picks up a new language after a restart.

The language covers the window, the terminal panel, CLI messages, the text the hook gives to other sessions, the
ticks sent to the auditor and the auditor's prompt ([`auditor/prompt.md`](auditor/prompt.md) in Russian,
[`auditor/prompt.en.md`](auditor/prompt.en.md) in English, so its remarks and facts come in the same language), and
the headers of newly created journal notes. Journal notes that already exist keep their language.

The strings in the code are Russian; the English ones are in [`claude_panel/i18n.py`](claude_panel/i18n.py). A test
fails if a string has no translation or loses a placeholder.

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
- **Session journal** (`journal.py`): one line per session in `journal_sessions.md`: end time, `closed`, `window closed` or `interrupted`,
  title, full session id for `claude --resume`, folder, what was left open (an unanswered question, an interrupted
  request, subagents that never reported back), and the last prompt with secrets removed. No LLM, no network.
  "Window closed" means the terminal window was closed, "interrupted" that the process died without `SessionEnd` (a
  reboot, `kill`). A live-session marker in `~/.local/state/claude-panel/live/` survives reboots, so interrupted sessions
  are found later. Both kinds are queued for the auditor.
- **Bot sessions** (`claude -p` or the Agent SDK called from scripts) are recognized by Claude Code's `entrypoint`
  (`cli`, `claude-vscode` and `claude-desktop` count as human) and left out of the journal and the audit. A working
  directory under `/tmp` is a fallback signal.
- **Auditor** (`auditor.py`, `auditor/prompt.md`): a separate `claude --name auditor` in the embedded terminal. The
  panel sends it a one-line "tick" every 15 minutes (skipped when nothing changed) and on events (a subagent finished,
  a session closed, a duplicate chat, a repo conflict), batching events for 20 s, and only when the auditor is idle and
  you haven't typed into its terminal for 45 s. A tick points to `delta.txt` with new messages since the last tick
  (8 KB at most, secrets removed) and to digests of sessions that were interrupted or whose window was closed. The auditor rewrites `audit.json` with its open
  remarks and new facts; the panel appends the facts to `journal_auto.md` without duplicates. A fact still unchecked
  after 30 minutes goes back to the auditor, which checks whether it reached the notes and raises a remark if not.
  Every check reads the auditor's whole context again, so once it grows past 100K tokens (`ctx_max_k`) the panel starts a
  fresh auditor before the next check; its state lives in `audit.json` and the journals, not in the chat. A remark whose
  text changed only in the time ("waiting 26 min" → "33 min") is the same remark and isn't shown twice.
- **The auditor didn't start**: if its process runs but no Claude Code session appears within three minutes, it is
  usually stuck on a question in its terminal. The panel says so and sends one desktop notification.
- **Auditor sandbox**: user settings are not loaded (`--setting-sources=`). The auditor runs with
  `--tools Read,Grep,Glob,Write,Edit,Bash`, `--strict-mcp-config` and `--permission-mode dontAsk`, plus explicit
  allow and deny rules. A `PreToolUse` guard (`guard.py`) runs before the permission rules: it allows writing only
  `audit.json`, only a whitelist of read-only shell commands (no variables or command substitution, no redirects except to
  `/dev/null`, no `find -exec`, no options that write a file or start a program, only listing `git` subcommands), and
  blocks secret paths, network tools and MCP. When it can't tell what the shell would do, it refuses.
- **Secret scrubbing** (`journal.scrub`) runs before any text reaches the window, the auditor, other sessions, the journal
  or the log: API tokens, JWTs,
  private keys, `user:pass@` in URLs, `echo … | sudo -S`, passwords, one-time codes and card numbers.

## Requirements

For the panel in a terminal (`claude-panel tui`, `board`, the hooks):

- Python 3.9 or newer (3.11 or newer to read an Alacritty theme, which is TOML). No other dependencies.
- Any terminal that understands ANSI escape sequences: every Linux and macOS terminal, Windows Terminal, the Windows
  10+ console.

For the desktop window with the auditor, additionally:

- Linux with an **X11** session. Docking, keep-above and window switching (libwnck) don't work under Wayland.
- `gnome-terminal`, used to find a session's window by its title.
- PyGObject, GTK 3, VTE 2.91 and libwnck 3. On Ubuntu:
  `sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-wnck-3.0`
- Claude Code CLI, by default at `~/.local/bin/claude` (`auditor.claude_bin`).
- Optional: `notify-send` (package `libnotify-bin`) for the notification that the auditor didn't start.

There are no pip dependencies.

## Install and run

The workbench installer wires it up with `./install.sh --panel`. By hand:

```bash
ln -sf "$PWD/panel/bin/claude-panel" ~/.local/bin/claude-panel
claude-panel tui         # the panel in this terminal (any OS)
claude-panel open        # the desktop window (Linux, X11)
claude-panel board       # text summary of all sessions, no GUI
claude-panel install-dock
```

On Windows there is a wrapper next to the other workbench commands: `claude-panel.cmd tui` (it runs
`python panel\bin\claude-panel`). The installer doesn't add the panel's hooks on Windows; the terminal panel reads the
sessions by itself and doesn't need them.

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
claude-panel tui [--once]                    # the panel in the terminal; --once prints one frame
claude-panel board                           # text summary without the GUI
claude-panel theme                           # where the look came from: terminal, OS theme or config.json
claude-panel journal-reap                    # find sessions that died without SessionEnd
claude-panel journal-backfill [YYYY-MM-DD]   # one-off: add past sessions to the journal
claude-panel journal-purge-bots [--archive] [--dry]
claude-panel hook-start | hook-stop | hook-prompt | guard   # used by Claude Code hooks
```

When the auditor is off, its process is stopped, no ticks are sent, no tokens are spent, and no remarks are shown.
The session overview, the hook and the session journal keep working; interrupted sessions wait in the queue.

## Configuration

`~/.config/claude-panel/config.json` is merged over the defaults in `claude_panel/config.py`, section by section:

```json
{"panel":   {"width": 480, "refresh_s": 1.5, "autoclose_grace_s": 60, "show_on_session_start": true,
             "theme": "auto", "bg": "", "fg": "", "accent": "", "danger": "",
             "font_family": "", "font_size": 0, "lang": "auto", "user_label": ""},
 "board":   {"agents_recent_h": 2, "repo_window_min": 20, "unaccepted_min": 10, "conflict_ignore": []},
 "auditor": {"enabled": true, "window_visible": true, "model": null, "effort": null, "tick_min": 15,
             "event_debounce_s": 20, "start_timeout_s": 180, "ctx_max_k": 100, "cwd": "~", "risky_extra": []},
 "hook":    {"max_lines": 10, "max_chars": 1000, "facts_max": 3, "audit_max_age_min": 60},
 "journal": {"enabled": true, "max_kb": 40, "prompt_chars": 200, "review_kb": 150, "review_per_tick": 3,
             "unsynced_min": 30, "reap_s": 60}}
```

`auditor.risky_extra` adds your own regular expressions for "risky step" detection on top of the built-in ones.

| Variable | Default | Purpose |
|---|---|---|
| `VAULT_DIR` | `~/claude-vault` | notes folder for `project/journal_sessions.md`, `project/journal_auto.md` and the archive |
| `CLAUDE_PANEL_LANG` | system language | `ru` or `en`; overrides `panel.lang` |
| `CLAUDE_PANEL_USER` | `User` / `Пользователь` | label for the human's messages in digests sent to the auditor; `panel.user_label` does the same |
| `XDG_RUNTIME_DIR`, `XDG_STATE_HOME`, `XDG_CONFIG_HOME` | standard | runtime files; live markers, queue and `panel.log` (readable only by you, 1 MB, one old copy); config |

Where the files live on other systems: on macOS the config and state stay in `~/.config` and `~/.local/state`, the
runtime files go to `$TMPDIR/claude-panel`; on Windows the config is in `%APPDATA%\claude-panel`, everything else in
`%LOCALAPPDATA%\claude-panel`.

The journal files are capped at 40 KB each; older lines move to monthly archive files.

## Limitations

- The desktop window runs on Linux with X11 and GNOME Terminal only; on Wayland, macOS and Windows the panel runs in
  a terminal (`claude-panel tui`). The auditor lives in the window, so those systems have no auditor yet.
- The terminal panel on macOS and Windows is covered by CI (the tests and a one-shot run on GitHub-hosted machines);
  nobody has used it there day to day. On Windows a session's parent process, start time and tty aren't read, and
  the hooks aren't installed.
- Jumping to a window works by title: Claude Code sets the terminal title to `✳ <chat title>`, and GNOME Terminal
  doesn't expose which window a tab belongs to. A session in an inactive tab can't be found.
- It reads Claude Code's internal, undocumented files (`~/.claude/sessions`, transcript JSONL). A Claude Code update
  can change their format.
- English is a translation of the Russian strings, and the comments in the code are in Russian.
- Auditor sessions are saved like normal chats and show up in `/resume` as "auditor".
