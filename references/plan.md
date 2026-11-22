# Phase 3 — The Build Plan (Phases & Atomic Tasks)

Phase 3 is **opt-in**, offered right after the user has reviewed `<slug>-harvest.html` and the harvest summary.

Why wait until after the dashboard: **a plan written before the user sees the harvested components is a plan
built on placeholders.** Once the user has seen real libraries, licences, hardware constraints, and field
signals, they can lock their stack in two minutes — and every task from Phase 0 onward names real packages,
real install commands, and real failure boundaries.

---

## The steps

### 1. Offer Phase 3 after dashboard review

After sharing `<slug>-harvest.html` and the one-screen summary, ask plainly:

> "Take a look at `<slug>-harvest.html`. Once you're happy with the picks — or want to swap any #1 for #2/#3,
> drop a polish card, or settle any remaining open questions — would you like me to turn the blueprint and
> chosen components into a phased build plan with atomic tasks?"

Wait for their answer. If they only wanted the blueprint and harvest, stop cleanly.

### 2. Lock the chosen stack into `<slug>-blueprint.md`

Before writing a single task:

1. Confirm which ranked candidate won each component slot (defaulting to `#1` unless the user overrides it).
2. Confirm which `Consult` notes should become short research tasks (e.g., reading an AGPL repo's issue tracker
   or an arXiv paper's algorithm before implementing).
3. Append a **`## Locked component stack`** section to `<slug>-blueprint.md` with the exact repo slugs,
   licences, and harvested `install_commands` from `dossier.json`.

### 3. Handle remaining Open Questions honestly

Check the **Known unknowns / Open questions** section of `<slug>-blueprint.md`:

- **Do not silently invent answers inside tasks.**
- If only 1–3 small questions remain, offer to settle them in a quick pass right now.
- Any question that requires hands-on testing, hardware benchmarking, or user deliberation stays open and
  becomes an explicit **Phase 0 Spike Task** with a clear decision output (never hidden inside a build task).

### 4. Split the build into dependency-ordered phases

Group work so every phase leaves the project in a working, verifiable state — never "all backend in Phase 1,
all UI in Phase 4, integration at the end":

| Phase | Purpose | What belongs here |
|---|---|---|
| **Phase 0 — Foundation & Spikes** | De-risk unknowns and wire the base | Repo scaffold, installing the locked `#1` dependencies (using real harvested install commands), environment/hardware checks, and any open-question spikes or `Consult` reading tasks |
| **Phase 1 — Walking Skeleton** | Prove the core loop end-to-end | Smallest runnable vertical slice covering the primary user workflow from input to persisted output |
| **Phase 2..N — Core Feature Phases** | Build by architectural boundary | Cohesive milestones ordered by dependency (data/storage, core domain logic, integrations, interfaces), each traceable to specific blueprint `Q#` decisions |
| **Final Phase — Polish & Hardening** | Make it ship-ready | Mode 2 polish components (empty/loading/error states, command palette, diffs, logs), plus tests targeting the exact **collision resolutions** and failure modes decided in Phase 1 |

### 5. Write atomic, gateable tasks

Every task must be small enough to implement and verify in one focused pass. Use this shape in
`<slug>-plan.md`:

```markdown
# <Idea> — build plan

- **Blueprint:** `<slug>-blueprint.md`
- **Harvest:** `<slug>-harvest.html`
- **Status:** ready for execution · generated <date>
- **Unresolved questions routed to Phase 0 spikes:** <count>

## Phase 0 — Foundation & Spikes

### P0-T1 — Bootstrap project & install locked dependencies
- **Traces to:** Blueprint Q3, Q7 · Harvest #1 picks
- **Components:** `owner/repo` (MIT — `pip install ...`)
- **Scope:** Initialize workspace layout, pin locked dependencies, verify local runtime/hardware constraints.
- **Deliverables:** Project manifest, lockfile, smoke script.
- **Done gate:** Clean install + smoke check exits `0` on target OS.
- **Depends on:** none
```

Rules for every task:

- **One responsibility per task.** If a task has two unrelated Done Gates, split it.
- **Concrete Done Gate.** Every task states what proves it worked (a test command, a schema check, a rendered
  screenshot, a hardware measurement) — never "works as expected".
- **Traceability.** Cite the blueprint question IDs (`Q14`, `Collision #2`) and the locked Harvest component or
  `Consult` note that drives the task, so the builder never loses the *why*.
- **Honest separation of day vs. unattended work.** Flag any task that still requires human judgement, visual
  sign-off, or external credentials as `[human]` so an unattended runner (like Night Watch or Maestro) never
  stalls or guesses on it.

### 6. Optional machine-readable export (`<slug>-tasks.json`)

If the user plans to hand the plan to an autonomous runner or task board, offer to also emit `<slug>-tasks.json`
mirroring the exact phases, task IDs, dependencies, `[human]` flags, and Done Gates from `<slug>-plan.md`.
