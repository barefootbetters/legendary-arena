---
title: Dashboard
type: Tool
tags:
  - dashboard
  - operations
  - tooling
  - vue
  - primevue
  - cloudflare
  - hanko
  - mock-mode
  - ci
related:
  - operational-health-checks.md
  - profile-login.md
  - development-workflow.md
  - monetization-model.md
  - leaderboard.md
  - wiki-viewer.md
  - card-effect-system.md
  - debug-effects.md
  - private-site-hosting.md
status: draft
source:
  - C:\dev\legendary-arena\wiki\dashboard.md (this page — https://ewiki.legendary-arena.com/dashboard/)
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/package.json
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/dashboard-operating-system.md
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/code-checks-and-balances.md
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/router/index.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/mocks.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/analyticsLiveFetchers.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/services/api.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/endpoints.ts
  - ../dashboard.json (its `pages`; the Players page is a panel list now)
  - ../apps/server/src/analytics/analytics.routes.ts
  - ../apps/server/src/dashboard/dashboardRuntime.routes.ts
  - ../apps/server/src/dashboard/dashboardDrReadiness.routes.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/widgets/DrReadinessWidget.vue
  - ../dashboard.json (its `pages`; System Health is a panel list now)
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/auth/hanko/hankoClient.ts
  - https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/main.ts
  - ../.github/workflows/ci.yml
last-reviewed: 2026-08-10
---

# Dashboard

## Summary

The internal admin / operations dashboard for Legendary Arena — a Vue 3 +
PrimeVue 4 + Vite single-page app (`@legendary-arena/dashboard`) that deploys
to `dashboard.legendary-arena.com`. It is a **decision engine, not a data
display**: the layout encodes a daily morning-operating loop that reads
top-to-bottom in causal order (Audience → Revenue Engine → Retention &
Control) so the operator can answer one question — *"what single thing do I
fix first today?"* It is **mock-mode-first**: every metric feed renders
synthetic data by default and flips to a live API source only when the deploy
environment enables it.

> **Moved out (D-24723; cutover by bb-studio-dashboard WP-011).** The dashboard
> is its own repo, [`barefootbetters/bb-studio-dashboard`](https://github.com/barefootbetters/bb-studio-dashboard), a reader that
> renders any project from a `dashboard.json`; `apps/dashboard` is gone from
> this repo. Legendary Arena's panels live in its `legendary-arena` plugin
> (`src/plugins/legendary-arena/`), and generic ones in `src/core/`. It builds
> from this repo's `main` on every push (`dashboard-ping.yml`), nightly, and by
> hand, and deploys the same Worker. File links below point there.
>
> Legendary Arena's own project file is the root [`dashboard.json`](../dashboard.json)
> (D-24751): the pages, roadmap, vision, and infra-cost ledger. Edit them there.

> **Before trusting any number on the live dashboard:** no site-analytics
> platform is wired yet (Cloudflare Web Analytics / Plausible for traffic,
> Search Console for SEO all remain TODO), so threshold widgets stay in
> **no-data / mock mode** and mock-mode-first is the default posture. And
> the production build's live-mode pair is set in
> [`deploy-legendary-arena.yml`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/.github/workflows/deploy-legendary-arena.yml) in bb-studio-dashboard
> (`VITE_USE_MOCKS=false`, `VITE_API_BASE_URL=https://api.legendary-arena.com`,
> D-24690), but whether a given widget shows real data still depends on its
> server route — check the widget's freshness badge rather than assuming a page
> is showing real data. Full detail in
> [§Open Questions](#open-questions) below.

## Mechanics

### Stack and shape

The app is a client-only SPA. Its dependency stack (from
[`package.json`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/package.json) in bb-studio-dashboard):

- **Vue 3** + **vue-router** (client history routing) + **Pinia** (stores).
- **PrimeVue 4** with the **Aura** theme preset; **dark mode is the default**
  and is applied synchronously before mount to avoid a light-palette flash
  ([`src/main.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/main.ts)).
- **ECharts** via **vue-echarts** for charts; chart types and the canvas
  renderer are registered explicitly at startup (vue-echarts does not
  auto-register them).
- **axios** for the live-mode HTTP client; **`@teamhanko/hanko-elements`** for
  sign-in.

It is **self-contained**: it has **no `@legendary-arena/*` runtime imports**,
so it neither needs the registry/engine build chain nor can import engine
types. The layered internal structure is **pages → widgets → composables →
services**:

- **Pages** (`src/pages/**`) are route targets; **widgets** (`src/widgets/**`)
  are the individual cards; **composables** (`src/composables/use*.ts`) hold
  per-metric logic; **services** (`src/services/**`) are the data layer (mock
  factories and live fetchers).

### Pages

Routing is defined once in
[`src/router/index.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/router/index.ts). Every route
except `/login` sits behind an authenticated `AppLayout`:

| Route | Page | Focus |
|---|---|---|
| `/overview` | `OverviewPage` | Morning glance — KPI strip, funnel, revenue, governance |
| `/vision` | `VisionRoadmapPage` | Build vision + dated roadmap |
| `/coverage` | `CoveragePage` | Card-ability coverage across every card type (Heroes, Villains & Henchmen, Masterminds, Schemes; D-24829) + in-play effect coverage |
| `/players` | `PlayerAnalyticsPage` | A player-records table + traffic-sources, activation-funnel, retention-cohorts trend widgets (see [Data provenance](#the-players-page-data-provenance-and-what-it-is-not)) |
| `/monetization` | `MonetizationPage` | Revenue, net revenue, paid-action errors |
| `/gameplay` | `GameplayPage` | Match / gameplay analytics |
| `/system` | `SystemHealthPage` | Runtime health + DR readiness (live admin-gated tiles), error rate, ops-at-a-glance |
| `/pipeline` | `PipelinePage` | Governance throughput, sweep health, inspection triage |
| `/debug` | `DebugPage` | Feature flags / diagnostic surface |
| `/login` | `LoginPage` | Hanko sign-in (the only unauthenticated route) |

> **Proposed — not built.** A `/debug/effects` view is a recorded direction: a
> searchable render of a generated effect-implementation index plus the last
> live effect traces for a card — the single place *"card X's ability didn't
> fire, why?"* gets answered. No such route exists yet (only `/debug` above).
> Its shape and rationale live in [Debug Effects](debug-effects.md); it would
> mirror the shipped `/coverage` page. Treat it as a direction, not a
> commitment.

### The `/players` page: data provenance (and what it is NOT)

The name is misleading, so it is worth stating plainly: **`/players`
(the Players page: a panel list in [`dashboard.json`](../dashboard.json)'s `pages`)
is an acquisition/retention *analytics* view. It is not a directory of players,
and it has no connection to the friends-invite / lobby flow.** The page carries
two independent feeds, wired through two different HTTP clients:

| Feed on the page | Client | Live URL | Backed by |
|---|---|---|---|
| Traffic-sources, activation-funnel, retention-cohorts trend widgets | [`analyticsLiveFetchers.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/analyticsLiveFetchers.ts) (via the `mocks.ts` `fetch*` aliases) | `${VITE_API_BASE_URL}/api/analytics/{traffic-sources,activation-funnel,retention-cohorts}` | **Real server routes** in [`apps/server/src/analytics/analytics.routes.ts`](../apps/server/src/analytics/analytics.routes.ts), reading the `legendary.analytics_events` table (session/UTM acquisition telemetry, per D-20501) |
| The player-records table (`fetchPlayerRecords` — handle, last-active, etc.) | [`endpoints.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/endpoints.ts) → the axios `apiClient` ([`api.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/services/api.ts), default base `…/api/dash`) | `${VITE_API_BASE_URL}/players` (`/api/dash/players` by default) | **Server route wired (WP-374 / D-24169)** — `GET /api/dash/players` reads `legendary.players` LEFT JOIN aggregated `legendary.competitive_scores` (most-recent 100 by `created_at`; `matchesPlayed` / `winRate` from score rows, an *approximate* `lastActive` — no per-account activity log exists), `admin-session-required`. Whether the table renders that live data or the [`mockPlayerRecords()`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/mocks.ts) synthetic set (names like *"Alice Chen"*) follows the same `VITE_USE_MOCKS` client flip as every feed here — deploy-environment state, not visible from the repo. (This cell formerly read *"nothing under `/api/dash/*` is registered … a live call would 404"* — accurate only before WP-373/374/439/517 landed the admin `/api/dash/*` routes.) |

Both clients now share **one base-URL convention** (aligned 2026-07-13): the
`VITE_API_BASE_URL` is the API **server root** (e.g. `https://api.legendary-arena.com`),
and every call passes an **absolute** path — `analyticsLiveFetchers` builds
`/api/analytics/…`, and `apiClient` (`endpoints.ts`) builds `/api/dash/…`. So a single
`VITE_API_BASE_URL` serves both families. (Earlier the `apiClient` base baked in a
`/api/dash` suffix while `endpoints.ts` passed bare paths — that would have
double-prefixed the analytics fetchers and 404'd them in live mode; the fix moved the
`/api/dash` prefix onto the paths.) Server coverage: the `/api/analytics/*` widgets
plus the `endpoints.ts` **billing/revenue (WP-373)** and **matches/players/kpis
(WP-374)** feeds are wired, and the **System Health** page's **runtime-health
(WP-439, `/api/dash/system/runtime`)** and **DR-readiness (WP-517,
`/api/dash/dr-readiness`)** admin tiles are wired **and fetch live in the deployed
dashboard** (see the DR-readiness note below); `/metrics/dau`, `/alerts`, and
`/system/nodes` remain mock (no data source yet — see the note above).

> **Wiring underway (2026-07).** The `/api/dash/*` family is being wired to real
> data, and the **billing + revenue** slice is now **live server-side** — a new
> [`apps/server/src/dashboard/`](../apps/server/src/dashboard/dashboardBilling.routes.ts)
> module serves `GET /api/dash/metrics/billing/health` (+`/sparklines`),
> `/revenue`, and `/metrics/revenue` (all `admin-session-required`) from the Stripe
> tables: failure/abandonment rates from `stripe_events.process_error` +
> `stripe_checkout_sessions.intent_status`, and revenue amounts from the
> `checkout.session.completed` webhook envelope's `amount_total` (the price
> allowlist carries no amount, so the amount comes from the stored envelope, in
> cents ÷100; a missing amount is skipped, never fabricated). Executed as
> **WP-373 / EC-402 / D-24168** (Active). **These feeds now take the live path in
> the deployed dashboard** — the LIVE flip is on as of 2026-08-10 (the System
> Health admin tiles reach the prod API and the Sweep tile reads LIVE, so
> `VITE_USE_MOCKS` is off + `VITE_API_BASE_URL` is set), and these
> `admin-session-required` feeds share that gate, so an admin operator sees live
> data (a non-admin gets `403`, as on the System Health tiles). What they show is
> then bounded by real prod Stripe data — early operation may be sparse or `0`,
> never fabricated. This supersedes the 2026-07 *"renders mock until the flip"*
> note; the definitive per-widget state is still the widget's freshness badge /
> the build env in bb-studio-dashboard's `deploy-instance.yml`, not this page. The **gameplay + KPI slice** (`/matches`, `/players`, `/kpis`) is now **live
> server-side** — **executed as WP-374 / EC-403 / D-24169** — via
> `apps/server/src/dashboard/dashboardGameplay.{types,logic,routes}.ts`. `/matches`
> reads the `bgio.matches` blob as a read-only **match-summary projection**
> (extending the D-24095/24153 carve-out — a new ARCHITECTURE.md §Persistence
> Boundary sentence; `initial_state.G.matchConfiguration` + `metadata` only, never
> `state`/`log`), `/players` aggregates `competitive_scores` (with an *approximate*
> `lastActive` — no activity log exists), and `/kpis` returns the derivable subset
> with prior-window trends (**DAU omitted** — no activity signal). As with billing,
> that flip is now on in prod (2026-08-10), so these fetch **live** for an admin
> operator — the figures reflect the real gameplay tables (sparse in early
> operation). `/metrics/dau`
> stays deferred, and `/system/nodes` (infra telemetry) and `/alerts` (no alerting
> model) stay blocked until that data infrastructure exists.

> **System Health admin tiles now live (2026-08).** Two `/api/dash/*` **admin**
> feeds power the `/system` page and, unlike the analytics feeds above, are
> **confirmed fetching live in the deployed dashboard** (observed 2026-08-10):
> the **runtime-health** tile (**WP-439 / D-24258**, `GET /api/dash/system/runtime`
> — live process CPU / event-loop lag / memory / uptime) and the **DR-readiness**
> tile (**WP-517 / EC-552 / D-24330**, `GET /api/dash/dr-readiness`). Both are
> gated by `requireAdminSession` (`no-store`, `{ data }` envelope), so a signed-in
> operator whose `legendary.players.is_admin` is not `TRUE` gets `403` on **both**
> — an account-level condition (not a bug) that blocks the whole admin surface,
> not just one tile. DR-readiness is the first `/api/dash/*` feed **live-verified**
> on the deployed page per **D-24026**. It also carries a **server-side
> mock-first** fallback, distinct from the dashboard's client-side
> `VITE_USE_MOCKS`: with no `DASH_GITHUB_TOKEN` set the route returns `200`
> `data.source:"mock"` (never `500`), so the tile renders a placeholder until the
> token is set in the API droplet's `/etc/la/.env` — then it derives last-drill /
> next-due / overdue from
> the `DR drill due` GitHub issues the `dr-drill-reminder` workflow opens (see
> [Disaster Recovery](disaster-recovery.md)).

**Why it is *not* the friends-invite / lobby flow.** That flow — friend
requests, match invites, the pre-match "Waiting for players" panel — lives in a
**different app and backend**: the play server (`apps/server`) operating on the
`legendary.friendships` / `match_invites` / `match_seat_accounts` / `players`
domain tables via `/api/me/friends*`, `/api/match/invites`, and
`/api/me/match-invites*`, surfaced on `play.legendary-arena.com` (the arena
client; see [Profile Login](profile-login.md) §Friends & Ranked Trust). The
dashboard reads **none** of those tables or endpoints. The only friends/invite
strings anywhere in the dashboard are merged Work-Packet titles in its
build-time governance data (bb-studio-dashboard's work-index adapter, `src/data/generated/`)
(the Pipeline/governance view) — build history, not a runtime data connection.

### Mock-mode-first (the LIVE flip seam)

Each analytics feed is exported from
[`src/services/mocks.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/mocks.ts) as a
`fetch*`-aliased binding chosen by a single shared predicate,
`isLiveModeEnabled()`, defined in
[`src/services/analyticsLiveFetchers.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/analyticsLiveFetchers.ts).
The predicate is the **single source of truth** for the flip (per D-20601):
live mode is on only when the deploy environment turns the use-mocks flag off
**and** supplies a non-empty API base URL. When it is off — the default, plus
all of local dev and the test runner — the **MOCK** factories run; when on, the
**LIVE** fetchers run. Widgets import the stable `fetch*` alias so their source
never changes across the flip (a byte-identity constraint from the WP-203/206
series). Live fetches attach an `Authorization: Bearer` token from the shared
`authToken.ts` seam (cookies are ignored — D-11202 / D-24003).

Mock envelopes are stamped `source: 'MOCK'`; a `MockModeBanner` component makes
the synthetic state visible on the surface.

### Build-time generated data

Two data files are **generated at build time and git-ignored**, yet imported
statically by composables — so they must exist before typecheck, test, or build
can resolve the module. The `build` script runs both generators before
`vite build`:

- `src/data/governance-snapshot.json` — produced by
  `scripts/build-governance-snapshot.mjs` (reads `git log`); consumed by
  `useGovernanceSnapshot`.
- `src/data/coverage-ledger.json` — a build-time copy of the committed hero
  mechanic ledger, produced by `scripts/build-coverage-ledger.mjs`; consumed by
  `useCoverageLedger`.

The in-play effect baseline (`src/data/in-play-hollow-baseline.json`) is, by
contrast, **committed** — and it is load-bearing, not incidental.

#### Why the baseline is committed (and why it must be rebuilt)

The `/coverage` page carries two headline percentages that look comparable and
are not:

- **card abilities implemented** — **row-weighted**: the share of card × ability
  rows in the effect-implementation index whose status is `executable`,
  `condition` or `subsystem` (D-24827), across every card type: Heroes, Villains
  & Henchmen, Masterminds and Schemes (D-24829, WP-880). A per-type
  `implemented/total` line sits under it, and an `unmarked` Scheme (not audited
  yet) counts against the set. It answers *how much of the card corpus is
  built*. The By mechanic worklist under it stays hero-only and says so.
- **in-play hollows resolved** — **observation-weighted**: the share of observed
  in-play hollow *observations* belonging to mechanics that are executable. It
  answers *how often a player hits something unbuilt*. It is the harsher and
  more commercially meaningful of the two, and it is meant to be.

The second metric (WP-274 / D-24050) weights each mechanic by
`peakObs = max(committed baseline, live sweep count)`, and counts it as resolved
only once its ledger status is `executable`. That `max` is the whole point: a
mechanic that gets implemented stops producing hollows and **vanishes from the
live sweep**. Without a committed peak it would drop out of the numerator *and*
the denominator — the metric would reward a fix by erasing its evidence, and the
percentage would drift upward on deletions rather than on work. The committed
baseline is the frozen high-water denominator that prevents that.

It follows that the baseline is only sound while it is measured on the **same
instrument** as the live sweep. A material change in sweep fidelity — the
backdrop scheme, the setup shuffle, the turn depth — moves the denominator to a
new instrument while the numerator stays pinned to the old one, and the metric
quietly loses the ability to credit new work. So a fidelity change **requires** a
baseline rebuild in the same packet or the next (D-24370).

Rebuilding is running an existing script, never a hand edit:
`pnpm --filter dashboard build:in-play-baseline`
([`build-in-play-baseline.mjs`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/scripts/build-in-play-baseline.mjs)).
It is deterministic (fixed `generatedAt` sentinel, stable key sort, byte no-op on
unchanged input) and **monotonic** — it never lowers a peak and throws if asked
to. It sits deliberately *outside* the auto-build chain so the rebuild is a
decision rather than a side effect.

> A rebuild must never be used to move the headline. Rebuilding does not improve
> the current percentage — it restores the metric's ability to rise when work
> lands. A change that improves the number by lowering the denominator is the
> failure this design exists to prevent.

### Auth and deploy boundary

Sign-in is brokered through **Hanko**. The dashboard carries its **own**
single-file broker wrapper,
[`src/auth/hankoClient.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/auth/hanko/hankoClient.ts) — the
only file allowed to import `@teamhanko/*` — mirroring the broker-confinement
discipline used by the player app (see [Profile Login](profile-login.md)).
Route guarding gates **purely on `isAuthenticated`** (token present); role-based
routing was retired (WP-241 / D-24004), and admin role-scoping is deferred to a
server-side follow-up. In front of the deploy, **Cloudflare Access (WP-197)** is
the operator-reachability boundary. The app deploys as the assets-only
Cloudflare Worker `legendary-arena-dashboard`
([`wrangler.jsonc`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/instances/legendary-arena/wrangler.jsonc) in bb-studio-dashboard, SPA
fallback, `workers_dev` and `preview_urls` off), built and deployed by
[`deploy-legendary-arena.yml`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/.github/workflows/deploy-legendary-arena.yml) in bb-studio-dashboard
on every push to `main` and on manual `workflow_dispatch` (D-24690). The build
env is `VITE_USE_MOCKS=false`, `VITE_API_BASE_URL=https://api.legendary-arena.com`,
`VITE_HANKO_TENANT_BASE_URL` from `DASHBOARD_HANKO_TENANT_BASE_URL`, and
`VITE_FEATURE_FLAGS` from `DASHBOARD_FEATURE_FLAGS` (each a repo variable or
secret). It moved off the Cloudflare Pages project
of the same name because Access gates only the custom hostname, and the
project's production `legendary-arena-dashboard.pages.dev` alias served the
live dashboard ungated from 2026-06-02. A Worker with `workers_dev` and
`preview_urls` off has no default public hostname, so the Access-gated
`dashboard.legendary-arena.com` is the only door.

### CI — the Dashboard Gates job

CI runs a self-contained **Dashboard Gates** job
([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)) that wires the
checks from `docs/code-checks-and-balances.md §11` (now in bb-studio-dashboard). Because the
app has no `@legendary-arena/*` runtime imports, the job needs no prior build
artifacts. It first generates the two git-ignored data files
(`prebuild:snapshot`, `prebuild:coverage`), then runs five **blocking** gates:

1. **Lint** (`eslint`)
2. **Typecheck** (`vue-tsc --noEmit`)
3. **Test** (`test:coverage` — node:test with coverage floors of 90% lines /
   80% branches / 88% functions)
4. **Format check** (`prettier --check`)
5. **Build** (`vite build`, after the two generators)

Any single gate failing reds the whole job — and, because it runs on every PR,
every PR.

### Operating model (design intent)

The daily operating system the layout encodes is specified in
[`docs/dashboard-operating-system.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/dashboard-operating-system.md) in bb-studio-dashboard:
a **Priority Action** widget collapses all signals into one "fix this first"
decision, ranked by a deterministic cascade order (System-critical → Audience →
Offense → Retention). Metric widgets report one of four statuses — **Pass /
Warning / Critical / No-data** — with No-data made explicitly visible so the
operator's instrumentation blind spots create pressure to close them. The
current build is largely **Phase 1 (structure with mock data)**; per-widget
threshold enforcement activates as real data sources are wired.

## Interactions

- **[Profile Login](profile-login.md)** — the player-facing auth stack. The
  dashboard reuses the same **Hanko broker-confinement** pattern but is a
  **distinct app** with its own `hankoClient.ts` copy on a different domain
  (`dashboard.` vs `play.`). That page's F-2 note about "the only file allowed
  to import `@teamhanko/*`" is scoped to the arena-client copy.
- **[Operational Health Checks](operational-health-checks.md)** — the sibling
  operator surface. Those are stand-alone `pnpm check` probe *scripts*; this is
  a hosted *SPA*. They are complementary, not the same tooling.
- **[Monetization Model](monetization-model.md)** — the Monetization page
  surfaces the revenue streams that model describes (revenue, net revenue after
  royalties/costs, paid-action errors).
- **[Leaderboard](leaderboard.md)** / vision — the Vision & Roadmap page tracks
  build priorities; the coverage page reads the hero mechanic ledger the effect
  grind maintains.
- **[Development Workflow](development-workflow.md)** — the nightly CI triage /
  sweep feeds (governance throughput, sweep health, inspection triage) are the
  data the Pipeline page renders.

## Edge Cases

- **Numbers are synthetic by default.** The dashboard is mock-mode-first — an
  unwired feed shows randomized mock data, not zeros or real figures. Confirm
  the `source: 'MOCK'` envelope (or the `MockModeBanner`) before trusting any
  number; a "live-looking" figure may be a mock factory until the LIVE flip is
  enabled for that feed.
- **`pnpm test` run bare fails on the generated-data composables — this is a
  local-setup artifact, not a repo red.** `useGovernanceSnapshot`,
  `useCoverageLedger`, and the composables that chain off them statically import
  `governance-snapshot.json` / `coverage-ledger.json`, which are generated and
  git-ignored. Running the suite without first running `prebuild:snapshot` +
  `prebuild:coverage` makes those tests fail to resolve the module. CI generates
  both files before the test step, so Dashboard Gates stays green and the full
  suite passes once the data exists. If those specific tests fail locally, run
  the two generators first — do not diagnose it as a regression on `main`.
- **The format gate is blocking and unforgiving.** `format:check` is a Dashboard
  Gates step: any file under `src/**/*.{ts,vue,css,json}` that does not satisfy
  Prettier reds the entire job — and therefore every open PR. This happened when
  the WP-241 `hankoClient.ts` + test were committed without passing Prettier;
  the gate stayed red until an `INFRA:` format-only commit fixed it
  (2026-07-09). Run `format:check` (or `format`) before committing.
- **Run every gate locally before committing.** The Dashboard Gates set is lint
  + typecheck + `test:coverage` + `format:check` + build. Passing only one or
  two locally still lets the job red on a check you skipped.
- **Self-contained, so contract drift is manual.** With no `@legendary-arena/*`
  imports, the dashboard cannot share engine/server types; any alignment between
  its live-fetcher response shapes and the real server contracts is maintained
  by hand.
- **Dark mode is the default.** A missing / unrecognized `la-dashboard-theme`
  localStorage value renders the dark Aura palette, not light.

## Code Touchpoints

- [`package.json`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/package.json) in bb-studio-dashboard — scripts
  (`dev` / `build` / `typecheck` / `test` / `test:coverage` / `format:check`)
  and the dependency stack.
- [`src/router/index.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/router/index.ts) — routes and
  the `isAuthenticated`-only guard (WP-241 / D-24004).
- [`src/services/mocks.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/mocks.ts) — mock
  factories and the `fetch*` alias exports that switch on `liveMode`.
- [`src/services/analyticsLiveFetchers.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/plugins/legendary-arena/services/analyticsLiveFetchers.ts)
  — `isLiveModeEnabled()`, the single LIVE-flip predicate.
- [`src/auth/hankoClient.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/core/auth/hanko/hankoClient.ts) — the
  broker-confined Hanko wrapper (only `@teamhanko/*` importer).
- [`src/main.ts`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/src/main.ts) — PrimeVue/Aura theme, ECharts
  registration, synchronous initial-theme application.
- bb-studio-dashboard's generic adapters (`scripts/build-adapters.mjs`; they replaced `build-governance-snapshot.mjs`),
  `build-coverage-ledger.mjs` — the two build-time data generators.
- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) — the Dashboard
  Gates job (§3c).

## Data Files

- `src/data/governance-snapshot.json` — **generated, git-ignored**
  (`build-governance-snapshot.mjs`, reads `git log`).
- `src/data/coverage-ledger.json` — **generated, git-ignored** (build-time copy
  of the hero mechanic ledger).
- `src/data/in-play-hollow-baseline.json` — **committed** effect-coverage
  baseline.
- `src/config/infraCostBudgets.ts`, `src/config/revenueDeductions.ts` — cost /
  revenue-deduction configuration.
- `src/data/buildRoadmap.ts` — the vision/roadmap source data.

## Open Questions

- **No site-analytics platform is wired yet.** Until one is (e.g., Cloudflare
  Web Analytics / Plausible for traffic, Search Console for SEO), threshold
  widgets stay in no-data or mock mode and mock-mode-first remains the default
  posture. See the *Open Questions* in
  [`dashboard-operating-system.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/dashboard-operating-system.md).
- **Which feeds show real data in production** depends on each widget's server
  route, not only the build. The live-mode pair (`VITE_USE_MOCKS` /
  `VITE_API_BASE_URL`) is set from the instance's `live.apiBaseUrl` in bb-studio-dashboard (D-24690);
  check the widget's freshness badge rather than assuming a page is showing
  real data.

## References

- [`docs/dashboard-operating-system.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/dashboard-operating-system.md) in bb-studio-dashboard
  — the daily operating-system design (phases, Priority Action, status model).
- [`docs/build-vision-and-roadmap.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/build-vision-and-roadmap.md) in bb-studio-dashboard,
  [`jarvis-command-center.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/jarvis-command-center.md),
  [`code-checks-and-balances.md`](https://github.com/barefootbetters/bb-studio-dashboard/blob/main/docs/code-checks-and-balances.md)
  — companion app design docs.
- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) — Dashboard Gates
  (§3c) and its blocking check set.
- [DECISIONS.md](../docs/ai/DECISIONS.md) — D-24004 (routing gates on
  `isAuthenticated`), D-20601 / D-24003 (LIVE-flip seam + bearer-token auth),
  D-11202 (server requires `Authorization: Bearer`).
- [Profile Login](profile-login.md) — the player-facing Hanko auth stack this
  dashboard's broker pattern mirrors.
- [Operational Health Checks](operational-health-checks.md) — the sibling
  operator-probe scripts.
- [Wiki Viewer](wiki-viewer.md) — how to author, preview, and publish ewiki
  pages like this one.
- [Card Effect System](card-effect-system.md) — the source of the coverage
  ledgers `/coverage` renders.
- [Debug Effects](debug-effects.md) — the per-card effect-debugging entry point
  and the proposed `/debug/effects` view.
