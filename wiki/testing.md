---
title: Testing
type: Guide
tags:
  - testing
  - determinism
  - drift-detection
  - ci
  - governance
  - node-test
  - visual-regression
  - playwright
related:
  - complete-game-fixtures.md
  - development-workflow.md
  - debug-effects.md
  - dashboard.md
status: canonical
source:
  - C:\dev\legendary-arena\wiki\testing.md (this page — https://ewiki.legendary-arena.com/testing/)
  - ../docs/06-TESTING.md
  - ../.claude/CLAUDE.md
  - ../.claude/rules/code-style.md
  - ../docs/ai/REFERENCE/complete-game-tests.md
  - ../docs/ai/execution-checklists/EC-598-engine-test-typecheck-gate.checklist.md
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/jarvis-command-center.md
  - ../docs/ai/DECISIONS.md
last-reviewed: 2026-10-29
---

# Testing

## Summary

Testing in Legendary Arena is **determinism-first and architecture-authoritative**:
if a test contradicts an architectural invariant, the test is wrong, not the
architecture ([06-TESTING.md](../docs/06-TESTING.md)). The runner is native
`node:test`; tests never touch the network, a database, a live boardgame.io
server, `Math.random()`, or the wall clock. This page is the **map**: what is
tested, what is *deliberately* not tested or not CI-gated, and how to run the
suite locally. It cites the authoritative testing doc and rules; it does not
redefine them.

> **Authority** — This page is informational. The authoritative requirements
> live in [06-TESTING.md](../docs/06-TESTING.md), [CLAUDE.md](../.claude/CLAUDE.md),
> [code-style.md](../.claude/rules/code-style.md), and the cited decisions and
> execution checklists. If anything here conflicts with those, **they win** and
> this page is the thing to fix.

## Mechanics

### Testing model

Four layers, lowest to highest. Higher layers **supplement** lower ones; they
never replace them — a finding from a higher layer should, where possible, be
reproduced as a deterministic test in a lower one.

| Layer | What it is | Deterministic? | Part of the test suite? |
|---|---|---|---|
| **1 · Unit + Contract** | Pure logic — zone ops, parsers, validators, type/field shapes. No I/O, no framework. | Yes | Yes |
| **2 · Integration + Framework** | Multiple engine surfaces together; framework-owned surfaces (e.g. `ctx.gameover`) via boardgame.io's own `InitializeGame`. | Yes | Yes |
| **3 · Replay / Complete-Game** | Recorded matches replayed through three oracle layers; detects gameplay drift and behavioral regressions. | Yes | Yes |
| **4 · Operational Validation (QA)** | Simulation sweeps, dashboard anomaly detection, nightly triage. | Reproducible, not a pass/fail gate | **No — QA, not the formal suite** |

> **Tests vs QA.** Layers 1–3 are the deterministic, CI-gated test suite. Layer
> 4 (the [Simulation Loop](dashboard.md) and dashboard anomaly detection) is a
> **QA instrument** — it surfaces candidates, but does not pass or fail a build.
> A simulation finding earns its keep only once it is reproduced as a
> deterministic test at Layer 1–3.

The rest of this section expands Layers 1–3 in detail: the runner, the per-type
table, drift detection, and the deliberate boundaries.

### Runner and conventions

The runner and its hard conventions are locked in
[CLAUDE.md](../.claude/CLAUDE.md) and
[code-style.md](../.claude/rules/code-style.md); the full detail is in
[06-TESTING.md](../docs/06-TESTING.md):

| Setting | Value |
|---|---|
| Runner | `node:test` (native Node.js) |
| Assertions | `node:assert` (native Node.js) |
| File extension | `.test.ts` — **never** `.test.mjs` |
| Node version | v22+ (built-in test runner + `fetch`) |
| Module system | ESM only — no CommonJS |
| Mock context | `makeMockCtx` (`packages/game-engine/src/test/mockCtx.ts`); its `ctx.random.Shuffle` **reverses** arrays to prove a shuffle ran |

**Forbidden:** Vitest / Jest / Mocha, `boardgame.io/testing`, the `.test.mjs`
extension, and any live server or database connection inside a unit test.

### What's tested

Coverage spans the engine, registry, and server. The engine carries the bulk of
it, one test type per architectural surface
([06-TESTING.md § Test Types](../docs/06-TESTING.md)):

| Type | File pattern | Purpose |
|---|---|---|
| Unit | `*.logic.test.ts` | Pure-function correctness (zone ops, parsers, validators) |
| Contract | `*.validate.test.ts` | Type shapes, field presence, error accumulation |
| Move | `moves/*.test.ts` | Move validation + stage gating |
| Setup | `setup/*.test.ts` | `Game.setup()`, `validateMatchSetup` |
| Rule Pipeline | `rules/*.test.ts` | Hook execution + effect application |
| Endgame | `endgame/*.test.ts` | Victory / loss condition evaluation |
| Persistence | `persistence/*.test.ts` | Snapshot purity, JSON-serializability, zone counts |
| Hero / Board / Scheme | `hero/*`, `board/*`, `scheme/*` | Keyword execution, conditional evaluation |
| Integration | `*.integration.test.ts` | Cross-system verification |
| Drift Detection | inline (pinned next to the canonical array) | Canonical arrays match union types (below) |
| Replay / Complete-Game | `replay/*`, fixtures | Full-game replay from recorded moves |

The **complete-game regression** layer replays whole recorded matches through
three oracle layers; authoring and re-recording those fixtures has its own
walkthrough in [Complete-Game Fixtures](complete-game-fixtures.md) and the
operator reference [complete-game-tests.md](../docs/ai/REFERENCE/complete-game-tests.md).

### Drift-detection tests

A recurring test shape guards the **canonical readonly arrays** against their
TypeScript union types — adding a phase, stage, move, trigger, effect, or card
type requires updating **both**, and a drift test fails loudly if they diverge
([code-style.md § Drift Detection](../.claude/rules/code-style.md)). The pinned
arrays include `MATCH_PHASES`, `TURN_STAGES`, `CORE_MOVE_NAMES`,
`RULE_TRIGGER_NAMES`, `RULE_EFFECT_TYPES`, `REVEALED_CARD_TYPES`, `LOG_OUTCOMES`,
and `MENACE_TIERS`.

The design rule: **every architecture-controlled union type has exactly one
matching canonical array and exactly one drift-detection test.** New engine
drift pins must be **runtime** assertions — see the callout below.

> **Runtime Assertion Rule** — Because engine test files are **not**
> CI-typechecked (see the boundary below):
>
> - A **new** engine drift pin MUST be a **runtime** assertion (a `Object.keys`
>   keyset check or a value comparison) — never a bare `satisfies`, because
>   nothing compiles it on every run.
> - An **optional-field** addition can never be caught by a type-level pin (an
>   optional field always type-checks under `satisfies`); pin it with a keyset
>   assertion on a **built** projection.
> - Type-only safeguards are documentation, not enforcement, until the
>   `typecheck:tests` gate is required.
>
> See [EC-598](../docs/ai/execution-checklists/EC-598-engine-test-typecheck-gate.checklist.md)
> and [DECISIONS.md](../docs/ai/DECISIONS.md) D-24372.

### What's deliberately NOT tested (or not CI-gated)

Naming the boundaries, so a gap is not mistaken for an oversight:

- **No I/O in unit tests — by design.** Unit tests never reach the network, a
  database, or a live boardgame.io server, and never use `Math.random()` or real
  time. A test that needs any of those is testing the wrong thing
  ([06-TESTING.md § Test Rules](../docs/06-TESTING.md)).
- **Engine test files are not typechecked in CI — deliberately, for now.**
  - *Current state:* the engine's `tsconfig.json` excludes `src/**/*.test.ts`;
    `build` (`tsc`) honours that exclusion and `test` (`tsx`) transpiles without
    checking — so engine test files historically never compiled. WP-563 added a
    `typecheck:tests` script, but it is **not a required CI check yet**: the
    suite still carries a large pre-existing error backlog, and a red required
    gate would block every unrelated PR.
  - *When it becomes required:* the gate is wired into CI **only once the engine
    suite's typecheck error count reaches zero** — that is the deferral
    condition, deferred to a final cleanup packet, not a date (D-24372 §2). Until
    then only runtime assertions gate on every run.
  - *Consequence:* type-level pins are unenforced. New drift pins and
    optional-field guards must be **runtime** assertions — see the Runtime
    Assertion Rule above. Errors the local gate surfaces are fixed **in the test
    file** — never with `any`, `@ts-ignore`, `@ts-expect-error`, a loosened base
    `tsconfig`, or a widened production type (a test that needs one is asserting
    something false).
  - *References:*
    [EC-598](../docs/ai/execution-checklists/EC-598-engine-test-typecheck-gate.checklist.md),
    [DECISIONS.md](../docs/ai/DECISIONS.md) D-24372.
- **DB-backed server tests run in a dedicated CI lane, not the default unit
  sweep.** Tests that exercise the Postgres-backed server share one database, so
  `node:test`'s file-level concurrency races them; they run serialized
  (`--test-concurrency=1`, via the `apps/server` `test:db` script) against a
  `TEST_DATABASE_URL` — locally one the operator provisions, and in CI an
  **ephemeral** Postgres a dedicated **Server DB Tests** job spins up (GitHub
  Actions `services:`), migrates, and tears down per run. That job is a
  **required** branch-protection check as of 2026-08-27, so a red DB suite blocks
  merge ([DECISIONS.md](../docs/ai/DECISIONS.md) D-24435). They are still not part
  of the pure, no-I/O unit tier or the default `pnpm -r test` sweep — which is
  why a DB-only failure used to merge invisibly, back when these tests self-skipped
  with `TEST_DATABASE_URL` unset.
- **The simulation harness bypasses boardgame.io — a known gap.** The headless
  `simulation/` bot-vs-bot harness (and `apps/engine-runner`,
  [DECISIONS.md](../docs/ai/DECISIONS.md) D-24088) reimplements the turn loop
  directly and does **not** run inside the framework, so it cannot exercise
  framework-owned surfaces such as the top-level `endIf` that sets `ctx.gameover`
  (D-24223); a genuine framework-level test uses boardgame.io's own
  `InitializeGame` instead. Treat simulation output as a determinism / coverage
  instrument, not a replacement for framework tests.

### Running the suite locally

> Reference commands, not a checklist. The authoritative build-then-test rule is
> in [CLAUDE.md](../.claude/CLAUDE.md); this restates it.

**Build before you test.** Apps and cross-package tests import the built `dist`
of the packages they depend on, not their `src`. A package edit is invisible
until that package is rebuilt — which cuts both ways: a `src` fix that never
rebuilt yields a **false green**, and a stale/missing `dist` crashes a test file
at *import*, which `node:test` reports as a **false red** (the tests in that file
never register, so totals shrink at the same time). So the order is always:

```bash
pnpm install
pnpm -r build && pnpm -r test
```

Two traps worth knowing:

- `pnpm -r test` **bails on the first failing package**, masking every package
  after it. For whole-repo totals, use `pnpm -r --no-bail test`.
- The repo **root has no `test` script** — a bare `pnpm test` exits 1 with no
  output. Always use `pnpm -r test` (or `--filter <pkg>`).

A build may rewrite a CI-gated generated artifact (e.g. the LAGN JSON schema);
check `git status` after building and confirm a real diff — line-ending-only
churn is noise.

To run a single package, or the engine test typecheck (typecheck is local only,
not a CI gate — see above):

```bash
# One package (engine shown)
pnpm --filter @legendary-arena/game-engine test

# Engine test typecheck — local only, not a CI gate
pnpm --filter @legendary-arena/game-engine typecheck:tests
```

### Play-surface visual regression (Playwright)

The unit suite runs on **jsdom, which has no layout engine** — it can assert
rendered *structure* but never *geometry* (positions, overlaps, whether the
board fits the viewport). That gap shipped a real bug: WP-688 fit `<PlayDesktop>`
to the 1280×720 floor, but the sticky `TurnActionBar`, inside the scaled fit
stage, overlapped the cockpit — invisible to jsdom **and** to the ~800px
browser-pane preview used during review. Only a full-resolution browser caught
it. WP-689 / D-24506 added a **Playwright** guard so that class of defect can't
slip through again.

- **Where:** `apps/arena-client/visual/play-surface.visual.mjs`. Playwright is an
  arena-client **devDependency** only (Shared-Tooling posture,
  `.claude/rules/architecture.md` — never a production dependency, like
  `jsdom` / `vue-sfc-loader`).
- **What it asserts** (geometry invariants, *not* a pixel/golden-image diff — those
  flake on cross-platform font rendering) at 1280×720 / 1366×768 / 1920×1080 on the
  `?fixture=mid-turn&play=1` route: no page scroll in either axis (the board fits
  the floor); the `TurnActionBar` does **not** vertically overlap the cockpit zones
  (played row / economy / victory pile); the authoring stage fits its container; a
  WP-817 discard chooser opens with every button clickable. Since WP-852 / D-24788
  (the [table perspective](visual-effects.md#table-perspective)) it also asserts the
  board plane is tilted (`isBoardTilted`), neighbouring City boxes keep a gap
  (`hasCityBoxGaps`, which protects the slash full-crossing rule), the tilted plane
  clears the top status bar and the cockpit (`isPlaneClearOfHud`,
  `isPlaneClearOfCockpit`), every resting City villain and HQ hero takes its own
  clicks (`isRestingCardHitIntact`), and a hovered City villain and HQ hero lift,
  stay visible and on top, keep the 3D chain intact and still take a click at
  their bottom edge (`isHoverLifted`, `isHoverVisible`, `isHoverChainIntact`,
  `isHoverBottomCovered`, the HQ ones as `isHqHover…`; City also
  `hasCityBoxGapsWhileHovered`), and that a click made right after sliding from one
  lifted card onto its neighbour lands on the neighbour (`isSlideClickIntact`,
  `isHqSlideClickIntact`, every pair both ways). Since WP-854 / D-24790 (the
  [band stand-up](visual-effects.md#band-standup)) it also asserts that the resting
  Mastermind, Officers and Sidekicks buttons take their own clicks
  (`isBandRestingHitIntact`); that each of the three lifts, stays visible, keeps the
  3D chain and takes a bottom-edge click (the same `isHover…` fields, logged per
  card); that no lifted band card reaches the top status bar
  (`isBandLiftClearOfHud`); that a click right after sliding between the Officers
  and Sidekicks lands (`isBandSlideClickIntact`); and, with the
  `mastermind-tile--guessing` class injected (the fixture has no Enigma scheme),
  that the Mastermind does not stand up while the Enigma guess is open
  (`isBandGuessingFlat`). The recruit-pile hover checks rely on the fixture's
  recruit buttons being enabled. It re-checks the discard chooser with the pointer
  over its own space, and loads one fresh page at Effect Intensity `off` to
  confirm the board is flat. It also writes a full-resolution PNG per width to `visual/__screenshots__/` (gitignored
  artifacts, never committed).
- **Run it:**

```bash
pnpm --filter @legendary-arena/arena-client exec playwright install chromium   # one-time browser fetch
pnpm --filter @legendary-arena/arena-client test:visual      # spawns the dev server + checks
# or, against an already-running server:
PLAY_URL="http://localhost:5173/?fixture=mid-turn&play=1" \
  pnpm --filter @legendary-arena/arena-client test:visual:run
```

  Pass output prints `{pageScrollsY:false,pageScrollsX:false,turnBarOverlapsCockpit:false,boardFitsContainer:true}` per width, then the `tilt`, `resting hits`, `City hover`, `HQ hover`, `City slide-and-click`, `HQ slide-and-click`, `band resting hits`, `Mastermind hover`, `Officers hover`, `Sidekicks hover`, `band HUD clearance`, `band slide-and-click`, `band guessing`, `discard chooser` and `discard chooser (space hovered)` lines, then `1280x720 off: {"planeM22":1}`, and ends `play-surface visual guard PASSED`; any violated invariant exits non-zero and names the width + invariant. Install the browser through arena-client (above): a root `npx playwright` can fetch a Playwright build that does not match arena-client's.
- **Not CI-gated yet.** This is a **local / on-demand** guard and a required step of
  the D-24026 live-verification for any play-surface layout change. Wiring it into
  `ci.yml` as its own job — `npx playwright install --with-deps chromium` (the runners
  are `ubuntu-latest`) → `pnpm --filter @legendary-arena/arena-client test:visual`
  (which spawns the **dev** server on a fixed port; the `?fixture=` route only loads
  its snapshot under `import.meta.env.DEV`, so a production `vite preview` build would
  render an empty board) — modelled on the existing service-dependent "Server DB
  Tests" job, is the recommended follow-on; it is out of scope for WP-689 (a
  browser-install CI job should be proven green on the Linux runner before it can
  block PRs).
- Once Playwright is in devDependencies, the weekly `architecture-inventory` cron
  surfaces it automatically in [Architecture Inventory](architecture-inventory.md)
  (that file is generated — never hand-edited).

### Healthy test environment

Binary acceptance criteria. A repo test environment is healthy when **all** of
these hold — if any fails, treat the environment as suspect until it is resolved
or explained:

- [ ] `pnpm -r build` succeeds.
- [ ] `pnpm -r test` succeeds (and `pnpm -r --no-bail test` for whole-repo totals).
- [ ] Drift-detection tests pass.
- [ ] Test totals are stable and expected — a **shrinking** total signals a
  stale `dist` import-crash, not a real pass.
- [ ] No import-crash failures (a stale/missing `dist` reported as a false red).
- [ ] Generated artifacts are unchanged or intentionally updated — judged by
  `git diff --numstat`, not a bare ` M` in `git status`.
- [ ] Replay / complete-game fixtures reproduce their recorded outcomes.

## Interactions

- **[Complete-Game Fixtures](complete-game-fixtures.md)** — the authoring
  Tutorial for the whole-game replay regression tests this page summarizes; its
  three oracle layers are the strongest determinism proof in the suite.
- **[Development Workflow](development-workflow.md)** — the CI and deploy loop
  the suite runs inside: merge to `main` triggers the gates, and a **nightly CI
  triage agent** turns sweep results into new work packets.
- **[Dashboard](dashboard.md) / the Jarvis Command Center** — the operator
  surface for the overnight **Simulation Loop** (bot-vs-bot sweeps, the anomaly
  oracle, the Inspector triage / handoff queue). The framework write-up lives at
  [`apps/dashboard/docs/jarvis-command-center.md`](../apps/dashboard/docs/jarvis-command-center.md)
  and its companions (`dashboard-operating-system.md`,
  `code-checks-and-balances.md`) — the natural home for the Jarvis testing/QA
  framework docs, linked from here so the wiki routes to them.
- **[Debug Effects](debug-effects.md)** — where a *card-level* "its ability did
  nothing" question goes: the hollow-effect detector and coverage ledger are the
  effect-authoring analogue of the drift tests here.

## Edge Cases

- **Stale `dist` fakes both directions.** A `src` fix with no rebuild passes
  against old `dist` (false green); a stale/missing `dist` import-crashes a test
  file (false red) — and the crash *shrinks* the total count, so a shrinking
  total is itself a stale-build signal. Rebuild before diagnosing any
  cross-package failure ([CLAUDE.md](../.claude/CLAUDE.md)).
- **First-failure bail hides later packages.** `pnpm -r test` stops at the first
  broken package; use `pnpm -r --no-bail test` when you need honest whole-repo
  totals.
- **DB suites race unless serialized.** They share one Postgres; without
  `--test-concurrency=1` the files interleave and fail nondeterministically —
  which looks like a flaky test but is a concurrency artifact. Both the local
  flow and the CI **Server DB Tests** job run them serialized (D-24435).
- **Engine `src/test/` ships in `dist`.** The engine test-support helpers under
  `src/test/` are compiled into the published `dist` — they are not stripped as
  a test-only tree, so treat them as shipped code, not throwaway fixtures.
- **A build can dirty a CI-gated artifact.** Rebuilding may regenerate a tracked
  generated file; judge drift by `git diff --numstat`, not by a ` M` in
  `git status` (generated artifacts often show a modified flag for line-ending
  churn alone).

## References

- Authoritative testing doc — [06-TESTING.md](../docs/06-TESTING.md)
  (conventions, philosophy, test-type table, drift tests, snapshot rules,
  `makeMockCtx`)
- Locked conventions — [CLAUDE.md](../.claude/CLAUDE.md) (build-before-test,
  runner, `.test.ts`, `pnpm -r build && test`, `--no-bail`, root has no `test`
  script), [code-style.md](../.claude/rules/code-style.md) (canonical arrays +
  drift detection; the engine runtime-assertion rule)
- Complete-game regression —
  [Complete-Game Fixtures](complete-game-fixtures.md),
  [complete-game-tests.md](../docs/ai/REFERENCE/complete-game-tests.md)
- Engine test typecheck gate —
  [EC-598](../docs/ai/execution-checklists/EC-598-engine-test-typecheck-gate.checklist.md),
  [DECISIONS.md](../docs/ai/DECISIONS.md) (D-24372, `typecheck:tests` not yet a
  required check)
- Server DB Tests CI gate —
  [DECISIONS.md](../docs/ai/DECISIONS.md) (D-24435, ephemeral Postgres, serialized,
  required branch-protection check)
- Simulation harness / framework boundary —
  [DECISIONS.md](../docs/ai/DECISIONS.md) (D-24088 `apps/engine-runner`, D-24223
  the top-level `endIf` that sets `ctx.gameover`)
- Overnight simulation / QA framework —
  [`apps/dashboard/docs/jarvis-command-center.md`](../apps/dashboard/docs/jarvis-command-center.md),
  [Dashboard](dashboard.md)
- Related surfaces — [Development Workflow](development-workflow.md),
  [Debug Effects](debug-effects.md)
