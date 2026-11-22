<div align="center">

<img src="assets/logo.png" width="92" alt="">

# Blindspot

**An AI skill that turns an idea — or a half-planned project — into something you can actually build.**

Named for what it hunts: the two things nobody can self-report — what you assumed was too obvious to say,
and what you never thought of at all.

One question at a time, until the unknowns run out. Then real components and field signals, deep-read and verified across the sources you choose — and optionally split straight into phased build plans and atomic tasks.

[Install](#install) · [How it works](#how-it-works) · [The method](#the-method) · [Depth levels](#three-depths-chosen-up-front) · [Hunt scope & sources](#two-scopes-and-your-sources-asked-before-searching) · [Blindspot Harvester](#the-blindspot-harvester--multi-source-discovery-login-sessions--deep-reads) · [Phase 3 build plan](#phase-3--from-harvest-dashboard-to-phased-build-plan) · [With Night Watch](#pairs-with-night-watch) · [Examples](examples/)

</div>

---

## The problem

You arrive with one sentence: *"an app that helps dog walkers find clients."*

A plan written straight from that sentence is fiction. Every decision that matters — who signs in, what
happens offline, who pays, what "done" means — gets made by whoever writes the plan, not by the person who
has to live with it. Ask a model to spec it and you get a confident document full of choices you never made.

The other version of the same problem: **a project already underway** that was never planned properly. Code,
momentum, and a growing sense that something is missing. By the time anyone notices, the gaps are
load-bearing.

This skill handles both — across any AI coding agent or assistant.

## How it works

Two core phases — plus an opt-in third phase once you have seen the harvest dashboard. Each phase opens by
confirming what matters up front before doing heavy work.

| | **Phase 1 — the interview** | **Phase 2 — the harvest** | **Phase 3 — the build plan *(opt-in)*** |
|:--|:--|:--|:--|
| **What happens** | one question per message until the unknowns stop appearing | **Blindspot Harvester** scrapes your chosen sources (handling browser login first when needed), deep-reads READMEs, and verifies live GitHub metadata | locks your dashboard picks, routes remaining open questions to spikes, and splits the build into phases & atomic tasks |
| **Asks first** | [which depth](#three-depths-chosen-up-front) — beginner, moderate, pro | [which scope & sources](#two-scopes-and-your-sources-asked-before-searching) — plus pre-harvest browser login if a source requires it | whether to lock `#1` picks (or swap `#2`/`#3`) and generate a phased plan |
| **Bundled engines** | quadrant & collision tracker | `blindspot_harvester.py` + `verify_repos.py` + `build_dashboard.py` | `references/plan.md` phase & Done-Gate template |
| **You get** | `<slug>-blueprint.md` | `<slug>-harvest.html` | `<slug>-plan.md` *(+ optional `<slug>-tasks.json`)* |

**Phase 1** is one question per message — not a form, not a batch of five. People answer forms shallowly, and
shallow answers are exactly the ones that produce a wrong build. Every answer is written to disk as it
arrives, because a long interview outlives the context window.

**Phase 2** asks which sources to search (GitHub, HuggingFace, arXiv, Hacker News, Reddit, Web/Google, X, or
custom sites), guides you through signing in with the **Blindspot Harvester browser** first if any selected
source requires login, **deep-reads READMEs and model cards for hardware, benchmark and platform constraints**,
and **verifies** live GitHub metadata before recommending anything.

**Phase 3 (opt-in)** picks up right after you review `<slug>-harvest.html`: once you confirm your component
picks, Blindspot turns your settled decisions and verified stack into dependency-ordered phases and atomic,
gateable tasks.

```
One sentence (or existing repo)
  │
  ├─ Checkpoint 1 ──► Choose interview depth (1 Beginner · 2 Moderate · 3 Pro)
  ▼
Phase 1: Interview ──► Q10/Q20/Q30 progress tables & spawn rate ──► <slug>-blueprint.md
  │
  ├─ Checkpoint 2 ──► Choose hunt scope (Components vs. Anything that saves work)
  ├─ Checkpoint 3 ──► Pick harvest sources (GitHub, HF, arXiv, HN, Reddit, Web, X…)
  ├─ Checkpoint 4 ──► Pre-harvest browser login for any auth-gated source (saved locally)
  ▼
Phase 2: Harvest ───► Blindspot Harvester + verify_repos.py ──────► <slug>-harvest.html
  │
  ├─ Checkpoint 5 ──► Review dashboard, lock/swap picks & opt into Phase 3
  ▼
Phase 3: Build Plan ─► Spikes for open questions + phased tasks ──► <slug>-plan.md (+ tasks.json)
```

![The generated component dashboard: ranked candidates per component, each with verified stars, freshness, licence, and the reason it sits at that position](assets/dashboard-example.png)

## The method

Built on Thariq's four-quadrant framing of unknowns. The useful part is that **each quadrant is found by a
different move** — knowing which move produces which quadrant is the whole technique.

| | You can state it | You cannot state it |
|:--|:--|:--|
| **You know it** | **known known** — direct questions | **unknown known** — you explain something you assumed was obvious |
| **You don't** | **known unknown** — your own deferrals | **unknown unknown** — collisions between your answers |

The bottom-right box is the one worth paying for, and **open questions never produce it.** You cannot ask
someone "what haven't you thought of?" It appears when two things you already said are placed side by side
and cannot both be true:

> Two of your answers pull against each other. You want it to work with no internet, and you want reminders
> on your phone. Push notifications need a network. Which gives?

In the interview this skill was built from, *every single* unknown-unknown came from a collision like that,
and none came from an open question. So the skill hunts collisions first and falls back to open questions
only when it cannot find one.

A collision is never a gotcha. Presented as a fork with real consequences on both sides, people usually
produce a third option better than either — which is the point.

### Two ways in

**From nothing.** One sentence and an intention.

**From a project already underway.** The skill reads what exists first — README, plan docs, issues, layout,
recent commits — and fills the blueprint from those artefacts, marking each entry **"from your docs"** rather
than **"from you"**. That distinction earns its keep immediately: a decision written in a document nobody has
revisited in six months is not the same as one you just confirmed, and the gap between them is often the
thing you came to find. Then it opens with a contradiction between two decisions made months apart — because
nobody sees those from the inside.

Expect that version to run *longer* than starting from scratch. An existing project brings its own
contradictions with it.

### Three depths, chosen up front

Asked in the first message, because getting it wrong wastes the interview: a beginner asked about durability
guarantees goes quiet, and an expert asked "phone or computer?" stops answering properly.

| | **1 — Absolute beginner** | **2 — Moderate** | **3 — Pro** |
|:--|:--|:--|:--|
| **Questions** | always two plain options, each with what it costs | choices for technical decisions, open for product ones | open questions, blunt trade-offs |
| **Jargon** | none | glossed in a clause | assumed |
| **Depth** | what it does and who for | local or hosted, web or app, who pays | failure modes, concurrency, durability, licences |
| **Collisions** | raised gently | raised plainly | chased hard |
| **Rough length** | 20–35+ | 45–70+ | 80–120+ |

Move between levels at any time by saying *"simpler"* or *"go deeper"*.

**The `+` is load-bearing.** The count is not a property of the level — it is a property of how much your
answers spawn, which nobody can know in advance. One answer opens three new questions; another closes four.
A pro-level interview on a half-planned project passing 100 questions and still producing new material is
normal, not drift — and stopping at a planned number would leave exactly the unknowns it was started to find.

### It tells you where you are

Every ten questions, unprompted:

```markdown
| Quadrant          | Entries              | How they were found              | Still producing?  |
|-------------------|---------------------:|----------------------------------|-------------------|
| Known knowns      | 50                   | direct questions                 | yes — cheapest    |
| Known unknowns    | 7 open (+1 deferred) | your own deferrals               | shrinking         |
| Unknown knowns    | 14                   | your "obviously" moments         | slowing           |
| Unknown unknowns  | 14                   | collisions between your answers  | yes, rate halved  |

Spawn rate: 0.36 new questions per answer, down from 1.0 at Q34 — converging.
Untouched: how work is steered mid-flight · how a project ends · reaching it from a phone
Estimate: roughly 15–25+ questions left.
```

That estimate is computed, not guessed:

```
direct    = open questions + (untouched areas × ~3 each)
spawn (s) = new open questions per answer, over the last ten
remaining ≈ direct ÷ (1 − s)
```

The division is the part everyone skips. Each answer spawns roughly `s` more, and those spawn more in turn —
so at a spawn rate of 0.5, fifteen open questions really mean about **thirty** more. When `s` approaches 1
the idea is still expanding and no honest estimate exists, and the skill says that instead of inventing a
number.

### Three other things the interview does deliberately

- **Forced choices where they help.** *"Sign in with Google, or email and password? Google is faster to build
  and means no password resets; email works for people who avoid Google accounts."* People can react even
  when they cannot generate — which is what makes this usable without a technical background.
- **Assume the small things, and say so.** Non-critical gaps become written assumptions you can correct,
  rather than questions that turn an interview into a chore.
- **Check claims instead of transcribing them.** If you assert something checkable — a tool exists, a licence
  permits something, your machine can do X — it verifies. A blueprint built on a false premise fails at
  implementation, which is the most expensive place to find out.

## Two scopes and your sources, asked before searching

The harvest builds its shopping list from the blueprint — and a blueprint has a blind spot of its own. It
describes what a system has to do to **function**. It never mentions what stops it looking homemade.

So Phase 2 opens with **two quick checkpoints** before a single search runs:

1. **Hunt scope:**
   > **1 — The components.** Only the parts the blueprint says have to be built. Focused; every result maps to
   > something already decided.
   >
   > **2 — Anything that saves work *(default)*.** Those parts *and* the polish layer no blueprint ever lists.

2. **Sources for Blindspot Harvester:** pre-recommended from your blueprint so you can pick any combination
   (or add custom sites):

| Source | Key | What it brings to the harvest | Login needed? |
|:--|:--|:--|:--|
| **GitHub** | `github` | Open-source repositories & live `README.md` deep-reads | No |
| **HuggingFace** | `huggingface` | Open-weight models, quantizations & model cards | No |
| **arXiv** | `arxiv` | Recent papers, benchmarks, algorithms & linked code | No |
| **Hacker News** | `hn` | Production stories & *"why we migrated off X"* threads | No |
| **Reddit** | `reddit` | Practitioner gotchas, hardware reports & real comparisons | Optional *(public first; browser login if rate-limited)* |
| **Web / Google** | `web` | Engineering blogs, benchmarks & documentation write-ups | Optional *(browser for JS-heavy pages)* |
| **X (Twitter)** | `x` | Real-time releases, author threads & live field feedback | **Yes — pre-harvest browser login** |

**Pre-harvest login checkpoint:** If you select any source that requires sign-in (such as `x` or a private
docs site), Blindspot runs `--auth-check` **before** scraping starts. If no valid local session exists yet, it
tells you plainly, opens a visible **Blindspot Harvester browser** window so you can sign in directly
(including any 2FA or verification challenge), and saves the reusable session locally at
`~/.blindspot/sessions/<source>.json` (`chmod 600`, strictly outside any git repo). Blindspot does not
request passwords in chat and never attempts to bypass anti-bot checks.

Hunt scope defaults to **2** when you have no preference. Those extra polish cards cost one more search each
and are the ones people adopt fastest — adoption is a single import rather than an architecture decision.

The recurring ones, named by the **job** rather than by a library, for the same reason everything else here
is: calling it "xterm" narrows the search to xterm's competitors before it starts.

| The job | Not called | Because |
|:--|:--|:--|
| log and terminal output | "xterm" | terminal emulators are a field, not one library |
| reviewing a diff | "monaco" | diff review has lighter options than a whole editor |
| command palette and keyboard entry | "cmdk" | two different interaction models compete here |
| first-run guidance | "a tour library" | wizards and tours are separate shapes |
| loading, empty and error states | "spinners" | the most hand-rolled layer of any app |
| drag-and-drop and boards | "dnd" | the framework already in use usually decides it |
| timelines and roadmaps | "gantt" | ranges from one component to a whole framework |
| graph and relationship views | "d3" | rendering and layout are separable choices |

Leaving that layer out feels like a thorough hunt, right up until someone spends an afternoon rebuilding a
spinner that already existed.

## Why the harvest verifies everything

Ask any model for "the best highly-starred repos for X" and it answers fluently from memory. The names are
usually real. **The numbers are not.**

This was measured, not assumed. A generated component dashboard was checked against the live GitHub API:

| Repo | Dashboard claimed | Actual |
|:--|--:|--:|
| `langchain-ai/langgraph` | ★ 15k+ | **39,660** |
| `crewAIInc/crewAI` | ★ 25k+ | **57,067** |
| `e2b-dev/E2B` | ★ 8k+ | **13,392** |
| `modelcontextprotocol/servers` | "★ Active Standard" | **89,556** |

Every count was wrong, low by up to 2.6×, and the largest project in the list had no number at all. Two
licences and languages were wrong. And one recommendation was a **Linux-only tool proposed for a macOS
app** — the kind of failure that costs days rather than credibility.

So the rule for phase 2 is simple: **every number in the output was fetched.** Anything that could not be
fetched is labelled unverified rather than filled in.

## The Blindspot Harvester — multi-source discovery, login sessions & deep-reads

Live GitHub metadata solves half the problem. It proves a repository exists, has `39,660` stars, was pushed
yesterday, and carries an MIT badge.

**It does not tell you what sits inside the README — or what developers hit in production.**

A repository can pass every API check and still fail on your machine five minutes after `git clone`: it needs
`24 GB` of VRAM when your GPU has `8 GB`, its kernel module is `Linux-only` while you are targeting macOS,
its quantization format changed in `v1.1`, or three Reddit and Hacker News threads report memory leaks under
load.

That is why Phase 2 ships with **`Blindspot Harvester` (`scripts/blindspot_harvester.py`)** alongside
`verify_repos.py`:

| Engine | What it fetches | Output |
|:--|:--|:--|
| **`scripts/blindspot_harvester.py`** | Pre-flight auth checks (`--auth-check`), visible browser login sessions (`--login`, saved to `~/.blindspot/sessions/<source>.json`), multi-source discovery (`--discover --sources github,huggingface,arxiv,hn,reddit,web,x`), and raw `README.md` / model card / webpage deep-reads for install commands, VRAM/GPU footprint, benchmarks, and platform caveats | `discovery.json` & `dossier.json` |
| **`scripts/verify_repos.py`** | Queries the GitHub API (`gh` CLI with public API fallback) for exact stars, last push date, freshness, SPDX licence, archived status, and silent slug renames | `verified.json` |
| **`scripts/build_dashboard.py`** | Merges your ranked architectural judgement, consult notes, and field signals (`harvest.json`) with verified GitHub metadata into a self-contained, filterable HTML dashboard | `<slug>-harvest.html` |

The separation of powers is deliberate: **you write the architectural judgement, `blindspot_harvester.py`
discovers multi-source candidates/signals and extracts technical fit from the docs, and `verify_repos.py`
writes the GitHub API facts.**

### Three verdicts — plus Field Signals

The obvious way to handle an AGPL project, an archived one, a model with a commercial licence, or an arXiv
paper is to exclude it. That throws away most of the value, because **failing as a dependency is not the same
as being useless.**

Every component card in `<slug>-harvest.html` separates findings into four clear lanes:

| Lane | Meaning |
|:--|:--|
| **Adopt (`1st`, `2nd`, `3rd`)** | Verified repo whose licence, platform, hardware and maintenance all fit. Goes in the ranked list. |
| **Consult** | Cannot be adopted (AGPL, archived, commercial, or an **arXiv paper**), but worth reading for something specific — named explicitly. |
| **Field signals** | Practitioner threads, benchmarks, and production warnings harvested from Reddit, X, Hacker News, or the web — attached directly to the component card. |
| **Reject (`Excluded`)** | Nothing to take. Wrong problem, or genuinely unsafe — kept as the smallest category with a one-line reason so dead ends are never re-researched. |

**Reject is the small category.** An AGPL product cannot be embedded, and its architecture and issue tracker
are free to read. An archived project cannot be relied on, and it already solved the problem once. A
commercially licensed model cannot ship, and the shape of its API is often the best available specification
for the thing you are about to build. Frequently the useful part is something you had not thought of at
all — a state you never enumerated, a failure mode nobody planned for.

The line that keeps this safe is not a technicality: **copyright protects expression, not ideas.** Reading a
public repository to understand how a problem was solved is ordinary engineering; copying its code into a
project whose licence cannot carry it is not. So consults are sourced from documentation, issue trackers,
changelogs and API shapes — in that order — and never by paraphrasing a file.

The issue tracker is the most undervalued source in open source: a list of everything that went wrong in
production, written by the people it happened to.

A consult entry is worthless unless it names the extraction. Compare *"worth reading for inspiration"* with:

> **Cannot adopt:** AGPL-3.0 — linking it in would force the whole project's licence.
> **Take:** its cycles-and-modules model, a working answer to "what sits between a project and a task" — the
> exact gap in the roadmap design. Read the product docs and the issues tagged `cycles`, not the source.

The second is a task someone can finish in twenty minutes.

### Ranked at least three deep

Every component gets a numbered list — not a winner and a runner-up. Whatever you pick will eventually hit a
wall: a platform it does not support, a licence that turns out wrong, a maintainer who stops. At that moment
you need the next option **already evaluated**, not a fresh search months later with the original reasoning
forgotten.

So each entry carries two lines: **why it sits at this position**, and **what would promote it** — the
condition that should make you switch. Nothing is ever silently dropped; excluded candidates keep their
reasons, so the same dead end is not investigated twice.

## Phase 3 — from harvest dashboard to phased build plan

Once you have opened `<slug>-harvest.html` and seen the real libraries, licences, hardware caveats, and field
signals, Blindspot offers an **opt-in Phase 3**:

1. **Lock your stack:** confirm the `#1` picks (or swap any for `#2`/`#3` and drop unneeded polish cards) and
   record the locked stack and harvested install commands directly into `<slug>-blueprint.md`.
2. **Route open questions honestly:** settle remaining quick questions or turn genuine unknowns into explicit
   **Phase 0 Spike Tasks** — never silently guessed inside implementation tasks.
3. **Split into runnable phases & atomic tasks (`<slug>-plan.md` + optional `<slug>-tasks.json`):**
   - **Phase 0 — Foundation & Spikes** *(bootstrap, locked dependency install, hardware/licence checks & open-question spikes)*
   - **Phase 1 — Walking Skeleton** *(smallest end-to-end vertical slice proving the core workflow)*
   - **Phase 2..N — Core Feature Phases** *(dependency-ordered milestones traced back to blueprint `Q#` decisions)*
   - **Final Phase — Polish & Hardening** *(Mode 2 polish cards + tests for Phase 1 collision resolutions)*

Every task is atomic, traceable, and verifiable — never a vague TODO item:

```markdown
### P1-T1 — Wire end-to-end local transcription loop
- **Traces to:** Blueprint Q4, Q11 (Collision #2: offline-first vs. low latency) · Harvest #1 pick
- **Components:** `owner/speech-engine` (MIT — `pip install speech-engine`)
- **Deliverables:** Audio capture pipeline, local inference adapter, persisted transcript output
- **Done gate:** Offline smoke clip transcribes in < 2s with exit code `0` on target OS
- **Depends on:** P0-T1, P0-T2
```

Tasks requiring visual sign-off, external credentials, or human judgement are explicitly marked **`[human]`**
so an autonomous runner never stalls or guesses on them.

## Pairs with Night Watch

Phase 1 answers *what are we building*. Phase 2 verifies *what real parts we will build it with*. Phase 3
splits the work into *runnable phases with Done Gates*. For anyone working alone, the next question is **how
does it get built while I sleep.**

**[Night Watch](https://github.com/IdanTayree/night-watch)** is the other half: it splits a project
into a day shift that needs you and a night shift that does not, then makes the unattended half
falsifiable rather than merely plausible.

The seam between the two is exact, and it is the reason they fit:

> **Blindspot separates settled decisions and gateable tasks from open questions and `[human]` work. Open
> questions are precisely what must never enter an unattended queue.**

Three things carry straight across from `<slug>-blueprint.md`, `<slug>-harvest.html`, and `<slug>-plan.md`:

| from Blindspot | into a night shift |
|:--|:--|
| a settled decision / Phase 3 task with a **Done Gate** | a queued task a gate can prove unattended |
| a **verified** component, licence and install command included | a dependency already chosen — a night shift must never be picking one |
| an open question, Phase 0 spike, or `[human]` task | day work, by definition |

Use Blindspot while the shape of the thing is still in question — and to turn the answer into a verified,
phased plan. Use Night Watch to run the unattended shifts.

## Install

Blindspot is provider-agnostic and works in any AI coding agent or assistant that supports `SKILL.md` skills
(Claude Code, Antigravity, Cursor, Codex, Windsurf, Cline, or any custom agent workspace):

```bash
# Universal agent skill directory (Antigravity, Cursor, Codex, Windsurf)
git clone https://github.com/IdanTayree/Blindspot.git ~/.agents/skills/blindspot

# Claude Code skill directory
git clone https://github.com/IdanTayree/Blindspot.git ~/.claude/skills/blindspot

# Project-local skill directory (inside any repository)
git clone https://github.com/IdanTayree/Blindspot.git .agents/skills/blindspot
```

Then start a session in your agent of choice and describe an idea — or point it at an existing repo. It
triggers on *"I want to build…"*, *"help me spec this"*, *"turn my idea into a plan"*, a request for a PRD,
or *"this was never really planned properly"*.

## Using the harvester and verifier on their own

No required dependencies beyond Python 3:

```bash
# 0. List built-in sources & check whether any selected source needs browser login first
python3 scripts/blindspot_harvester.py --list-sources
python3 scripts/blindspot_harvester.py --auth-check github huggingface arxiv hn reddit web x
python3 scripts/blindspot_harvester.py --login x                   # opens visible browser & saves local session

# 1. Discover candidates & field signals across selected sources, then deep-read READMEs / URLs
python3 scripts/blindspot_harvester.py --discover "embedded vector index rust" --sources github,arxiv,hn,reddit > discovery.json
python3 scripts/blindspot_harvester.py langchain-ai/langgraph crewAIInc/crewAI > dossier.json
python3 scripts/blindspot_harvester.py --url https://example.com/benchmark-writeup > pages.json

# 2. Fetch live GitHub API metadata (stars, last push, licence, archived status)
python3 scripts/verify_repos.py --strict langchain-ai/langgraph crewAIInc/crewAI > verified.json
python3 scripts/verify_repos.py --strict --file repos.txt        # one owner/repo per line

# 3. Render the interactive HTML component & field-signals dashboard
python3 scripts/build_dashboard.py harvest.json verified.json out.html
```

**Renames alone justify the run.** Verifying 60 candidates for one project turned up **nine slugs that had
silently moved** — `microsoft/presidio`, `Byron/gitoxide`, `argmaxinc/WhisperKit`, `block/goose` and others
all redirect now. A stale slug in someone's notes outlives the rename by years.

Exit codes:
- `blindspot_harvester.py --auth-check` exits `0` when all selected sources are ready, or `3` when one or more
  sources require browser login before harvesting.
- `verify_repos.py --strict` exits `1` when any lookup is unverified while still emitting the JSON results;
  invalid or empty input exits `2`.

## Layout

```
blindspot/
├── SKILL.md                        the three phases, source selection, login gate, and loop
├── references/
│   ├── interview.md                quadrants, collision seams, depth levels, the progress table
│   ├── harvest.md                  multi-source harvesting, pre-harvest browser login & dashboard rules
│   └── plan.md                     Phase 3 build plan: locking picks, phases & atomic gateable tasks
├── examples/                       a real blueprint, ranking spec and rendered dashboard
├── assets/
│   ├── dashboard_template.html     the dashboard's look — edit here, not in Python
│   ├── logo.svg / logo-mono.svg    the mark: a whole field with a hole punched off-centre
│   └── social-preview.png          1280×640, for GitHub's social preview setting
├── scripts/
│   ├── blindspot_harvester.py      multi-source discovery, auth sessions & README technical-fit engine
│   ├── verify_repos.py             GitHub metadata, fetched not recalled
│   └── build_dashboard.py          merges rankings, consults & field signals into the template
└── tests/
    └── test_helpers.py             offline unit test suite for harvester, verifier & dashboard
```

The template is a real file rather than a string inside the script, so every project's dashboard comes out
consistent instead of being reinvented per run — and reskinning means editing CSS, not code.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite uses mocked responses and parses rendered HTML; it requires no credentials or network access.

## Licence

MIT — see [LICENSE](LICENSE).
