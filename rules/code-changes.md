# Code changes

Small habits for editing code that came out of repeated cleanup work. See also
[scope-and-decisions.md](scope-and-decisions.md#6-before-editing-check-that-it-isnt-already-done-and-that-the-file-isnt-generated)
(check that it isn't already done, edit the source and not the build output) and
[verification.md](verification.md#10-bump-the-version-on-every-commit-so-you-can-see-what-is-deployed) (version bump).

---

### 1. Don't hardcode values that can change

**Rule.** URLs, hosts, IDs, names, counts and paths go into environment variables, parameters or config, or are
looked up at run time.

**Why.** The user noticed a pattern: the agent kept hardcoding URLs, IPs, IDs and names, and each one had to be fixed
later by hand.

**How to apply.** For every literal, ask "can this change?". If yes, move it out.

### 2. Delete dead code as you go, and check endpoints against the backend

**Rule.** When rewriting a component, remove imports, files and branches that are no longer used, in the same change.
When a frontend calls an endpoint, find that route in the backend.

**Why.** The user asked for this explicitly during a frontend rewrite: leftovers ("styles copy.css", "*.backup",
unused imports) slow the build and clutter the tooling, and a frontend URL copied from memory that doesn't match the
backend breaks production.

**How to apply.**
- After editing a file, check its imports. If you removed the last user of a file, `grep` for other importers and
  delete it.
- For every new or changed `fetch('/path')`, grep the backend for the route.
- If unsure whether something is used, ask instead of assuming.

### 3. Work through the backend, not through the interface

**Rule.** Any task "do or read something in a program or on a site" is first solved through its backend, in this
order: (1) the service's official API or CLI; (2) your own backend directly; (3) the API that the site's own interface
calls, sent from the user's logged-in browser tab (watch the page's requests, then send the same request with that
session; cookies and tokens are attached by the browser and never copied out); (4) only then clicks, keys and
screenshots.

**Why.** An interface is a wrapper for people who don't write code. The agent kept clicking through pages by
screenshot, which is slow and breaks on every layout change. The user: "the backend is the main part of the app; send
requests to it and don't waste time on what people built for themselves".

**How to apply.** Before clicking, check options 1–3. If a service may ban or limit automated use, say so as a fact
with the source, and let the user decide.

### 4. Choose the language by the task, not by taste

**Rule.** Web backends, bots, CRM and sites: JavaScript or TypeScript (Node). ML, audio, data, backtests, scraping,
one-off automation: Python. Glue of 5–30 lines: Bash (longer or with logic: Python). Go or Rust only with a measured
reason (latency, concurrency, a single static binary, memory safety). Microcontrollers and machine tools: C or C++
(MicroPython for prototypes).

**Why.** In the systems this was learned on, response time was dominated by seconds of waiting for an LLM and
third-party APIs; the language added milliseconds. Rewriting a working Node service in a "faster" language would have
cost months with no benefit to users. The agent also writes Python and JS/TS most reliably.

**How to apply.** New code follows the table. Rewrite working code in another language only after a measurement shows
that the language is the bottleneck.
