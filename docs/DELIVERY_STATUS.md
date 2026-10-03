# Delivery status and prioritized closeout

Status date: 2026-09-27. This is the implementation/acceptance ledger for the
[September 18–21 design scope](plans/2026-09-27-weekend-design-scope.md), the later
[September 22 contract package](plans/2026-09-22-design-package.md) and
[autonomous capability roadmap](plans/2026-09-22-autonomous-capability-product-roadmap.md).
The [current progress and live track](plans/2026-09-27-implementation-progress-and-live-track.md)
orders their remaining work. [FRONTEND_INTENT.md](FRONTEND_INTENT.md), the
[workstation spec](dashboard-design/2026-09-20-unified-workstation-spec.md), and
its [implementation plan](plans/2026-09-20-unified-reversing-workstation.md)
remain the frontend requirements and implementation references within that program.
Requirements being documented or source code being present is not delivery.

## Match-review frontend and backend — 2026-09-27

Match-review is implemented in source across the workstation, the static
`/dashboard` window and the full app: token- and selection-bound decisions, a
pending HTTP 202 response, a two-step confirm before sending a decision, and
select-all for the current page. Every UI now pages the review queue by match
ID; the old score-ordered cursor is refused by name instead of being misread.

This is staged, synthetic qualification only, not a mounted-consumer check.
Backend: 90 tests passed and 3 were skipped (no native `clang`, so the
compiler-backed consumer half is not qualified). Frontend: 23 tests passed and
`tsc --noEmit` is clean. The mounted consumer on port 8080 is blocked: no
process owns 8080 in this session (see the 8080 diagnosis below), so none of
this was exercised in a browser. The Vite bundle under `static/react/` predates
this work and is stale; it needs to be rebuilt from current sources before the
optional Vite app can show any of it. The hand-written `static/workbench-app.js`
has no behavior tests of its own; only `node --check` (syntax) and the parallel
TypeScript logic, which `tsc` covers, back it.

**2026-09-28 flag, not resolved:** this section reports 90 tests passed and 3
skipped, and other 2026-09-27 sections report further test runs (23 frontend
tests, `tsc --noEmit` clean), while Phase 15 adapters and other units remain
open. This tension is with the test moratorium
(`docs/plans/2026-09-21-loop-charter.md` §6b, 2026-09-21: no tests are created
or run until the plan, design and diagrams are fully completed and built to
completion). Needs an explicit decision: was the moratorium lifted, scoped to
the SDD build units only, or is this a breach — not resolved here.

Packaging status is separate from this frontend work: the `.18` overlay is in
qualification (built from the accepted `.16` wheel plus checkpoint fixes; it
excludes match-review and frontend changes). `.16` remains the accepted wheel.

## Cross-place and weekend export qualification — 2026-09-27

The subsequent [D3 destination-isolation receipt](verification/2026-09-27-d3-destination-scope.md)
records accepted `.16`: conflict demotion is scoped to the actual destination
binary, with an explicit phase0.4 basis revision and retained phase0.3 history.
Its affected installed selection passed 32 cases and independent final artifact
review approved. Historical rows were not repaired or rebaselined; universal direct
mutator basis enforcement and live activation remain open. This quick matching
correctness prerequisite precedes the larger watch-continuation implementation.

The [living ledger](plans/2026-09-27-implementation-progress-and-live-track.md#accepted-admission-active-implementation-cross-place-continuation)
records the cross-place repair of address-only receipts and direct recipient
writes. All three placement entry paths now use the reviewed candidate admission
source. Repair3 passed 24 affected source cases, and a separate actual native
negative/replay case passed; earlier attempts and failures remain recorded. The
`.15` wheel passed **203 installed checks** and independent final artifact review
approved its bounded scope; the [receipt](verification/2026-09-27-cross-place-admission.md)
retains exact artifact hashes, earlier attempts and evidence classifications. No live propagation
was run. Its first constant-leaf provider does not establish general variant/ABI
compatibility or recipient source acceptance.

Continuous watch remains unfinished: the current process-local 128-key limit has
no automatic successor/cursor mechanism. Durable failure budgets, bounded epochs
and uninterrupted output ownership across session-cleared generations are the next
required increment. `.15` is a bounded safety increment, not completion of this
workstream. The [weekend unit ledger](plans/2026-09-27-weekend-unit-delivery.json)
now enumerates all 193 original D/U identifiers. Delivery starts unverified and
advances only on scoped evidence; D1/D9 have the first partial evidence entries,
without inheriting historical checkmarks as completion.

The same ledger now records a source-qualified Phase 12 U87–U90 audit: the v1
exporter and legacy header path are partial prerequisites, while the aggregate v2
bundle, generated Lua and readiness/v1 outputs remain open. The header producer
requires exact-layout improvements. These findings preserve the full weekend
scope and are not test or runtime acceptance claims.

## Native package-verifier ownership — 2026-09-27

The [native ownership receipt](verification/2026-09-27-native-verify-ownership.md)
records the bounded `recover.verify-package` output-tree and native compiler
lifecycle contract. Actual child metadata, environment, compiler and selected
input/output checks qualify the supported profile; release requires exact
executor/session evidence. Modern requests known never to have dispatched retain
durable proof through cancellation and restoration. Independent review corrected
both initial receipt durability and command-freeze cancellation races. All 139
affected source checks passed; the later test-only readiness correction passed
its two affected source cases. Both source review scopes and the fixture repair
are approved. The `.14` wheel passed all 139 installed checks and final independent
artifact review approved. General compiler/Wine/project/store
ownership, cross-version receipt migration and live activation remain open;
P0.3/D36 and M0 remain partial.

## Fresh source revalidation — 2026-09-27

The [fresh revalidation receipt](verification/2026-09-27-fresh-source-revalidation.md)
records an explicit offline restart route using the existing supported compiler,
writer and matching-status consumer. Old audit JSON never restores authority.
A changed candidate is rejected while an independent sibling is freshly produced
and credited; later audit import still yields zero. The final new-module suite
passed 27 cases and independent source review approved. The `.13` wheel passed
the complete 60-case installed selection and independent artifact review approved. P0.4/RC-02 and M0 remain
partial; catalog/game-target qualification and durable trust without reexecution
remain open.

## Nested MCP dispatch accounting — 2026-09-27

The [nested MCP budget receipt](verification/2026-09-27-nested-mcp-budget.md)
records a distinct preparation-owned tool-call allowance, durable intent charging,
lease-bound private dispatch authority, revision controls and explicit exhaustion
projection in both frontends. Unknown effects survive later quota refusal; normal
transport wrappers do not invent uncertainty. Backend source checks passed 113
cases after correcting unresolved-effect replay with spare budget. Frontend checks
passed 38, full TypeScript and locked asset build passed, and UI review is approved.
Final backend re-review approved the correction; development wheel `.12` passed
all 113 installed checks and final artifact review approved. Shared
circuits, other usage dimensions and live activation remain open; this is partial
P1.1/M0 delivery.

## Qualified local output ownership — 2026-09-27

The [local-output ownership receipt](verification/2026-09-27-resource-claims.md)
records a source increment for the real ReAgent snapshot export action. It replaces
generic parameter-name inference with an explicit destination-tree contract,
binds execution to that path, checks overlapping paths across resource kinds and
retains unknown ownership across restart. Qualified executor clearance permits
automatic release. The receipt records focused product tests and independent
review status. The increment is packaged in `.12` with installed regression
coverage. Activation and general compiler/Wine/project/store lifecycle coverage
remain open; P0.3 and M0 remain partial.

## Scoped activity evidence — 2026-09-27

The [scoped activity-evidence receipt](verification/2026-09-27-live-evidence.md)
records the `.10` package: one selected target's recorded region bytes, historical
PE export witness and unavailable process-local contribution are visible in static
Explorer and React Explorer/Workstation Evidence. Source digests are freshly checked;
target/compile acceptance is not inferred. Selection/reset races, malformed siblings
and receipt-link scope were corrected after independent review. Eight backend checks
pass in source and installed package; 12 frontend checks, TypeScript and locked
production build pass. Serving activation and live browser qualification remain open.

## Effective-scenario operation identity — 2026-09-27

The [effective-scenario admission receipt](verification/2026-09-27-effective-scenario-admission.md)
records the first G3 subincrement in KotorPhasor. A generated-operation scenario now
pins its operation ID plus exact contract, target, deployed-script, fixture and runtime
digests; invalid, incomplete or noncanonical declarations are refused and the pin is
retained in `report.json`. Before `GameSession` construction, the CLI requires and
compares an operation-contract and generated hook pack. Explicit staged
script/fixture/runtime bytes are rechecked under staging. A canonical operation manifest
then holds a stable stage lock and creates a prepared lease before any staged-game mutation.
Owned, stale, malformed and quarantined predecessor records reject successor admission;
rejection cleanup cannot disturb a foreign game/session, and only the exact lease written
by the current session can be transitioned during teardown. The receipt records the terminal offline suite and exact
source hashes. Actual game/process ownership reconciliation and a live mutation receipt
remain open, and no game/harness scenario ran. This is partial G3 preparation, not M1
acceptance.

## Generated native-operation contract — 2026-09-27

The [generated-operation receipt](verification/2026-09-27-generated-operation-contract.md)
records the `.11` package and paired KotorPhasor parser/runtime increment. A
model-scale operation can now be exported only after raw-image digest and byte-bound
adapter-role checks; the runtime reader preserves selected pack identity and adapter
keys, and the native model adapter consumes the admitted generated role addresses.
The compiled profile still separately supplies its ABI/layout guards. No ABI call,
game/harness scenario, actor/world lifetime check, independent observation or
restoration ran. This is M2 preparation, not M1/M2 acceptance.

## Preparation admission accounting — 2026-09-27

The [preparation freshness and admission display](verification/2026-09-27-live-projection.md)
adds admission spending/uncertainty and retained-state freshness to static and React
views, rejects malformed/error snapshots and serializes static polling. Twelve focused
checks, TypeScript and an isolated production build passed after independent review.
The asset bundle is prepared with hashes; serving activation and live browser acceptance
remain open. This is partial delivery of the current usable live track.

The [objective admission receipt](verification/2026-09-27-objective-admission-accounting.md) records
durable preparation spending, explicit allocation revision and crash-boundary checks.
79 tests pass against source and installed wheel. This is partial P1.1 delivery;
nested provider spending and live consumer qualification remain open.

## Autonomous foundation implementation — 2026-09-22

The [observed source-contribution increment](verification/2026-09-27-source-contribution.md)
now traces a supported native compiler's COFF bytes through actual PE placement and
independent final-writer evaluation. Discarded/overwritten candidates earn zero credit,
and selected-function counters require exact database/binary/address/size binding.
The `.9` installed suite passed 149 tests after independent review; its wheel includes
the locked live-projection assets. This is a bounded relocation-free backend with
process-local trust. General linking, durable re-admission, game-target acceptance and
serving activation remain open.

The subsequent explicit build request authorizes product changes following the
[autonomous capability roadmap](plans/2026-09-22-autonomous-capability-product-roadmap.md).
Durable supervisor admission, preparation retry preservation, and content-based
verification reuse are implemented in existing paths. CLI/catalog controls and both
preparation views expose the changes. The [implementation receipt](verification/2026-09-22-autonomy-foundation.md)
records the exact software checks, package and remaining boundaries. This supersedes
the earlier design-only execution scope for these changes; it does not turn future
M1–M7 roadmap features or live recovery into delivered outcomes.

No server was listening on 8080 at source preflight. No service was launched or
replaced. Built packages have not been installed into a serving recovery process.

The next [quarantine and external-report increment](verification/2026-09-22-quarantine-and-provider-reports.md)
adds durable catalog resource reservations and unknown remote-outcome propagation,
with 126 focused checks passing against source and the installed development wheel.
Real pinned external-tool canaries now have separate receipts. Broader adapter,
reconciliation and native acceptance remain open in the session audit.

The [committed-release reconciliation/cache-export increment](verification/2026-09-22-reconciliation-and-cache-package.md)
adds qualified stale-reservation repair and a cached-evidence ReAgent input adapter.
The combined source and installed-wheel checks each passed 153 cases. Actual existing
cached evidence was consumed by pinned ReAgent, retaining unknown binary identity
and missing context. General uncertain-owner reconciliation and scientific acceptance
remain open. On 2026-09-26, the packaged wheel digest and all 15 recorded source members
were rechecked against current files without drift; all 110 obligations remain tracked.
There is still no 8080 listener, and no replacement service was started.

The [current-source binding increment](verification/2026-09-26-current-source-binding.md)
updates actual local-comparison producers, collection and ingestion so stale/name-only
coverage cannot certify edited source. 51 regression cases pass against source and
installed wheel. This is partial P0.4 delivery; semantic identity, linked contribution
and general downstream invalidation remain open.

The [database-consumer freshness increment](verification/2026-09-26-recovered-source-freshness.md)
persists nullable producer source digests and rechecks them in covered work-selection
and packaging paths. Restoration emits reused/unverified observations. 84 tests passed
against both source and installed development wheel on 2026-09-27. Full acceptance
and comprehensive downstream invalidation remain open.

The [target-local queue correction](verification/2026-09-27-target-local-recovery-selection.md)
prevents current donor source from automatically suppressing recipient work by logical
ID, and validates existing local source before already-successful counting. 87 tests
pass against source and installed wheel. Full recipient acceptance remains open.

The [target snapshot increment](verification/2026-09-27-target-snapshot-provenance.md)
records captured whole-image and region digests in the three local-comparison producers.
Cache entries no longer collide across roots sharing a slug. Seed-result reuse requires
matching image/region/source bindings. 100 source and installed-wheel tests pass; current
target-file verification and compiler closure remain open.

The [target-consistency ingestion increment](verification/2026-09-27-target-consistency-gates.md)
checks image/region content before promotion and rejects contradictory aliases. Seed
raw equality no longer accepts prefixes or normalized-only matches. 129 tests pass in
source and installed-wheel runs; intended-build identity and VA mapping remain unverified.

The [seed compile-input increment](verification/2026-09-27-seed-compile-input-basis.md)
requires a matching complete declared compiler/context/verifier basis for positive reuse.
Configured audit tests demonstrate reuse and invalidation; 140 tests pass against source
and installed wheel. Automatic dependency discovery and real compiler-profile qualification
remain open.

The [raw local-observation increment](verification/2026-09-27-raw-local-observations.md)
keeps ordinary artifacts raw, confines masked comparisons to diagnostics, and withdraws
owned positives after cache loss or dependency invalidation. Restoration republishes only
after the dependency is valid again. Its 67 focused cases pass against source and the
installed development wheel. This does not establish independent function identity or
linked-source contribution.

The [target-embedded PE export-identity increment](verification/2026-09-27-target-pe-export-identity.md)
adds a bounded independent witness for supported PE32/PE32+ named exports. It binds the
captured image, exact case-sensitive name, VA and raw region through ingestion, storage,
reporting and packaging. A false name over another export's identical bytes remains local
only. Its 124 focused cases pass against source and the installed development wheel after
independent review. Non-export identity, current-at-consumption checks, linked-source
contribution and whole-image acceptance remain open.

## Recovery design revision — 2026-09-22

The [design package](plans/2026-09-22-design-package.md) integrates the architecture
and hindsight reviews into recovery, task/acceptance, runtime and external-tool
contracts with synchronized editable diagrams. Completion here means document
coverage, mechanism consistency, explicit future falsifiers and independent design
review. It does not mean product code, adapters, recovered outputs or runtime proof.

The earlier out-of-scope requirements declaration is now a
[documentary integration proposal](plans/2026-09-22-external-validation-design.md).
At that design-only stage, no installation or runtime demonstration was performed.
The later authorized implementation increments above supersede that stage for their
explicitly recorded checks. They do not establish live recovery or game-runtime
acceptance. Existing implementation evidence below retains its original date and scope.

The [failure prevention and recovery refinement](plans/2026-09-22-failure-prevention-and-recovery-contracts.md)
extends this design with explicit responses for the historical incidents and
failures of the coordinator, storage, detection and repair paths themselves. The
resilience diagram and UI failure-state contract are design artifacts. Their
presence does not establish deployed self-healing or measured optimality.

## Evidence boundary

Completed in documentation only:

- The current correction is explicit: deliver both a complete static HTML/CSS/JS
  alternative on8080 and an optional full Vite application (default5174 and
  packageable at `/react/`) over shared backend/state semantics.
- Recovery operations remain exclusively on the existing8080 service. No new
  server, port, recovery scheduler or state owner is authorized.
- The consolidated F01-F28 scope, conflicts/supersessions, acceptance scenarios,
  and archive/source limitations are recorded in `FRONTEND_INTENT.md`.

Observed by bounded source review, but not runtime-accepted:

- The inspected runtime routes static `/dashboard` separately from packaged
  `/react/`; packaged assets existed when inspected. Presence is not execution,
  currency or parity proof.
- The delivery investigation found different runtime and isolated roots. Commit
  `7b3ff60` now mounts WorkstationApp in the isolated source and reconciles its
  missing native dependencies. Task1 parameter storage (`a6bbe36`) has source
  review approval. Task2 and its stale-navigation/hidden-editor lifecycle fixes
  are source-reviewed at `275d50a`; neither React task is deployed or accepted
  in the browser. App/AtlasApp are not mounted by the reconciled entry.

Verified bounded delivery, not whole-workstation acceptance:

- The static job-activity correction in `275d50a` was selectively activated on
  NVMe. A Playwright reload retained the exact K1 selection, kept the duplicate
  Functions widget absent, and no longer announced historical completions.
  Only measured work totals produce determinate progress. The served asset was
  inspected after polling; server PID616810 and existing job50f7fc81e7ab remained
  unchanged. Two session-state PUTs occurred; no recovery POST was observed.
- Standalone hot-reload package `inplace-hotreload` exists independently under
  `$HOME/inplace-hotreload`; its `0.1.0` wheel SHA256 is
  `6e65fbacd1bed118b2118dc6a4a2485049c7175aa12da3b82b55837e5185abca`.
  Installed metadata and the live in-process engine were inspected. This does
  not promise migration of active frames, native code or incompatible class
  layouts, and is not a PyPI publication or fresh behavioral reload receipt.

**2026-09-28:** a process now owns 8080 again (PID observed at capture time,
in-process hot reload, NVMe runtime tree), correcting the "no process owns
8080 in this session" statement above for that date. This does not by itself
mean the 2026-09-27 match-review UI work has now been exercised in a browser;
that still needs its own dated observation. Also landed as source, uncommitted
at the time of that observation: add-to-project upload-staging/identity fix,
indexed shard-folder placement fix, Honest Save As, and new CLI save-as/save
commands qualified by an 11-case acceptance matrix (all pass) including a real
reversing-tool open of the converted 32-program project; receipt:
`cli-qualification/save-as-20260928/ACCEPTANCE.md` (machine-local). No package
or installed-artifact evidence exists for any of this yet.

Still open: end-to-end parity, the current max-C ZIP, runtime-reuse proof,
distributed worker flow, optional Vite runtime acceptance, and fresh whole-image
recovery proof. The historical `k1gog_byteaccurate_build.zip` is not a current
max-C source archive. Existing compiler-owned source must reach a safe snapshot
boundary before export; cancel is not pause.

Runtime update after that observation: server616810 disappeared for an unknown
reason, while compiler701843 survived. After checking startup had no eligible
preparation/batch/inventory work, the exact NVMe server was restored as1102130;
Playwright confirmed healthy and the same selected K1 corpus. Existing history
projection observes the surviving process as running but non-cancellable. It is
not a reattached controllable job, and its retained log is not fresh progress.
No overlapping recovery was submitted. Durable child-output/ownership and
resource admission remain an explicit closeout item, not a reason to overwrite
the live compiler or fabricate completion.

## Actionable delivery checklist

These IDs track delivery dependencies, not recovery priorities. STRATEGY remains
the sole recovery ordering authority; this is not another priority-zero gate.

| ID | Delivery action | Evidence required to close |
|---|---|---|
| Delivery 0 | Reconcile executing, canonical and isolated source/build identities; preserve live owners and durable state. | File/revision/loaded-module and process-owner receipt; reviewed selective-transfer list. |
| Delivery 1 | Keep `/dashboard` complete as the static alternative; reconcile the optional Vite root around WorkstationApp without App/AtlasApp auto-prepare behavior. **2026-09-28: superseded.** Per the 2026-09-28 directive, "reconcile the optional Vite root around WorkstationApp" is superseded: Vite is not reconciled around the static surface's app root but built as a fundamentally different real-time workstation; static instead reconciles toward the Ghidra-guide CodeBrowser layout (7-slice spec). | Source review plus explicit proof that selecting/browsing cannot admit recovery. |
| Delivery 2 | Unify project/logical-entity/concrete-build selection, navigation, compatibility links and stale-response rejection across both alternatives. | Real reload/back/forward/deep-link/target-switch interactions with preserved identity and no duplicate work. |
| Delivery 3 | Deliver the corpus-first Code Browser, Compare, Recovery and Evidence workflows, all guide/KotORXID inventory rows, and genuine target-bound editing. | Requirement-to-live-evidence matrix; unsupported backend gaps named rather than represented by inert controls. |
| Delivery 4 | Connect one backend-owned start/pause/resume flow and evidence-bound actual-work events; remove routine manual stage launch controls. | Owner transitions, safe pause/resume, reconnect/failover and inspected entity/diff/event evidence; no fabricated progress. |
| Delivery 5 | Package and activate safely without replacing live state: static8080 independently useful, packaged `/react/` current, optional standalone5174 validated only when separately authorized. | Installed-artifact hashes/revision, atomic asset handoff, desktop/narrow real interactions for each claimed mode, and shared-state parity. |
| Delivery 6 | Close broader requested outcomes: durable project import/merge/export, max-C and byte-accurate variants, runtime reuse, distributed contribution, collaboration/CI, hot-reload packaging and reporting integrations. | Outcome-specific live/artifact receipts; current authorization for any external post or publication. |
| Delivery 7 | Claim a recovered build only after current STRATEGY terminal acceptance. | Fresh complete source/toolchain build, object evidence, exact-placement relink and whole-file comparison for that exact build/variant. |

## Source traceability limits

`FRONTEND_INTENT.md` defines every shorthand key it uses (D1-D2, H1-H3,
C1-C9, P1, A1 and R14). Both H3 source locators were subsequently resolved and
their duplicated originating request is explicitly identified. The coverage
section records bounded scans, giant-record and missing pasted-text gaps.
Treat those remaining gaps as open provenance work, not unnamed
evidence or proof that all prior conversations were exhausted. New recovered
requirements must be added to the consolidated ledger with an explicit source
and supersession decision; do not create another competing intent document.
