# Phase 2 — The Harvest

Why this phase has rules at all: **a model asked for "the best open-source libraries for X" answers from
memory, and memory lies about numbers and skips the fine print.**

When we audited a component dashboard that had been generated without live verification, every single star
count was wrong — low by up to 2.6× (`langgraph` listed at 15k when it was at 39.6k; `crewAI` at 25k when it
was at 57k; `mcp/servers` had no number at all at 89.5k). Two licences were wrong. One language was wrong. And
one recommendation was a Linux-only kernel sandbox proposed for a macOS desktop app.

The names were good. The metadata around them was fiction, and the fiction all pointed in the same direction:
toward whatever the training data remembered from a year earlier.

So the rule is simple: **you may use your judgement to pick candidates and to rank them; you may not use your
memory for a single number, date, licence or hardware constraint.** Those come from the bundled **Blindspot
Harvester** and **Verifier** scripts, or they are marked *unverified*.

---

## The steps

### 0a. Ask the hunt scope before searching

A blueprint only ever lists what a system needs to **work**. It never lists what stops it looking like a
weekend prototype — and nobody thinks to ask for that layer until they are halfway through building and
writing their own diff viewer from scratch.

Open Phase 2 by confirming the scope:

> **1 — The components.** Only the parts the blueprint says have to be built.
> **2 — Anything that saves work.** Those parts, *plus* the polish and ergonomics layer a blueprint never
> mentions.

Default to **2** if they do not care. When they choose 2, add the relevant entries from this list to the
component list before searching — named by the **job**, never by a library name, because naming a library
narrows the search to its clones:

| Add a card for… | When the project has… | Do not call it |
|---|---|---|
| **Log / terminal / stream output** | background jobs, build output, agent steps, live logs | "xterm" |
| **Diff / patch review** | anything that edits files, proposes changes, or has versions | "monaco" |
| **Command palette & keyboard navigation** | more than a handful of actions a power user repeats | "cmdk" |
| **First-run / onboarding / feature tour** | a non-obvious workflow or a setup sequence | "intro.js" |
| **Empty, loading & error states** | lists that start empty, async work that takes >1s, things that fail | "skeletons" |
| **Toast / notification / status tray** | background events the user needs to hear about without a modal | — |
| **Drag-and-drop / sortable boards** | queues, priorities, kanban, user-ordered lists | "dnd" |
| **Timeline / schedule / roadmap view** | anything with durations, phases, or history over time | "gantt" |
| **Graph / node / relationship view** | dependencies, flows, trees, state machines | "d3" |
| **Settings / keybinding / preferences** | user-configurable behaviour | — |

Skip any row that does not apply. Most projects hit four to six of them, and those cards are almost always
the first ones the user adopts — because adopting one is a single import, not an architecture decision.

### 0b. Ask which sources Blindspot Harvester should scrape

In the same opening step (or immediately after scope), **recommend a tailored source list from the blueprint
and ask the user which sources to include** before scraping begins:

| Source key | Name | What it contributes | Login needed? |
|---|---|---|---|
| `github` | **GitHub** | Open-source repositories & live `README.md` deep-reads | No |
| `huggingface` | **HuggingFace** | Open-weight models, quantizations & model cards | No |
| `arxiv` | **arXiv** | Recent papers, benchmarks, algorithms & linked code | No |
| `hn` | **Hacker News** | Developer experience threads & "why we migrated off X" | No |
| `reddit` | **Reddit** | Practitioner discussions, OS/hardware gotchas & comparisons | Optional (public first; browser login if rate-limited) |
| `web` | **Web / Google** | Engineering blogs, benchmarks & documentation sites | Optional (browser for JS/heavy pages) |
| `x` | **X (Twitter)** | Real-time releases, author threads & live field feedback | **Yes — login before harvest** |

Users can also add custom sources (e.g., LinkedIn, Substack, private docs). Recommend the relevant subset
rather than dumping an empty checklist — for example, for a local AI/audio app: `github, huggingface, arxiv,
hn, reddit` (no login) plus optionally `x` (quick browser login).

### 0c. Pre-harvest login check (BEFORE scraping starts)

Whenever the user selects **any** source that requires login (`x`, or a custom auth-gated source, or `reddit`
if public JSON is rate-limited), handle sign-in **before** running the harvest:

```bash
python3 scripts/blindspot_harvester.py --auth-check github huggingface arxiv hn reddit x
```

`--auth-check` inspects `~/.blindspot/sessions/<source>.json` (strictly outside any git repo) and exits `3`
if any selected source needs login.

If a source reports `action_needed: "login_before_harvest"` (or if an existing saved session redirects to a
login page):

1. **Tell the user clearly before starting the harvest:** name which source(s) need sign-in and explain that
   you will open the **Blindspot Harvester browser** so they can log in directly (including any 2FA or
   verification challenge).
2. **Open a visible Blindspot Harvester browser window** to the source's `login_url`:
   - **If your agent exposes Blindspot Harvester browser tools:** call `browser_open(headless=False)` →
     `browser_fetch(login_url)` → ask the user to finish signing in and reply *"done"* → call
     `browser_save_state(path="~/.blindspot/sessions/<source>.json")` (ensuring the parent directory exists
     and permissions are private, `chmod 600`) → close the login browser session.
   - **If running from the terminal CLI:** run `python3 scripts/blindspot_harvester.py --login <source>`,
     which opens the visible Blindspot Harvester browser, waits for the user to finish logging in and press
     Enter, and saves the Playwright-compatible session JSON to `~/.blindspot/sessions/<source>.json` with
     `chmod 600`.
3. **Verify the session is saved**, then proceed to the harvest.
4. **Hard safety rules:**
   - Never ask the user for plaintext passwords in chat.
   - Never commit session files to any repository — they always live under `~/.blindspot/sessions/`.
   - Never attempt to solve or bypass CAPTCHAs or anti-bot gates automatically; let the user complete them
     directly in the visible browser window.

### 1. Derive the component list from the blueprint

Walk the blueprint and list every distinct piece that either needs a library, a service, a model, or a
build-vs-buy call — plus the scope-2 rows if chosen. Name each by **what it does in the system** ("Speech
input", "Local database", "Background job runner"), not by a product name. Naming the slot after a product
biases the search toward that product before you start.

Show the list to the user in a few lines before running a long harvest if there is any doubt about whether
something is in scope.

### 2. Multi-source discovery (`blindspot_harvester.py` + browser sessions)

Run **Blindspot Harvester** across the user's selected sources for each component query (combining the job
with hard constraints like OS, language, or local-only):

```bash
python3 scripts/blindspot_harvester.py \
  --discover "durable task queue rust embedded" \
  --sources github,huggingface,arxiv,hn,reddit,web,x > discovery.json
```

For logged-in or JS-heavy sources (such as `x`, or specific benchmark/article pages on `web` / `reddit`):

- Load `~/.blindspot/sessions/<source>.json` into a **Blindspot Harvester browser** session (`browser_open` →
  `browser_load_state` → `browser_fetch` / `browser_extract`) and close the session when done.
- You can also deep-read individual blog posts or benchmark URLs via:
  ```bash
  python3 scripts/blindspot_harvester.py --url "https://example.com/benchmark-post" > pages.json
  ```

Look for two outputs from every query:

1. **Adoptable repo candidates** (`all_discovered_repos` / `candidates`) — collect **at least three or four
   candidates per component**, because one or two usually turn out archived, wrong-platform, or poorly
   licensed. Notice that `blindspot_harvester.py` automatically extracts `owner/repo` links mentioned inside
   arXiv abstracts, Hacker News posts, Reddit threads, web results, and X posts so hidden gems get verified
   too.
2. **Field signals** — real practitioner warnings, production regressions, hardware/OS gotchas, and benchmark
   comparisons from Reddit, X, Hacker News, arXiv, and engineering write-ups.

### 3. Deep-read READMEs (`blindspot_harvester.py`) & verify metadata (`verify_repos.py`)

Before judging architecture fit, run **both** bundled scripts on every discovered GitHub/HuggingFace slug:

```bash
# Step 3a: Deep-read READMEs & model cards for install commands, VRAM/hardware specs, benchmarks & caveats
python3 scripts/blindspot_harvester.py owner/repo another/repo > dossier.json

# Step 3b: Verify live GitHub API metadata (stars, pushed_at, license, archived, silent renames)
python3 scripts/verify_repos.py --strict owner/repo another/repo > verified.json
```

`blindspot_harvester.py` fetches each candidate's `README.md` (across GitHub and HuggingFace) and extracts
`install_commands`, `hardware_and_vram_notes`, `benchmark_and_perf_notes`, and `platform_and_license_caveats`.

`verify_repos.py` returns per repo: `stars`, `pushed_at`, `days_since_push`, `license`, `language`, `archived`,
`open_issues`, `description`, `html_url`, and `verified`. It uses the `gh` CLI when present and falls back to
the public API.

Rules that follow from the output:

- **`"verified": false`** — the repo 404'd, moved, or the API was unreachable. Check whether the slug was
  wrong (organizations rename things; `verify_repos.py` follows GitHub redirects automatically and updates the
  `repo` field when a repo has moved). If it truly cannot be reached, either drop it or label it
  `UNVERIFIED` in bold. Never fill the numbers in yourself.
- **`"archived": true`** — cannot be #1. May still be worth mentioning as prior art if nothing else exists,
  marked clearly as archived.
- **`days_since_push > 365`** — flag as *stale*; `> 180` — flag as *slowing*. Neither disqualifies a small,
  finished library with zero open bugs, and both matter a lot for an SDK that tracks a moving API.
- **`license` is `NOASSERTION`, `None`, or `AGPL-*`** — call it out explicitly in the fit note. Never
  silently recommend a repo with no licence or a copyleft licence into a proprietary build.

### 4. Check architecture fit — separate Adopt, Consult, Field Signals, and Reject

First, check each candidate against every hard constraint in the blueprint using `dossier.json`,
`verified.json`, and your harvested field signals (target OS, local vs. cloud, VRAM/memory ceiling, language,
licence). If it fails one, it cannot be **adopted** — you cannot `import` it or run it as a dependency.

Then, before writing anything off, ask: **what do we actually need from this project or paper?**

A candidate can fail as a *dependency* and still be the most useful thing in the list. An AGPL product cannot
be embedded — and its architecture, state machine, issue tracker, and changelog are free to read. An arXiv
paper cannot be `pip install`ed — and its algorithm or benchmark table may save weeks of blind tuning.

Place every finding into the right lane of `harvest.json`:

| Lane | When | Where it goes in the dashboard |
|---|---|---|
| **Adopt (`ranked`)** | Licence, platform, hardware and maintenance all allow direct use | Numbered `1st`, `2nd`, `3rd` list |
| **Consult (`consult`)** | Cannot be adopted (AGPL, archived, commercial, or an arXiv paper), *and* has something specific worth learning | **Cannot adopt, worth reading** block |
| **Field signals (`signals`)** | Real-world thread, benchmark, or post from Reddit, X, HN, arXiv, or the web that validates or warns about candidates | **Field signals** block on that component card |
| **Reject (`excluded`)** | Solves the wrong problem, or has nothing worth taking | **Excluded** line at the foot of the card |

**Reject should be the small category.** Most things that "don't fit" are consults, not rejects.

### 4a. What "consult" is allowed to mean

The line that matters, and it is not a technicality: **copyright protects expression, not ideas.** Reading a
public repository or research paper to understand how a problem was solved is ordinary engineering. Copying
its code into a project whose licence cannot carry it is not.

Where to take from, in order of safety:

1. **Documentation, README, papers (arXiv), architecture notes, ADRs.** Written to be read and explain the
   thinking directly.
2. **The issue tracker.** The single most undervalued source in open source — it is a list of everything that
   went wrong in production, written by the people it happened to.
3. **Changelogs and release notes.** What they had to fix, and in what order they discovered it.
4. **Public API shape and protocol.** Interfaces and protocols are not creative expression in the way an
   implementation is, and matching one is often the point.
5. **The source itself** — last, and with care. Read it to understand the algorithm or the state transitions,
   then close the file and write your own in your own structure. Never copy-paste and rename variables;
   that is a derivative work regardless of how much you edit it afterwards.

A consult note is only useful if it is **specific about what to extract**. Compare:

- **Useless:** *"Plane (AGPL) — cannot use because of licence, but worth looking at for inspiration."*
- **Useful:** *"Plane (AGPL-3.0 — cannot embed) → read for its cycles/modules data model and how it separates
  triage state from workflow state; that is the exact seam your blueprint left open in Q14. Look at the
  product docs and the issue tracker under label `cycles`, not the source."*

Every entry in `consult` must name **why it cannot be adopted** and **the specific thing to take from it**.
For non-GitHub references (such as arXiv papers), use `{"title": "...", "source": "arXiv", "url": "https://...", "why_not": "...", "take": "..."}`.

### 5. Rank — at least three deep per component, and keep the reasoning

For every component, produce a **numbered list (`1st`, `2nd`, `3rd`, …)** of the adoptable candidates —
minimum three wherever three exist — plus `consult`, `signals`, and `excluded`.

Every ranked entry carries:

- **`why`** — why it sits at this position. For #1, why it beat #2. For #2 and #3, **what kept it below #1**
  — the specific trade-off, not a vague "slightly less mature".
- **`promote`** *(for #2 and below)* — the condition under which this entry *should* become #1.
- **`fit`** — how it fits the blueprint's target stack, informed by `dossier.json` and `signals`.

When the harvest is re-run later and a better candidate appears, it takes #1 and the previous #1 becomes #2
with a note saying what overtook it. **Nothing is ever deleted from a card** — a candidate that was
investigated and rejected stays in `excluded` with its one-line reason, so nobody wastes an hour
re-evaluating it in six months.

### 6. Build the dashboard

Write `harvest.json` with `sources_used`, your rankings, consult notes, field signals, and reasoning, then run:

```bash
python3 scripts/build_dashboard.py harvest.json verified.json <slug>-harvest.html
```

The script merges the verified numbers from `verified.json` into `assets/dashboard_template.html` and checks
the rules: it refuses to mark a repo as verified if it wasn't in `verified.json`, strips non-`http(s)` links
for safety, and prints a warning on stderr for any component with fewer than three ranked candidates.

### 7. Summarise in the conversation — then offer Phase 3

Alongside `<slug>-harvest.html`, give a short summary in the conversation:

- the sources harvested (and any skipped/auth-blocked source)
- the #1 pick per component in a compact table
- key field signals from Reddit / X / HN / arXiv that changed a ranking or exposed a caveat
- any component where fewer than three viable candidates exist (a genuine gap — it means they may have to
  build it themselves)
- any candidate that could not be verified
- anything excluded for a reason they might disagree with, so they can overrule it

Keep it to a screen — the dashboard holds the detail. Then **offer Phase 3 (`references/plan.md`)**: ask if,
after reviewing the dashboard, they want to lock their choices and split the build into phases and atomic
tasks.
