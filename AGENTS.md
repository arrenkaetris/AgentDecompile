# AGENTS.md

See [README.md](README.md) for project overview, [USAGE.md](USAGE.md) for CLI and env vars, [STRATEGY.md](STRATEGY.md) for product direction, [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, and [src/CLAUDE.md](src/CLAUDE.md) for architecture details. Plans hub: [docs/plans/README.md](docs/plans/README.md). Solutions hub: [docs/solutions/README.md](docs/solutions/README.md).

```mermaid
flowchart TD
  readme[README] --> usage[USAGE]
  usage --> agents[AGENTS.md]
  agents --> srcClaude[src/CLAUDE.md]
  agents --> skills[skills/README.md]
```

## Documented solutions

`docs/solutions/` — documented solutions to past problems (MCP/Ghidra integration, analysis gate, CLI agents, workflows), organized by category with YAML frontmatter (`module`, `problem_type`, `component`, `tags`). Relevant when implementing or debugging in those areas; search by module or tag before changing `src/agentdecompile_cli/`.

`CONCEPTS.md` — shared domain vocabulary (entities, named processes, status concepts) for this project. Relevant when orienting to the codebase or discussing domain concepts such as substrate vs matching recovery.

**Agent-native audit (2026-05-24):** [docs/audits/2026-05-24-agent-native-audit.md](docs/audits/2026-05-24-agent-native-audit.md) — scored MCP/CLI/GUI parity review; P1 follow-ups in [docs/residual-review-findings/impl-agent-native-audit-c2bc.md](docs/residual-review-findings/impl-agent-native-audit-c2bc.md). Patterns: [docs/solutions/architecture-patterns/agent-native-mcp-patterns.md](docs/solutions/architecture-patterns/agent-native-mcp-patterns.md).

## Recovery integration

This repo is the **only** active recovery cwd. Capabilities from the upstream donor checkout fold in here; do not keep a parallel product surface. See [docs/UPSTREAM_DONOR_ARCHIVE.md](docs/UPSTREAM_DONOR_ARCHIVE.md): the donor checkout is read-only—do not run `source-parity-one-shot` or rematch jobs there.

Package: `src/agentdecompile_recovery/` plus companion scripts under `scripts/`.

Current integrated entrypoints:

- `agentdecompile-corpus` → `agentdecompile_recovery.corpus.cli:main` (main multi-binary pipeline)
- `agentdecompile-recover` → `agentdecompile_recovery.cli:main`
- `agentdecompile-reconstruct` → `agentdecompile_recovery.frontdoor:main` (`corpus` subcommand delegates)
- `scripts/decomp-cli.sh` → recovery/source-parity helper front door

Corpus contract and stages: [docs/CORPUS_PIPELINE.md](docs/CORPUS_PIPELINE.md). Living plan: [docs/plans/2026-08-30-corpus-semantic-pipeline-living-plan.md](docs/plans/2026-08-30-corpus-semantic-pipeline-living-plan.md). Add binaries with `agentdecompile-corpus add-binary`; do not hardcode product stems. First priority is linking one STABS/DWARF donor project to a complete executable. Do not claim completion from the `/dashboard` or `/atlas` pages on the MCP HTTP server.

## Operating rules (kotorxid/swkotor recovery)

This corpus is mature, not greenfield — there is extensive completed recovery on disk and in DBs. Before doing recovery work:

1. **Discover before you produce; reuse is the default, regeneration is opt-in.** Inventory what already exists first — `db/kotorxid.sqlite` (`recovered_function`, `reuse_candidate`, `identity`), `db/ghidra_knowledge.sqlite` (decompiled C cache), `output/binaries/<slug>/source/verified_c` (byte-exact files), warehouse audit JSON — and import/bind it. Never run ghidra-bulk/permuter/analysis from scratch until you confirm the result isn't already recovered. Do not re-analyze a program that already has Ghidra analysis.
2. **Follow the documented cross match pipeline** (STRATEGY.md), don't invent one: Ghidra-first → compile-gate → cross-place by `logical_id` → byte-exact (verify → permuter → LLM/Mizuchi last). Byte-exact is relocation-aware (objdiff), never raw bytes. Metadata/labels/comments/structs/STABS merge bidirectionally per field, strongest source wins.
3. **One operator surface: the 8080 dashboard.** The kotorxid 8791/8173/3000 dashboards are retired. Drive the workbench UI via Chromium/Playwright over CDP (system chromium; bundled Playwright browser is absent). Point the runtime corpus DB at `kotorxid.sqlite`; bind loaded `.gpr` projects to the recovered `binary_id` via `program_binding` when a known-recovered binary shows 0 recovered source.
4. **Act, don't ask** when a set goal makes the next step obvious and authorized; launch long jobs in the background rather than requesting permission.
5. **Session working data on NVMe** (`$HOME/...`, `/tmp` tmpfs), never the external-drive HDD.

Fast recovery dump (AgentDecompile only): see [docs/CRITICAL_PATH.md](docs/CRITICAL_PATH.md) — `agentdecompile-reconstruct … --resume --dump-source DIR`. Default reconstruct runs PyGhidra enrich-decompile before source generation (`--skip-enrichment` to opt out). Never claim match without objdiff 0; never promote byte-emitters into `verified/`. Profiles are format/stem-derived (PE vs ELF); do not hardcode product binaries into recovery defaults.

**Source recovery must be self-contained.** A run that is supposed to produce source (decompile, synthesize, match, or dump) should write its own inventory, facts, and match receipts in that execution. Do not skip those stages and point at leftover `target/` files, old dumps, or backfilled JSONL. Flags like `--resume`, match cache, and `--dump-source-only` exist for operators doing incremental work — not for agents to avoid running the pipeline. When the task is to obtain source, run the producing stages (or `--force-rematch` if rematch is the point).

**One-shot perf (U1–U5 done):** [docs/plans/2026-07-24-perf-recovery-one-shot-living-plan.md](docs/plans/2026-07-24-perf-recovery-one-shot-living-plan.md) — backlog only: G14–G16. Update that plan’s progress section after substantial recovery-perf changes.

The imported code expects a repo-root `scripts/` tree and root-relative `target/` outputs. Preserve that layout while the integration is being consolidated; do not silently rename or relocate the script surface without updating `src/agentdecompile_recovery/`.

## Cursor Cloud specific instructions

Environment setup, env-var reference (auto-match-propagate, auto-checkin, max-analysis-tier), local server startup, session/proxy behavior, and lint/test/build commands: see the **agentdecompile-server-env** skill (`skills/agentdecompile-server-env/SKILL.md`, same file under `.agents/skills/`). Skills catalog: [skills/README.md](skills/README.md). VS Code/Copilot scan [`.agents/skills/`](.agents/skills/).

## Naming Conventions

When generating or suggesting names for symbols, variables, parameters, fields, types, or constants during reverse engineering work, apply these conventions consistently:

| Identifier kind | Convention | Example |
|---|---|---|
| Local variables | `camelCase` | `itemCount`, `saveBuffer` |
| Global variables | `camelCase` | `gameState`, `playerStats` |
| Function parameters | `camelCase` | `charIndex`, `saveFilePath` |
| Classes and types | `CapitalCase` (PascalCase) | `SaveGameHeader`, `ItemRecord` |
| Structure fields | `snake_case` | `save_version`, `char_name` |
| Enum constants | `COBRA_CASE` (SCREAMING_SNAKE) | `SAVE_SLOT_EMPTY`, `ITEM_TYPE_WEAPON` |

Apply these conventions in:
- Decompiled pseudocode variable and parameter names produced by `decompile-function` or `execute-script`
- Symbol rename suggestions from `rename-function`, `rename-variable`, `rename-data-label`
- Structure and field names in `create-structure` / `edit-structure` tool calls
- Enum members defined via `create-enum` / `edit-enum`
- Documentation, comments, and analysis summaries that reference named symbols

When a name is ambiguous or cannot be inferred, prefer the convention that matches the identifier category above rather than leaving it in a raw mangled/numbered form (e.g., prefer `slotIndex` over `local_8` for a loop counter).

## Learned User Preferences

- Source-producing recovery runs must be self-contained: run decompile/match/synth in the current execution, or use `--force-rematch` when rematch is intended. Do not pass off prior `target/` artifacts or backfilled JSONL as this run's output.
- After a merge or vague “continue”, infer the next slice from `STRATEGY.md`, open plans, and `docs/residual-review-findings/`; implement and open the next PR without waiting for a detailed task (see `skills/lfg/SKILL.md` step 0).
- Do not block the agent's main shell on long proof drivers (e.g. `scripts/lfg_cmd_sequence.ps1`): start them in a separate process, tee output to `.lfg_run/lfg_cmd_<RunId>/driver.log`, tail logs in parallel, and avoid overlapping runs without stopping the prior driver and its MCP server.
- After fixing an issue, continue with the task without asking; run and verify, and if still broken fix and rerun until functional.
- Fix the underlying behavior so the same user commands work unchanged; do not only improve error messages or documentation.
- Complete implementations without placeholders; for features like export, provide fallbacks so the operation does not error or fail.
- Use the MCP server tools (e.g. user-agdec-http) for agentdecompile workflows rather than the CLI when both are available.
- Default to markdown (not JSON) for tool output; scale output detail by result count (few results = full detail, many = trimmed).
- Prefer supporting Ghidra server auth via headers or CLI args when possible, not only via process environment.
- When removing or renaming tests, update related docs (for example `CONTRIBUTING.md`, `tests/README.md`, `.cursor/plans`), helper scripts, and in-repo references so nothing still points at deleted modules.
- Prefer tests that exercise real `tools/call` handlers and response payloads over tests that only assert `tools/list` advertisement shape.
- After workbench/dashboard changes, restart the `:8767` test server (same `/tmp/wb-dogfood-fixes` env), then Playwright-verify and iterate before reporting. Do not click Restart/Shutdown in the UI.

## Learned Workspace Facts

Ghidra/MCP-server-specific gotchas (session semantics, JPype, tool routing, checkin/conflict flow), modification-conflict handling, tiered RE analysis routing, and MCP server debugging: see [src/agentdecompile_cli/CLAUDE.md](src/agentdecompile_cli/CLAUDE.md) — loads automatically when working in that package.
