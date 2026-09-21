---
title: Ghidra Native SDK - Plan
type: feat
date: 2026-09-08
artifact_contract: ce-unified-plan/v1
artifact_readiness: implementation-ready
product_contract_source: ce-plan-bootstrap
execution: code
status: living
---

# Ghidra Native SDK - Plan

**Target repo:** AgentDecompile (`native/`, `src/`, docs) plus an additive branch inside the `vendor/ghidra` submodule.

**Product Contract preservation:** authored in this plan. Recovery ladder plan stays `docs/plans/2026-09-08-0156-feat-recovery-pipeline-ladder-plan.md` and stays the STRATEGY `active_living_plan`. Source RFC and approved plan: `~/.claude/plans/rfc-and-implementation-structured-dongarra.md` (outside the repo).

This is a living plan. Work is in progress on several packages at once. Every box below is unchecked until the named verification has run. The Progress section records what has been verified and when.

## Goal Capsule

- **Objective:** Use Ghidra's own native SLEIGH and decompiler without a JVM in every worker. Export a program once from Ghidra as per-function decompiler savefiles plus a manifest. Re-decompile those savefiles with the native engine for option sweeps, engine-upgrade regression checks, and consumers that cannot host Java. Check native output against the Java decompile of the same program on the same engine version.
- **Authority:** `STRATEGY.md` (priority ladder unchanged), then this plan, then the RFC.
- **Stop when:** The merge gate passes. The differential harness reports 100% `match` on the declared supported set. The JVM-free smoke is green in a container with no JDK. The bench table exists and the plan quotes only what it shows.
- **Do not:** Change the AgentDecompile default decompile path. Move or rename any upstream source file. Claim performance before the bench table exists. Claim concurrency on a single native handle. Treat a Java/native mismatch as tolerance.
- **Execution profile:** Code, in a git worktree on `feat/native-sdk`. No push, no PR.

---

## Product Contract

### Summary

Ghidra ships a native decompiler and a native SLEIGH. No upstream build target links both into one library without libbfd, and the shipped `decompile` binary cannot replay the `<xml_savefile>` that `DecompileDebug` writes. This plan adds a standalone CMake build on an upstream-shaped branch, a small C ABI and process-isolated worker pool in `native/`, a Python exporter that writes one savefile per function, a differential harness that compares native C to Java C, and a bench harness that measures instead of assumes.

### Problem Frame

Facts established by reading the trees (all at tag `Ghidra_12.1.3_build`):

- `vendor/ghidra` was pinned to master (12.2-DEV) and referenced by nothing but `.gitignore`. Tag `Ghidra_12.1.3_build` exists in the module repo. Native work needs Java 21 and no Gradle.
- The hand `Makefile` is the only upstream description of a library with both SLEIGH and the decompiler (`LIBDECOMP_NAMES=$(CORE) $(DECCORE) $(EXTRA) $(SLEIGH)`, `Makefile:138`). It drags libbfd in unconditionally. There is no CMake upstream. Generated bison/flex parsers are committed.
- `DecompileDebug` captures every host query for one function into an `<xml_savefile>` (`xml_arch.cc:20`). Only a Makefile-built console binary can `restore` it (`consolemain.cc:218`). The capture is one-shot per function. `DecompInterface.java` nulls `debug` after each decompile (lines 169 and 822).
- There is no teardown in the native tree: `shutdownDecompilerLibrary()` is empty (`libdecomp.cc:59`), loaded translators live in the process-global `SleighArchitecture::translators` map (`sleigh_arch.cc:36`). XML, bison and flex parsing is not reentrant. Process isolation is the only correct concurrency model at this commit.
- AgentDecompile decompiles through single-threaded `DecompInterface` loops. `ParallelDecompiler` has zero uses in AgentDecompile code. The one measured baseline is 8621 functions in 342 s at 4 threads via `ghidrecomp` (`docs/plans/2026-07-24-perf-recovery-one-shot-living-plan.md`, Baseline table).
- Capability singletons self-register from static initializers (`xml_arch.cc:23` and peers). A plain static archive drops them; the library target must link whole-archive.
- `ghidra_process.cc` installs a `SIGSEGV` handler that calls `_Exit(1)` (`ghidra_process.cc:513-523`). It must never be linked into the SDK.
- At the tag, `ghidra.util.Lock` (`Ghidra/Framework/Project/src/main/java/ghidra/util/Lock.java`) is the exclusive `acquire()/release()` lock. The read/write variant exists only on master.

### Decisions locked (user-confirmed)

1. **Placement: hybrid.** Upstream-shaped additive files on branch `native-sdk/cmake-standalone` inside `vendor/ghidra`. Everything else in a new `native/` tree in AgentDecompile plus Python glue under `src/`.
2. **Engine pin: `Ghidra_12.1.3_build`.** Move the submodule to the tag. Install the Ghidra 12.1.3 release as the Java oracle. PR base is master later; a CMake source-manifest check against the Makefile makes that rebase mechanical.
3. **Scope: P00–P05 and P07 now.** P06 in Python over JPype. P08–P11 and X01 stay unchecked backlog (see Deferred backlog).
4. **Git: PR-sized slices on `feat/native-sdk`** in a git worktree so unrelated dirty files stay untouched, and on `native-sdk/cmake-standalone` inside the submodule. No push, no PR.

Upstream `CONTRIBUTING.md` binds the submodule branch: smallest reasonable change (line 41), no repackaging or renaming without prior authorization (line 44), squash with issue number (line 60), no self-generated binaries (line 64), extra scrutiny for AI-assisted code (line 35). The upstream branch adds files only and never moves a source.

### Honest-cost statements

These hold for v0 and are repeated wherever the feature is described:

- **Export requires one Java decompile per function.** The manifest carries `export_requires_java_decompile: true`. There is no JVM-free export in v0.
- **JVM-free applies to replay.** Replaying savefiles, lifting bytes, and the batch tool run without Java. Loading a program from a binary still needs Ghidra.
- **No performance claim until the bench table exists.** The only measured number is the 8621 / 342 s / 4 threads baseline above. `k_star` (the export break-even) is reported from the table or as `never`, not assumed.
- Savefiles are plain XML. Their size per function is not yet measured; the manifest records `total_bytes` and the plan quotes it only after a run. Compression is v1.

### Requirements

**Upstream subtree (P01)**

- R1. A standalone CMake build produces a library with both SLEIGH and the decompiler, without libbfd by default, from unchanged upstream sources.
- R2. A manifest check compares CMake's source list to the Makefile's and fails on drift, at configure time and as a ctest.
- R3. The subtree configures, builds, and passes its tests in a container with no JDK (R01 in the RFC).

**Session and ABI (P02, P03)**

- R4. A C99 ABI (`gnsdk_*`) exposes init, session create, load image or open snapshot, disassemble, lift, decompile, cancel, diagnostics, and destroy. Every struct is size-tagged. Every status code lives once in `native/conformance/status_codes.json`.
- R5. One live session per process. A second create returns `GNSDK_BUSY`. No concurrency on any handle is claimed.
- R6. Hard errors poison the session, not the process. Signals kill the process; the supervisor handles that.

**Snapshot (P04)**

- R7. The exporter writes `manifest.json`, one `functions/<addr>.xml` per function, and the Java C oracle for the same decompile, using the one shared option configurer (`_configure_decompiler_for_program` in `src/agentdecompile_cli/mcp_utils/decompiler_util.py`).
- R8. The exporter refuses a program with an open transaction and marks `revision.stale` if the modification number changes during export.
- R9. Replay reads only the snapshot directory. Output is canonicalized by whitespace rules only and classified; `mismatch-content` is a bug.
- R10. Engine parity is asserted: manifest `engine.sig_*` equals the native pair, and native `source` starts with `Ghidra_12.1.3_build`.

**Pool and batch (P05)**

- R11. Workers are separate processes spawned with `posix_spawn`, bounded by rlimits and, when available, a cgroup v2 memory cap. Deadline escalates `SIGUSR1` then `SIGTERM` then `SIGKILL`.
- R12. No orphans: parent death kills workers; the test suite ends with `pgrep -f gnsdk-worker` empty and the tmpdir clean.

**Java-side batch (P06 over PyGhidra)**

- R13. `decompile_functions(...)` drives Ghidra's `DecompilerConcurrentQ` from Python with a private thread pool and disposes every callback. Existing callers are untouched. Never-decompile-twice holds through `pending_addrs()`.

**Bench (P00)**

- R14. Every lane holds the same function list, options hash, and timeout. Rates are computed over the intersection of completed sets. The table is refused on completion drift.

**Consumers and CI (P07, P11 slices)**

- R15. Python `gnsdk` (ctypes) and Rust `gnsdk` (bindgen) consumers share the status table and never import `agentdecompile`.
- R16. CI runs build-test, JVM-free smoke, asan, rust, and differential lanes. The default AgentDecompile test path stays green with no native build present.

### Key Decisions

- Process isolation first. (session-settled: user-directed. Chosen over in-process threads because the parsers are not reentrant and there is no teardown.) Governs R5, R6, R11.
- Whole-archive INTERFACE target for `ghidra::decomp`. (Chosen over a plain archive because capability singletons self-register from static initializers and are dropped otherwise.) Governs R1.
- v0 snapshot is the existing `<xml_savefile>`, one per function. (Chosen over a new schema so the exporter reuses `DecompileDebug` unchanged.) Governs R7, R9.
- Canonicalization is whitespace-only. Any widening is recorded in a `docs/solutions/` entry first. Governs R9.
- ctypes, not nanobind, for the v0 Python binding. (No compiler, no per-interpreter wheel, repo stays pure Python.) Governs R15.
- Never resize Ghidra's shared "Parallel Decompiler" pool; use a private pool. Governs R13.

### Key Flows

- F1. Export: `python -m agentdecompile_recovery.native_snapshot export <binary|project> --out <dir> [--addr ...|--all] [--timeout-s N]`. Writes manifest, savefiles, oracle C. Covered by R7, R8.
- F2. Replay and diff: `python -m agentdecompile_recovery.native_snapshot replay <dir>` then `diff <dir>`. Report at `<dir>/differential/{report.json,report.md,diff/}`. Covered by R9, R10.
- F3. JVM-free batch: `gnsdk-batch --sleigh-home DIR --snapshot <dir> --output results.jsonl`. One JSONL record per `ok` function. Covered by R11, R12.
- F4. Java batch: `python -m agentdecompile_recovery.corpus.cli decompile-batch --threads N`. Writes into the existing `ctext` sqlite. Covered by R13.

### Acceptance Examples

- AE1. Covers R3. Given `registry.fedoraproject.org/fedora:44` with no JDK, when the upstream subtree is configured, built, and tested, then ctest is green and `ldd` on every binary matches no `libjvm|libjava|libjli|libjawt`.
- AE2. Covers R9, R10. Given the committed `tests/fixtures/native_snapshot/test_x86_64` snapshot, when replay and diff run, then `match == ok_count` and zero `native-crash`.
- AE3. Covers R5. Given a live session, when a second `gnsdk_session_create` is called in the same process, then the status is `GNSDK_BUSY`.
- AE4. Covers R12. Given the pool test suite, when it finishes, then `pgrep -f gnsdk-worker` prints nothing.
- AE5. Covers R14. Given two lanes with different completed sets and `--max-completion-drift 0`, when the report runs, then it prints `REFUSED (completion mismatch)` and exits 3.
- AE6. Covers R16. Given no native build, when `uv run pytest -m unit` runs, then it is green.

### Success Criteria

- 100% `match` on the declared supported set (`x86:LE:64:default`, style `decompile`) for `test_x86_64`.
- Agreement on the shipped `sleigh` binary recorded, every non-match classified, none `native-crash`.
- JVM-free smoke green in a JDK-less container.
- Bench table exists under `agentdecompile-native-out/bench/` with `export_requires_java_decompile` and `k_star` stated.
- Default path unchanged: unit tests and ruff green with no native build.

### Scope Boundaries

**In scope:** WP0–WP11 below.

**Deferred:** see Deferred backlog.

**Outside this product's identity:** replacing Ghidra's project format or loaders; a second decompiler; rewriting upstream C++.

---

## Planning Contract

### Assumptions

- The `.venv` pyghidra (3.0.2), the system pyghidra (3.1.0), and the tree's (3.2.0) share the API surface this plan uses (`pyghidra.start()`, `pyghidra.open_program(..., analyze=True)`).
- The 12.1.3 release ships `sleigh` and `decompile` ELF binaries that are redistributable and present on every runner; they serve as real-C++ bench corpora.
- Memory budget on this host is tight: ninja `-j6` while spec compilation runs; never run AARCH64 or x86-64 spec builds concurrently with a JVM lane; `free -g` before each heavy step.
- `/home` is small, so builds, snapshots, and bench outputs go under the external-drive volume (`agentdecompile-native-out/`, gitignored by the existing `agentdecompile*/` rule).

### Layout

```
$REPO (worktree .claude/worktrees/native-sdk, branch feat/native-sdk)
  vendor/ghidra @ Ghidra_12.1.3_build, branch native-sdk/cmake-standalone
    Ghidra/Features/Decompiler/src/decompile/cpp/CMakeLists.txt         (new)
    Ghidra/Features/Decompiler/src/decompile/cpp/cmake/{GhidraDecompSources,CheckMakefileManifest,SleighCompileSpecs,NoJvmCheck}.cmake,
      GhidraDecompilerConfig.cmake.in, README.md, smoke/{sleigh_smoke.cc, expected/*.txt}   (new)
  native/
    CMakeLists.txt, CMakePresets.json, cmake/, README.md
    sdk/{include/gnsdk/gnsdk.h, src/...}      C ABI + session layer (C++20) over unchanged upstream
    worker/                                   gnsdk-worker (framed stdin/stdout protocol)
    pool/                                     gnsdk_pool library (posix_spawn supervisor)
    tools/                                    gnsdk-batch, gnsdk-selftest, fake-worker
    tests/{sdk,worker,pool}, fuzz/, conformance/status_codes.json
    python/gnsdk/                             ctypes + subprocess client, separate package, JVM-free
    rust/{gnsdk-sys,gnsdk}                    bindgen + safe wrapper + two examples
    bench/{fixtures/src, fixtures/build.sh, corpora.json, environment.json}
  src/agentdecompile_recovery/native_snapshot/{__init__,manifest,exporter,cli,canonical,replay,differential,bench,procstat}.py
  src/agentdecompile_cli/mcp_utils/parallel_decompile.py
  scripts/bench_native_sdk.py
  tests/test_native_*.py, tests/test_parallel_decompile_*.py, tests/test_gnsdk_ctypes_errors.py, tests/fixtures/native_snapshot/test_x86_64/
  docs/plans/2026-09-08-2330-feat-ghidra-native-sdk-plan.md (this file), docs/brainstorms/2026-09-08-ghidra-native-sdk-requirements.md
  .github/workflows/native-sdk.yml
  agentdecompile-native-out/                  gitignored: snapshots, bench results, built fixtures
```

Build dirs: `native/build/<preset>`. Ghidra 12.1.3 runtime: `$HOME/ghidra-install/ghidra_12.1.3_PUBLIC`. `.gitignore` traps: `vendor/*` is ignored with `!vendor/ghidra` negated; anything matching `agentdecompile*/` needs a negation; `native/` and the two `src/` packages are committable as is.

### Contract files (frozen first)

`native/sdk/include/gnsdk/gnsdk.h`, `native/worker/protocol.hpp`, `native/conformance/status_codes.json`, and the manifest schema `agentdecompile.native-snapshot/v0`. Agents on disjoint directories write these before anything that depends on them.

### Sequencing

WP0 before everything. WP1 before WP3 (needs `ghidra::decomp` and `ghidra_specs`). WP4 contract before WP5; WP5 before WP6. WP2 before WP9's console replay. WP8 can start against 12.1.2 until 12.1.3 lands. WP10's Java batch API has no native dependency. WP11 bindings wait for a frozen header and `libgnsdk.so`. Every WP ends with a code-quality review of its diff; WP3 and WP6 also get a security review (process spawning, rlimits, cgroups, file paths from JSON).

---

## Implementation Units

Status legend: a box is checked only after the named verification ran and its output was recorded in Progress.

### WP0. Pin, branches, runtime (P00 part 1)

- [ ] Worktree `.claude/worktrees/native-sdk` on `feat/native-sdk` starts from master.
- [ ] `vendor/ghidra` checked out as a linked worktree of the module repo (no second clone) on branch `native-sdk/cmake-standalone` at `Ghidra_12.1.3_build`; pointer move committed.
- [ ] Ghidra 12.1.3 release installed; SHA-256 checked against the release page.
- [ ] `uv pip install "$GHIDRA_INSTALL_DIR/Ghidra/Features/PyGhidra/pypkg"` into `.venv` (matches `test-headless.yml`).
- [ ] Versions recorded in `native/bench/environment.json`.
- **Verification:** `git -C vendor/ghidra describe --tags --abbrev=0` prints `Ghidra_12.1.3_build` (plain `describe --tags` gains a `-N-g<sha>` suffix once `native-sdk/cmake-standalone` has commits); `grep application.version $GHIDRA_INSTALL_DIR/Ghidra/application.properties` prints `12.1.3`; `pyghidra.start()` against 12.1.3 works.
- **Note:** `git submodule status` in the worktree may report the linked worktree as uninitialized. That is expected and belongs in `native/README.md`.

### WP1. Upstream-facing standalone CMake (P01 core)

Owner: upstream subtree only.

- [ ] `CMakeLists.txt` with `cmake_minimum_required(3.24)`, `project(GhidraDecompiler VERSION <from application.properties>)`, namespace `ghidra::`, options `GHIDRA_DECOMP_*`.
- [ ] Object libraries per Makefile group; archives `sla` (= `LIBSLA_NAMES`) and `decomp_archive` (= `LIBDECOMP_NAMES` minus `bfd_arch loadimage_bfd`); `decomp` as an INTERFACE target linking `decomp_archive` whole-archive plus zlib.
- [ ] Executables `sleigh_compiler`, `decomp_console`, `decomp_test`.
- [ ] Options `LOCAL_ZLIB`, `BFD`, `CONSOLE`, `TERMINAL`, `CPUI_DEBUG`, `SANITIZE`, `BUILD_TOOLS`, `BUILD_TESTS`, `SPEC_PROCESSORS`, `CXX_STANDARD` 11 with Gradle's flags, `INSTALL`. `TERMINAL`, `CPUI_DEBUG`, `LOCAL_ZLIB` are PUBLIC (they change class layout).
- [ ] Install and export `GhidraDecompilerConfig.cmake`; config exports `_SLA_FORMAT_VERSION` (parsed from `slaformat.cc`, `FORMAT_VERSION = 4` at the tag).
- [ ] `CheckMakefileManifest.cmake -P` parses the Makefile groups, computes `EXTRA` like `Makefile:100`, fails with `only-in-Makefile` / `only-in-CMake` lists; runs at configure and as ctest `manifest_matches_makefile`.
- **Verification:** all targets build; `ctest -R 'manifest|unittests'` green; `LOCAL_ZLIB=ON` and `CONSOLE=OFF` variants build; `cmake --install` plus a small `find_package(GhidraDecompiler)` consumer builds; `nm libdecomp_archive.a` shows no `GhidraCapability` symbols.

### WP2. Specs, smoke test, no-JVM proof (P01 completion)

Owner: upstream subtree.

- [ ] `ghidra_sleigh_compile_specs(...)` runs `sleigh_compiler` per `.slaspec` and lays out `<sleigh-home>/Ghidra/Processors/<P>/data/languages/` as `SleighArchitecture::scanForSleighDirectories` (`sleigh_arch.cc:572`) walks it.
- [ ] `sleigh_smoke <sleigh-home> <case>` for x86-64, ARM Thumb, AArch64 with hand-reviewed expected files; `decomp_smoke --check-capabilities`.
- [ ] Datatests: configure-time scan of `datatests/*.xml` selects the subset whose `arch` is covered by the compiled processors; ctest `decomp_datatests` and `decomp_unittests`.
- [ ] R01: ctest `no_jvm_linkage` (`ldd` / `readelf -d` must not match `libjvm|libjava|libjli|libjawt`), `no_jvm_runtime` (`env -i PATH=/usr/bin HOME=/nonexistent LANG=C sleigh_smoke ...`), and a documented podman build plus ctest in `registry.fedoraproject.org/fedora:44` with no JDK.
- **Verification:** `ctest -R 'smoke|capability|datatests|no_jvm'` green; podman run green.

### WP3. Session lifecycle and C ABI (P02, P03)

Owner: `native/sdk`, `native/CMakeLists.txt`, presets, `native/tests/sdk`, `gnsdk-selftest`.

- [ ] `gnsdk.h` frozen (pure C99, `gnsdk_` / `GNSDK_` prefix, size-tagged structs).
- [ ] `gnsdk_init(sleigh_home)` once per process; same home again is a no-op; a different home returns `GNSDK_STALE`. `gnsdk_shutdown` is a state transition, not a teardown.
- [ ] One live session per process; second create returns `GNSDK_BUSY`.
- [ ] States `CREATED`, `CONFIGURED`, `READY`, `BUSY`, `POISONED`, `DESTROYED`. Reset per function mirrors `IfcDecompile::execute`; reset per program is destroy plus create.
- [ ] Error mapping: `LowlevelError` in a request stays `READY`; init or restore failures poison; `bad_alloc` poisons and the worker exits 4 after replying; signals kill the process.
- [ ] Status classes per `native/conformance/status_codes.json`. Version info: abi triple, `sla_format_version`, `ghidra_version`, `source` = `git describe --tags` of the vendor tree at configure (must start with `Ghidra_12.1.3_build`), `build_flags`.
- [ ] Cancel: checkpoints before followFlow, perform, and print; optional in-loop action hook behind cap bit `CANCEL_IN_ACTION_LOOP`. Hard wall-clock is the supervisor's job.
- [ ] Boundary rules: every export `noexcept`; upstream included through one `upstream.hpp` with `-isystem`; never `using namespace ghidra`; `-Werror` only on `gnsdk*` targets.
- [ ] `gnsdk-selftest`: init, list languages, decompile smoke bytes, print version and caps.
- **Verification:** ctest `lifecycle_repeat`, `lifecycle_program_change`, `lifecycle_second_session_busy`, `lifecycle_partial_init`, `lifecycle_exception_paths`, `lifecycle_after_shutdown`, `abi_*` green.
- **Not claimed:** concurrency on any handle, thread-safety after init, TSan.

### WP4. Protocol codec, fake worker, pool test skeleton

Owner: `native/worker/protocol.*`, `native/tools/fake_worker.cpp`, `native/tests/{worker/protocol_roundtrip.cpp,pool}`.

- [ ] `protocol.hpp` frozen: 24-byte LE header (`GNSK`, major 1, minor 0, kind, flags, payload_len, request_id); JSON payload unless RAW; `HELLO` / `HELLO_ACK` negotiate `max_frame` and `max_image_bytes`; equal major required.
- [ ] Kinds: `HELLO, HELLO_ACK, OPEN_RAW, OPEN_SNAPSHOT, DISASM, LIFT, DECOMPILE, CLOSE_SESSION, CANCEL, PING, BYE` and `RESULT, ERROR, PROGRESS, PONG`. In-flight cancel is `SIGUSR1`. stderr is diagnostics only.
- [ ] `fake-worker --misbehave {hang, hang-ignore-term, die-midframe, oversize, bad-magic, garbage-stderr, slow-reply, eat-memory, exit-4, reply-wrong-id, honor-cancel}`.
- [ ] `pool_*` tests written now, `DISABLED` until WP6.
- **Verification:** ctest `protocol_roundtrip` green; fake worker exercises every misbehave mode.

### WP5. `gnsdk-worker` (P05 part 1)

Owner: `native/worker/main.cpp`, `native/tests/worker/worker_e2e.cpp`.

- [ ] `--sleigh-home DIR [--max-frame N] [--rlimit-as BYTES] [--rlimit-cpu SECS]`; `PR_SET_PDEATHSIG` then parent check; self-applied rlimits; `SIGPIPE` ignored; `SIGUSR1` cancels; `SIGTERM` cancels, finishes the reply, exits 0.
- [ ] Exit codes: 0 clean, 2 protocol, 3 poisoned, 4 resource, 5 init, 6 stdout failure.
- **Verification:** `worker_e2e`: HELLO, OPEN_RAW, DECOMPILE, BYE; then SIGUSR1 mid-request yields `cancelled` and the worker serves the next request.

### WP6. `gnsdk_pool` and `gnsdk-batch` (P05 part 2)

Owner: `native/pool`, `native/tools/gnsdk_batch.cpp`.

- [ ] `Supervisor(Config{...})` with `posix_spawn`, one `poll()` thread, `pidfd_open` plus `SIGCHLD` reaper.
- [ ] cgroup v2 hard cap only when `cgroup.subtree_control` is writable; else advisory rlimits and `hard_memory_cap=false`. README documents `systemd-run --user --scope -p Delegate=yes`.
- [ ] Bounds: in-flight equals live workers; queue by count and bytes; results buffered to an outstanding cap then dispatch stalls.
- [ ] Deadline ladder: `SIGUSR1`, then `SIGTERM` after `cancel_grace`, then `SIGKILL` after `term_grace`. Status mapping and retry rules per the RFC (crash once, protocol_error once, resource never, timeout never by default, always on a fresh worker).
- [ ] Orphans: PDEATHSIG, destructor SIGKILL plus reap, startup sweep of dead-pid tmpdirs and cgroup dirs.
- [ ] `gnsdk-batch --sleigh-home DIR [--workers N] [--timeout 60s] [--mem 4G] [--cgroup-mem 4G] [--tmpdir DIR] (--input jobs.jsonl | --snapshot <dir>) --output results.jsonl [--version]`. Exit 0 if all jobs reached a terminal status, 1 supervisor failure, 2 bad input.
- **Verification:** ctest `pool_kill9_worker`, `pool_parent_death`, `pool_slow_consumer`, `pool_truncated_frame`, `pool_oversized_frame`, `pool_enospc`, `pool_fd_exhaustion`, `pool_cancel_ladder`, `pool_stderr_flood`, `pool_cgroup_optional`; behind `GNSDK_HAVE_SPECS`: `pool_real_decompile_x86`, `pool_real_timeout`. After the suite: `pgrep -f gnsdk-worker` empty, tmpdir clean.

### WP7. Sanitizers, fuzzing, presets, native README

Owner: `native/fuzz`, `native/tests/lsan.supp`, `native/README.md`, presets.

- [ ] Presets `debug`, `relwithdebinfo` (default), `asan`, `ubsan`, `fuzz` (clang).
- [ ] Fuzz targets `fuzz_frame_decode.cc`, `fuzz_sleigh_disasm.cc`, `fuzz_pcode_lift_context.cc` with seed corpora; ctest `fuzz_smoke_*` with `-runs=1000`.
- [ ] Shared-lib variant `gnsdk_shared` with hidden visibility; ctest asserts only `gnsdk_` symbols are exported.
- [ ] `native/README.md`: build, presets, R01 proof, cgroup note, the linked-worktree submodule note, what is not claimed.
- **Verification:** `asan` and `ubsan` presets green; `nm -D --defined-only libgnsdk.so | grep -v ' gnsdk_' | wc -l` prints 0. TSan not built, not claimed.

### WP8. Snapshot exporter (P04 producer)

Owner: `src/agentdecompile_recovery/native_snapshot/{__init__,manifest,exporter,cli}.py`, `tests/test_native_snapshot_*.py`, `tests/fixtures/native_snapshot/test_x86_64/`.

- [ ] Layout: `<dir>/manifest.json`, `functions/<addr16>.xml` (overlay: `<space>__<addr16>`), `oracle/<addr16>.c`, `oracle/<addr16>.json`, `options.xml`. Timed-out functions renamed `.partial.xml` and excluded.
- [ ] Per run: refuse if a transaction is open; record `getModificationNumber()` before and after; mark `revision.stale` and exit non-zero on change. Style other than `decompile` refused in v0.
- [ ] Per function: skip `external`, `thunk`, `no_body`, `unsupported_name`; hold the program lock (`ghidra.util.Lock.acquire()/release()`, exclusive at the tag); re-arm `ifc.enableDebug(File)` every time; `decompileFunction` with a `TimeoutTaskMonitor`; classify `ok` / `timed_out` / `error`.
- [ ] Manifest schema `agentdecompile.native-snapshot/v0` with `export_requires_java_decompile: true`, producer, program, engine (`sig_major`, `sig_minor`, `sla_format_version`, `java_sla_sha256`), options (`sha256`, `simplification_style`), capabilities, revision, counts, `total_bytes`.
- [ ] CLI: `python -m agentdecompile_recovery.native_snapshot export <binary|project> --out <dir> [--addr ...|--all] [--timeout-s N]`.
- [ ] Commit the resulting 3-function `test_x86_64` fixture snapshot for JVM-free jobs.
- **Verification:** unit tests (schema round-trip, required keys, stale flag, overlay naming) green; integration with `GHIDRA_INSTALL_DIR`: export `tests/fixtures/test_x86_64`, savefiles start `<binaryimage` then `<coretypes>` / `<specextensions>`, oracle C non-empty.

### WP9. Replay, canonicalization, differential harness (P04 validation)

Owner: `native_snapshot/{canonical,replay,differential}.py`, `tests/test_native_canonicalize.py`, `tests/test_native_differential_*.py`.

- [x] Path A `ConsoleReplayer(decomp_console, sleigh_home)`: per function `restore <xml>; load function <load_name>; decompile; print C; quit` with begin/end markers; one process reused for up to `--per-process 200` functions.
- [x] Path B `BatchReplayer(gnsdk_batch --snapshot)` parses WP6 JSONL.
- [x] `canonicalize(text)`: CRLF to LF, strip trailing whitespace per line, drop trailing blank lines, one final newline. Nothing else. `layout_collapsed()` only labels `mismatch-layout-only`; it never produces a match.
- [x] Classes: `match`, `mismatch-layout-only`, `mismatch-content` (with `diff/<addr>.diff`), `native-missing-dependency`, `native-error`, `native-timeout`, `native-crash`, `oracle-absent`.
- [x] Parity asserted: `manifest.engine.sig_*` equals native's pair (hard error); producer `ghidra_version` 12.1.3 and native `source` starts with `Ghidra_12.1.3_build` (hard error); `.sla` hash difference is a warning unless that language has any `mismatch-content`.
- [x] CLI subcommands `replay` and `diff`; report at `<dir>/differential/{report.json,report.md,diff/}`.
- **Verification:** unit tests green; integration with `GHIDRA_INSTALL_DIR` and `GNSDK_BUILD_DIR`: `test_x86_64` export, replay, `match == ok_count`, zero crashes; slow: the shipped `sleigh` binary, all functions, agreement recorded and pinned as `expected_agreement`.

### WP10. Batch decompile over PyGhidra (P06) and bench harness (P00 part 2)

Owner: `src/agentdecompile_cli/mcp_utils/parallel_decompile.py`, `decompile-batch` subcommand in `corpus/cli.py`, `native_snapshot/{bench,procstat}.py`, `scripts/bench_native_sdk.py`, `native/bench/**`, related tests.

- [ ] `decompile_functions(program, functions, *, threads, timeout_s=60, options_configurer=None, on_result=None, monitor=None) -> BatchSummary` over `DecompilerConcurrentQ` with a private `GThreadPool` and `@JImplements` of `QCallback` and `BasicFactory` into a `CachingPool`. Results drained on the caller's thread through a bounded queue. `try/finally` disposes queue, pool, and thread pool.
- [ ] Read-only: refuse if a transaction is open; `stale` if the modification number changed; no lock held across the batch.
- [ ] `python -m agentdecompile_recovery.corpus.cli decompile-batch --threads N` writes into the existing `ctext` sqlite via `decompile_text.persist_text` and `pending_addrs()` so never-decompile-twice holds. MCP tool deferred.
- [ ] Bench lanes, one fresh JVM per lane: `serial`, `parallel` (N in 4, 8, 11), `ghidrecomp` (own row, `includes_analysis: true`), `export`, `native-console`, `native-batch`.
- [ ] Corpora in `native/bench/corpora.json`: `tiny` (`tests/fixtures/test_x86_64`, `tests/fixtures/elf/tiny_i386.elf`), `fixtures` (built by `native/bench/fixtures/build.sh`, `SHA256SUMS` committed), `sleigh` and `decompile` (the shipped 12.1.3 ELF binaries), `arm64-slice` (`tests/fixtures/test_arm64`; no aarch64 cross compiler on this host).
- [ ] Held constant: function list, options hash, timeout. Rates over the intersection of completed sets. `REFUSED (completion mismatch)` with exit 3 on drift beyond `--max-completion-drift` (default 0).
- [ ] Metrics: `wall_s`, `fn_per_s`, `cpu_s` (JVM plus descendants), `p50/p95/p99_ms`, `rss_hwm_mb`, `jvm_heap_max_mb`, child count high-water. `k_star = T_export / (T_java_parallel_best - T_native_best)` or `never`.
- [ ] Output `agentdecompile-native-out/bench/<ts>-<corpus>/{bench.json,bench.md}` with a "held constant" block.
- **Verification:** `tests/test_parallel_decompile_unit.py` (dispose on exception, backpressure, stale), `tests/test_parallel_decompile_integration.py` (threads=2; C text byte-equal to serial; JVM child `decompile` process count returns to baseline), `tests/test_native_bench_report.py` (intersection rule, refusal exit code, `k_star never`).

### WP11. Native Python and Rust consumers, conformance, CI, docs

Owner: `native/python/gnsdk`, `native/rust`, `native/conformance`, `.github/workflows/native-sdk.yml`, docs, `tests/test_gnsdk_ctypes_errors.py`.

- [ ] Python `gnsdk` package (ctypes, no deps, py >= 3.10): `_lib.py` loader (`GNSDK_LIBRARY_PATH`, then alongside package, then `find_library("gnsdk")`; error lists paths tried), `_abi.py`, `errors.py` generated from `status_codes.json`, `session.py` (context manager, not thread-safe, refuses `api_major` mismatch), `batch.py` (subprocess client for `gnsdk-batch`, no shared lib needed, never imports `agentdecompile`).
- [ ] Rust workspace: `gnsdk-sys` (bindgen on `gnsdk.h`, `GNSDK_LIB_DIR`), `gnsdk` safe wrapper (`Session` is `!Send + !Sync`; `Drop` destroys), examples `lift_bytes.rs`, `consume_batch.rs`.
- [ ] Conformance: `status_codes.json` single source; C ctest, `test_status_table.py`, `status_table.rs`; version negotiation tests assert `source` starts with `Ghidra_12.1.3_build`.
- [ ] CI `native-sdk.yml`: `build-test`, `jvm-free-smoke` (`debian:bookworm-slim`, `! command -v java`, replay the committed fixture snapshot), `asan`, `rust`, `differential` (Ghidra install steps copied from `test-headless.yml` with `version: "12.1.3"`), `macos` (`workflow_dispatch` only). `native/python/gnsdk` added to the ruff path in `test-unit.yml`. `tests/conftest.py` gains a `gnsdk_build_dir` fixture that skips without `GNSDK_BUILD_DIR`.
- [ ] Docs: this plan and its row in `docs/plans/README.md`; `docs/brainstorms/2026-09-08-ghidra-native-sdk-requirements.md`; STRATEGY track "Native decompiler tier (JVM-free replay)". Still to write by the owning agents: one short README/USAGE subsection with the `export` and `diff` commands; a Tier 1 line in `src/agentdecompile_cli/CLAUDE.md` section 20 and `skills/tiered-re-analysis/SKILL.md`; `native/README.md`; upstream `cpp/cmake/README.md`. `docs/solutions/tooling-decisions/native-decompiler-replay-differential.md` only after the first passing differential run.
- **Verification:** `tests/test_gnsdk_ctypes_errors.py` green; `cargo test` green; all CI lanes green on the branch; `python3 scripts/validate-frontmatter.py` passes on each new doc.

---

## Merge gate (end-to-end verification)

1. `cmake --preset relwithdebinfo && cmake --build --preset relwithdebinfo && ctest --preset relwithdebinfo` green; `asan` and `ubsan` presets green.
2. Upstream subtree alone: configure, build, ctest green here and inside `registry.fedoraproject.org/fedora:44` with no JDK (R01). `manifest_matches_makefile` also run once against master's Makefile to record the delta for the eventual rebase.
3. `gnsdk-selftest`, `gnsdk-batch --snapshot`, and the Python `gnsdk.batch` client run under `env -i`; `strace -f -e execve` shows no `java`.
4. Differential: 100% `match` on the declared supported set (`x86:LE:64:default`, style `decompile`) for `test_x86_64`; agreement on the `sleigh` binary recorded; every non-match classified; none `native-crash`.
5. Pool fault matrix green; `pgrep -f gnsdk-worker` empty and tmpdir clean after the suite.
6. Bench report under `agentdecompile-native-out/bench/`; completion-equality checks passed; this plan quotes only what the table shows and states `export_requires_java_decompile` and `k_star`.
7. AgentDecompile default path unchanged: `uv run pytest -m unit` and `uv run ruff check --no-fix src/ tests/` green with no native build present; `uv run pytest -m integration tests/test_parallel_decompile_integration.py` shows the child process count back to baseline.

Milestones: M1 upstream subtree builds and its ctest is green in the JDK-less image; M2 differential passes on `test_x86_64`; M3 pool fault matrix green with no orphans; M4 bench table with all lanes on the `sleigh` binary; M5 bindings and JVM-free smoke green.

Commit slices on `feat/native-sdk`, each message carrying the test command and result: (1) pin and worktree, (2) upstream CMake core, (3) specs, smoke, no-JVM, (4) sdk and lifecycle, (5) protocol and worker, (6) pool and batch, (7) sanitizers, fuzz, presets, (8) exporter and fixture snapshot, (9) replay and differential, (10) PyGhidra batch API and corpus stage, (11) bench and results, (12) Python and Rust consumers and conformance, (13) CI, docs, STRATEGY track.

---

## Risks & Dependencies

- **gcc 16 warnings from `-std=c++11` upstream sources.** Never `-w` upstream; `-isystem` on our side.
- **ODR:** `__TERMINAL__`, `CPUI_DEBUG`, `LOCAL_ZLIB` must stay PUBLIC. Static init order is safe only with static linking (one copy of each registry).
- **Spec compile time and memory.** x86-64 and AARCH64 each take minutes and a lot of RAM on this host. Keep the default processor set small; cache `sleigh-home` in CI by vendor commit.
- **Cancel hook may drift upstream.** Capability bit plus `pool_real_timeout` pass either way.
- **Java `getC()` vs native `print C` layout may differ systematically.** Reported as `mismatch-layout-only`, never silently normalized.
- **Savefile completeness is per decompile.** JVM and Dalvik are marked unsupported.
- **Exclusive `Lock` at the tag serializes export with any mutator.** Acceptable for a quiescent program; documented.
- **pyghidra API surface** limited to what 3.0.2, 3.1.0, and 3.2.0 share.
- **Host memory.** A prior `git submodule update --init` clone was SIGKILLed on this host. Do not clone the submodule again; the linked worktree avoids it.

---

## Progress

Dated deltas. Newest first. A delta names what was verified and how; it does not check boxes above unless the named verification ran.

### 2026-09-20 (Ghidra-only compatibility and prior-art audit)

- **Current continuation:** candidate remains `4258ca6dfd`, with no tracked worktree modifications; only the validation dependency symlink is untracked. `git diff --check` passes, and native implementation matches tested `d0ae0858ec` exactly (excluding README). Runtime retry 20725 is compiling Base; its compiler thread dump shows class-file reads, not a reported deadlock. No JUnit pass is claimed. Next: finish the seven integration cases, execute the prepared headless probe, then package the candidate-only local patch and report.
- **Recovery after reboot:** original integration session 84316 and its daemon/compiler PIDs are gone; host uptime confirms a recent reboot. No JUnit files exist, and the preserved log ends in Base compilation. Restarted the same runtime script with cached build outputs as session 20725, log `compat-java-runtime-retry.log`. This is a verified terminal interruption, not a restart due to observation timeout. No completed runtime gate is claimed.
- **Runtime continuation:** session 84316 remains live; a JDK thread dump shows JAR reads during Gradle dependency configuration, no deadlock reported. Prepared `run-headless-compat.sh` to build candidate launcher/application jars and x86 specs, run source-tree analyzeHeadless on the compiler-generated fixture, and require the two-call native decompilation marker. `bash -n` passes; not executed while the integration Gradle run is active. All headless projects/logs/caches remain external-drive-backed.
- **Legacy Gradle gates passed:** session 20439 exits 0, all 7 native/IP tasks execute in 14m44s. Both legacy Linux executables link and full module certification passes. Runtime script is now running in session 84316 (`compat-java-runtime.log`). Gradle/CMake SLEIGH files are byte-identical on three Toy samples when both use bundled zlib; default system-zlib compressed bytes differ but the checked decompressed payload is identical. Headless raw fixture + two-call DecompInterface script prepared locally, not yet run.
- **No-Java container gate complete:** session 57478 exits 0; candidate `4258ca6dfd` mounted read-only in Fedora 44 builds and passes CTest 14/14 in 116.59 s, including installed external consumer. Logs: `compat-candidate-no-java.log`, source/image/mount receipt `compat-container-identity.txt`. This reuses the retained build directory but rebuilt native sources and records actual image/source provenance. Native/IP Gradle session 20439 is actively compiling both legacy executables; runtime script remains queued, not started.
- **Runtime gate prepared, not run:** `ghidra-pr-review/run-runtime-compat.sh` invokes existing DecompilerTest + DecompilerCachingTest through Xvfb with explicit Toy spec compilation, requires the candidate native executable, and checks all 7 JUnit cases with zero failures/errors/skips. Shell syntax check passes. Native/IP Gradle session 20439 is still live; no overlapping invocation. Container session 57478 has installed its compiler dependencies, passed the no-Java command check, and begun native compilation.
- **Gradle progress:** dependency-equipped task discovery exits 0 after 17m49s. Started actual `:Decompiler:buildNatives :Decompiler:ip` offline, two workers (session 20439, `compat-gradle-native-ip.log`). No-Java container revalidation runs separately in session 57478 (`compat-candidate-no-java.log`), using isolated external-drive Podman storage and the current candidate mounted read-only. Both results pending; do not duplicate the Gradle run. Java/GUI integration checks follow after native/IP completion.
- **Local documentation repair:** `4258ca6dfd` corrects the console example to use `-s <language-directory>` rather than the test runner's root-directory flags, and documents omitted BFD/signature-analysis commands. Runtime probes exposed both distinctions; no engine changes. Gradle discovery has now reached root-project configuration (Java 25/Gradle 9.1/Linux x86-64), still awaiting its terminal result.
- **Latest completed gates:** exact-candidate bundled-zlib/console-disabled/Toy build and CTest exit 0, 8/8 tests in 46.53 seconds (`compat-candidate-variant.log`, session 97762 complete). Extended same-revision comparison passes: concat/forloop1 native XML savefiles restore and decompile identically in legacy/CMake consoles; both reject bitfields savefile with the same missing-bitfield-id error. That failure is explicitly recorded, not claimed fixed. Makefile console's additional `save signatures` registration also makes `save <filename>` ambiguous; no legacy parser edits made. Gradle discovery 38998 remains live (daemon 3522098); native/IP/Java gates still pending.
- **Latest validation pass:** moved only our completed Makefile binaries/object directories to retained `ghidra-pr-review/legacy-make.FoZsqs` so the full distribution IP scan sees no generated native artifacts. Both compiler/decompiler comparison helpers rerun successfully with those retained binaries. Historical bundled-zlib/no-console receipts were found to use the separate follow-up source tree; corrected their attribution. An exact-candidate bundled-zlib + console-disabled + Toy variant is now building/testing in session 97762 (`compat-candidate-variant.log`, two build workers). Gradle discovery session 38998 remains live with confirmed filesystem I/O waits; no duplicate Gradle run launched.
- **Latest landed evidence:** Makefile `decomp_opt` builds with the existing `BFDLIB='-lbfd -lzstd'` override; default linkage fails on this host's static BFD/Zstandard dependency (both logs preserved, no Makefile edits). New local `compare-decompiler-builds.py` reuses upstream concat, forloop1, and bitfields fixtures; all requested decompilations finish and full legacy/CMake console stdout is byte-identical (`compat-decompiler-comparison.log`, exit 0).
- **Partial:** first Gradle discovery exited 1 because the new worktree lacked `dependencies/flatRepo`. Reused the already prepared dependency directory via a local symlink; replacement session 38998 is live, Java client PID 3491739. These local validation artifacts are not upstream patch additions. Java/GUI runtime and full Gradle IP gates remain unverified.
- **Next:** finish the dependency-equipped Gradle discovery before launching native/IP/integration targets; retain failure receipts, then consolidate candidate-only PR text and local commits. The following entries retain prior progress and superseded process handles.
- **Latest repair and verification:** `9301d3ee20` adds 14 Decompiler certification-manifest entries required by existing distribution assembly. Executing the unchanged upstream `getIp` functions with Groovy reproduced 13 unrecognized added files against the original manifest and accepted all 16 against the repaired manifest (`compat-added-file-ip.log`, exit 0). The current patch is therefore 16 new files plus a necessary metadata update, not an additions-only change. Engine and existing API/protocol/build-rule implementations remain untouched.
- **New passing gates:** serialized Makefile `ghidra_opt` and `sleigh_opt` builds both exit 0. `compare-sleigh-builds.sh` verifies byte-identical outputs for toy64_be, toy64_le, and toy_builder_le from the legacy/CMake compilers using the same source revision (hashes in `compat-sleigh-comparison.log`). Refreshed standalone CTest passes 14/14 in 274.04 s, including installed consumer (`compat-ctest.log`). These cover selected compiler output, not yet decompiled C equality or GUI/headless runtime compatibility.
- **Still running:** Gradle task discovery, session 37026, daemon PID 3389300; confirmed alive and now executing the build after slow startup. Existing upstream `DecompilerTest`, `DecompilerPspecVolatilityTest`, and `DecompilerCachingTest` identified as representative runtime gates; `xvfb-run` is installed. Do not launch duplicate Gradle jobs while discovery is active. Subsequent lines preserve earlier progress chronologically.

- Scope is the upstream WP1/WP2 candidate; AgentDecompile implementation and the retained native-state/Java follow-ups are excluded. Candidate `fbc9201f33` remains based on `263160cf57db21a9e25f1e0a8bc42fde5b8824eb`.
- Added explicit no-migration compatibility requirements and primary prior-art references to the original RFC plan. Ghidra already reuses `DecompInterface` initialization and pools instances via `DecompilerCallback`; a JVM per native worker is not an inherent requirement. Caller-owned callbacks require disposal; lack of automatic disposal alone is not evidence of an upstream leak.
- Verified committed diff: 16 added files, no existing tracked file changes, whitespace check clean. Gradle names root native sources explicitly and Makefile wildcard discovery is nonrecursive, excluding added `cmake/smoke` mains.
- Started existing Makefile `ghidra_opt` build and offline Gradle task discovery with two workers. Exit/results remain pending. Makefile regenerated `grammar.cc` due checkout timestamps; this build-generated change must be restored and the final diff checked before any commit.
- New evidence ledger: `agentdecompile-native-out/ghidra-pr-review/COMPATIBILITY.md`. Existing standalone CTest evidence is not a blanket compatibility proof. Legacy runtime, same-revision output comparison, detailed external implementation comparison, and final candidate-only PR text remain outstanding. No publication performed.
- Follow-up: read all 16 candidate files and compared lifting-bits target/export/spec helpers. Committed the 21-line README compatibility/prior-art clarification as `2709e65740`. Source manifest check passed all nine groups/archive compositions and `git diff --check` passed. Restored the build-generated parser change using a patch; the only difference from tested `d0ae0858ec` is now documentation. First Makefile probe exited 0, but an accidentally overlapping rerun was terminated; a serialized forced grammar rebuild/relink is required before accepting its artifact. Gradle discovery and standalone CTest refresh are still running; handles/logs are recorded in the ledger. Proposed PR text exists locally in `PR-DESCRIPTION.md` and remains unready pending compatibility evidence.

### 2026-09-15 (full SDK resumption: retain and repair supervisor cleanup)

- **Local commit:** `dc20bc7` on `wip/native-sdk-local-agentdecompile`; no reset, push, or PR. An empty, unheld September 10 worktree `index.lock` blocked staging; preserved it at `/tmp/gnsdk-commit-uZP9sw/stale-index.lock` before retrying.
- **Landed in this slice:** user explicitly approved retaining and repairing the cleanup investigation, superseding the pre-existing staged removal. Replaced the startup sweep's dangling `strtol` end pointer with bounded `from_chars` parsing into `pid_t`, preserved matching regular files/symlinks, and used error-code iterator advancement. Worker slots now stay busy through retirement/replacement; status metadata and shared stderr have synchronized access. Shutdown rejects queued work, retains active request storage, and preserves the SIGUSR1/SIGTERM/SIGKILL escalation before reaping. Regression coverage includes stale-directory boundaries, two concurrent requests across mid-frame death/respawn, two stderr-flood workers with concurrent status queries, and active/queued shutdown plus restart for cooperative and termination-ignoring workers.
- **Verified:** rebuilt the RelWithDebInfo native tree with `cmake --build native/build/relwithdebinfo -j4`. Rebuilt the four changed regression executables under ASan, then ran `ctest --test-dir native/build/asan -R '^pool_(supervisor_smoke|queue_count|respawn_retry|stderr_flood)$' --repeat until-fail:10 --output-on-failure --timeout 30` with `TMPDIR=$PWD/agentdecompile-native-out/tmp`, `ASAN_OPTIONS=detect_leaks=1:strict_init_order=0`, and the existing `native/tests/lsan.supp`: all four passed ten times (40 executions, 20.06 seconds).
- **Full-suite attempt:** `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo --output-on-failure --timeout 120` passed 43/44 in 303.71 seconds. All pool/batch/worker regressions passed. Only `no_ghidra_process_symbols` timed out at 120 seconds. A separate bounded probe of the same archive with `/usr/bin/nm` instead of cached Linuxbrew `nm` showed `nm` in kernel `D` state at `blk_mq_get_tag`; this is disk-I/O evidence, not a symbol violation or a passing isolation gate.
- **Partial:** this is a WP6 repair, not completion of WP0–WP11. Cleanup remains empty-directory-only, and reaping is opportunistic rather than background SIGCHLD handling. Startup/retirement metadata uses the existing global mutex; ordinary requests still run in parallel. No ThreadSanitizer claim is made; the complete native suite is not currently green because of the symbol-scan timeout.
- **Next:** finish the outstanding WP6 background-reaping/cleanup requirements and reconcile the remaining package gates against their recorded evidence. Preserve the separate `eventual-pr/cmake-master` candidate and the pinned SDK engine/oracle boundary; no reset, push, or PR is authorized by this repair.

### 2026-09-15 (installed package regression automated)

- **Landed:** added `installed_consumer` to the Ghidra candidate's native top-level CTest suite when installation is enabled. It installs into a build-local prefix, copies the existing capability smoke source into a separate consumer project, resolves the installed config explicitly, builds against `ghidra::decomp`, and runs capability checks. No source include paths are injected into the consumer.
- **Verified / partial:** focused install test passed, followed by the full host Release suite (11/11, 34.90 seconds). This proves the exported target's includes, definitions, archive dependencies, and capability registration on this host. The prior container proof remains 10/10; the new install test and non-Linux platforms have not been validated there.
- **Next:** review the smoke temporary-offset normalization and exercise installed consumers with the remaining build variants before treating the candidate as ready for upstream review. Publication still requires explicit user approval.

### 2026-09-15 (eventual upstream PR rebased and proved on current Ghidra master)

- **Landed locally:** created the isolated Ghidra worktree `agentdecompile-native-out/ghidra-pr-master-20260915` on `eventual-pr/cmake-master` from current `origin/master` (`263160cf57db`, Ghidra 12.3), then replayed only the additive WP1/WP2 CMake commits without resetting or changing the 12.1.3 integration worktree. Current-master SLEIGH temporary offsets are normalized by first occurrence during fixture comparison, preserving alias relationships while avoiding false failures from allocator renumbering. The installed `ghidra::decomp` export now uses `$<TARGET_NAME:decomp_archive>` so downstream consumers receive the namespaced archive and its usage requirements. A probe of the optional BFD switch exposed platform-specific static transitive dependencies, so the unsupported switch was deleted; the upstream candidate now implements only its stated portable boundary, SLEIGH plus decompiler without libbfd.
- **Verified:** the host Release build passed `ctest --test-dir .../ghidra-pr-master-20260915-build --output-on-failure` 10/10. A separately configured installed-package consumer found `GhidraDecompiler`, compiled against the installed headers, linked `libdecomp_archive.a` whole plus zlib, and exited 0. `GHIDRA_DECOMP_LOCAL_ZLIB=ON` and `GHIDRA_DECOMP_CONSOLE=OFF` archive builds also passed.
- **Milestone M1 re-proved:** a cold Fedora 44 Podman container first asserted that `java` was absent, installed only `gcc-c++ cmake ninja-build zlib-devel`, configured and built current master at `-j4`, then passed all 10 CTests, including no-JVM linkage/runtime and the no-`ghidra_process` symbol gate. Build storage remained on the external-drive volume.
- **Partial:** the upstream-shaped candidate is locally validated but intentionally not pushed, published, or submitted. It remains a multi-commit development branch until maintainer dialogue establishes whether standalone CMake is welcome and what issue identifier/squash shape Ghidra requires.
- **Next:** review the final additive diff against current `CONTRIBUTING.md`, prepare proposed issue/PR text and a single-commit patch locally, then stop for explicit user approval before any public issue, push intended for review, or PR action.

### 2026-09-10 (WP6 batch workers now run concurrently)

- **Batch regression hardened:** `gnsdk_batch_parallel` now validates that every ordered JSONL row also has `status:"ok"`, so the test cannot pass on deterministic but failed engine rows. Verification passed with `TMPDIR=$PWD/agentdecompile-native-out/tmp`: `cmake --build native/build/relwithdebinfo --target gnsdk_batch_parallel --parallel 4`; `ctest --test-dir native/build/relwithdebinfo -R '^gnsdk_batch_parallel$' --output-on-failure -j1` passed 1/1; and the widened `ctest --test-dir native/build/relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_)' --output-on-failure -j1` passed 21/21.
- **WP6 queue admission implemented:** `Supervisor::request()` now has mutex/condition-variable admission around child slots. Concurrent callers are bounded by `Config::max_queue`, wait for an idle child only within the caller's timeout budget, mark the selected child busy under lock, and notify waiters when the request completes. The same admission path now accounts queued plus in-flight payload bytes against `Config::max_queue_bytes`, so the byte limit is an aggregate resource bound rather than only a per-request size check.
- **Queue regression added:** `pool_queue_count` covers a one-worker/`max_queue=1` pool rejecting a second concurrent request while the first is in flight, aggregate `max_queue_bytes` rejection while a first request is in flight, and a two-worker/`max_queue=2` pool completing two blocking fake decompile requests concurrently through separate workers. The existing `pool_queue_bytes` remains the single oversized-payload coverage.
- **Validated for queue admission:** `TMPDIR=$PWD/agentdecompile-native-out/tmp cmake --build native/build/relwithdebinfo --target pool_queue_count pool_queue_bytes --parallel 4` passed; `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo -R '^(pool_queue_count|pool_queue_bytes)$' --output-on-failure -j1` passed 2/2; and `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_)' --output-on-failure -j1` passed 21/21. A full native `ctest --test-dir native/build/relwithdebinfo --output-on-failure -j1` was attempted after the aggregate-byte tightening and reached the existing `no_ghidra_process_symbols` target, but the host again entered an uninterruptible filesystem wait inside the `nm` subprocess. This did not involve the changed supervisor or any `gnsdk-worker`, so the focused WP6 proof is authoritative for this slice while the earlier 44/44 full-suite receipt remains the most recent complete full-suite receipt before the aggregate-byte follow-up.
- **Validated under ASan for queue/batch regressions:** a fresh Clang AddressSanitizer preset build completed with `TMPDIR=$PWD/agentdecompile-native-out/tmp cmake --build --preset asan --parallel 4`, followed by `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --preset asan -R '^(pool_queue_count|pool_queue_bytes|gnsdk_batch_parallel|pool_supervisor_smoke)$' --output-on-failure -j1` passing 4/4 in 21.63 seconds. This rechecked the new queue count, aggregate queue-byte, supervisor smoke, and batch parallelism assertions under ASan after the relwithdebinfo gates.
- **WP6 batch exit-code split implemented:** `gnsdk-batch` now distinguishes malformed CLI/input/output (`BadInput`, exit 2) from supervisor infrastructure failures (`SupervisorFailure` and other unexpected exceptions, exit 1). Per-job native engine failures still remain terminal JSONL records and do not make the batch process fail, matching the plan's "exit 0 if all jobs reached a terminal status" requirement.
- **Exit-code regression added:** the `gnsdk_batch_parallel` CTest now also feeds malformed JSONL to the fake-backed batch executable and expects exit 2, then runs a test-only batch executable compiled with a nonexistent worker path and expects exit 1.
- **Validated for exit-code split:** `TMPDIR=$PWD/agentdecompile-native-out/tmp cmake --build native/build/relwithdebinfo --target gnsdk-batch gnsdk-batch-missing-worker gnsdk_batch_parallel --parallel 4` passed, and `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo -R '^(gnsdk_batch_parallel|gnsdk_batch_version|pool_supervisor_smoke)$' --output-on-failure -j1` passed 3/3. A broader `ctest --test-dir native/build/relwithdebinfo --output-on-failure -j1` was started after this patch, but the host entered an uninterruptible filesystem wait inside the existing `no_ghidra_process_symbols` `nm` subprocess; it was interrupted without leaving `gnsdk-batch` or `gnsdk-worker` processes, so this does not replace the earlier 43/43 full-suite receipt from the concurrency slice.
- **WP6 `gnsdk-batch --workers` semantics hardened:** `gnsdk-batch` no longer treats `--workers N` as a parsed-but-effectively-serial loop. The batch layer now starts up to `N` independent lanes, each with its own one-worker `Supervisor` and process-local native session, then atomically claims jobs and writes records back in the original input order. This preserves the native decompiler's one-session-per-process constraint while making batch replay concurrency real for both JSONL and snapshot-manifest inputs.
- **Regression added:** `gnsdk_batch_parallel` builds a test-only `gnsdk-batch-fake` against `fake-worker --misbehave=slow-reply`, feeds two JSONL jobs, verifies that `--workers 1` and `--workers 2` both preserve output order (`first`, `second`), and asserts the two-worker run is faster against the deliberately byte-slow replies.
- **Validated:** `TMPDIR=$PWD/agentdecompile-native-out/tmp cmake --build native/build/relwithdebinfo --target gnsdk-batch-fake gnsdk_batch_parallel --parallel 4` passed; `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo -R '^(gnsdk_batch_parallel|gnsdk_batch_version)$' --output-on-failure -j1` passed 2/2; `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo --output-on-failure -j1` passed 43/43; and `GNSDK_BUILD_DIR=$PWD/native/build/relwithdebinfo TMPDIR=$PWD/agentdecompile-native-out/tmp PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_native_batch_integration.py tests/test_native_replay_unit.py tests/test_native_snapshot_cli_unit.py -q` passed 8/8.
- **Full-corpus measurement after the change:** a refreshed shipped-`sleigh` benchmark was written at `<repo-root>-native-out/wp10-sleigh-bench/full-renormalized-workers4-20260910T182823Z/{bench.json,bench.md}` by reusing the pre-collected Java/export lane JSONL and carried-forward native-console lane, then measuring the new `native-batch --workers 4` lane. All lanes completed the same 3,061 functions with options SHA-256 `2e75caa0d92c9acf77937d919df8f0aa7754847884e41aeebf8640492fd32e28`. The workers=4 batch lane completed in 43.851s with `child_hwm=4`, `rss_hwm_mb=223.623`, and no completion drift. On this loaded host/corpus it was slower than the previous workers=1 native-batch observation (33.655s), so the evidence proves real concurrency and completion correctness, not a universal speedup claim. The report now names `native-console` as the best native lane and `k_star=0.6345431727710925`.
- **Still required:** this closes the misleading serial batch-worker behavior, but it does not claim the original async-pool design items (`one poll() thread`, explicit queued/outstanding backpressure, SIGCHLD reaper, startup sweep). WP6 should remain partial until those are either implemented or the RFC is amended to accept lane-level process supervisors as the intended design.

### 2026-09-10 (WP10 shipped-sleigh native-batch restored after attributed typegrp fix)

- **PyGhidra batch integration path fixed and re-run:** `tests/test_parallel_decompile_integration.py` now routes its live Ghidra project outside dot-prefixed checkout paths when the worktree lives under `.claude`, because `ProjectLocator` rejects any path element beginning with `.`. With `GHIDRA_INSTALL_DIR=$HOME/ghidra-install/ghidra_12.1.3_PUBLIC`, `_JAVA_OPTIONS=-Duser.home=$PWD/agentdecompile-native-out/java-home -Djava.io.tmpdir=$PWD/agentdecompile-native-out/tmp`, and `TMPDIR=$PWD/agentdecompile-native-out/tmp`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -m integration tests/test_parallel_decompile_integration.py -q` passed 1/1.
- **Default lint gate re-run:** `.venv/bin/ruff check --no-fix src/ tests/ native/python/gnsdk` passed after the integration-path change. The full no-native-build unit gate remains represented by the earlier 2,183-test receipt in this same Progress section; it was not rerun after this path-only integration fixture change because this host currently has one already-completed pytest process stuck in kernel `D` state during teardown.
- **Shared/Python/Rust consumers re-run:** `cmake --build native/build/shared --target gnsdk_shared --parallel 4` was up to date, `nm -D --defined-only native/build/shared/sdk/libgnsdk.so | ... | grep -v '^gnsdk_' | wc -l` reported `0`, `GNSDK_SHARED_LIBRARY=... GNSDK_SLEIGH_HOME=... GNSDK_LIBRARY_PATH=... PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 TMPDIR=... .venv/bin/python -m pytest tests/test_native_python_bindings.py tests/test_gnsdk_ctypes_errors.py -q` printed 10/10 passed, and `GNSDK_LIB_DIR=... GNSDK_SLEIGH_HOME=... LD_LIBRARY_PATH=... CARGO_TARGET_DIR=... cargo test --manifest-path native/rust/Cargo.toml --workspace` passed the real raw-x86 `gnsdk` test and the `gnsdk-sys` status-table conformance test. After printing 10/10 passed, the Python pytest process lingered in kernel `D` state during teardown; the wrapper shell was stopped and the Rust gate was run separately. Treat that as host/filesystem health evidence, not a test failure.
- **Sanitizer/fuzz gates re-run:** from `native/`, with `TMPDIR` on the external-drive-backed output area, `ctest --preset asan --output-on-failure -j1` passed 31/31, `ctest --preset ubsan --output-on-failure -j1` passed 31/31, and `ctest --preset fuzz -R '^fuzz_smoke_' --output-on-failure -j1` passed 3/3.
- **Master Makefile drift check green:** `git -C vendor/ghidra show master:Ghidra/Features/Decompiler/src/decompile/cpp/Makefile` was written to `agentdecompile-native-out/master-makefile-check/master-Makefile`, then `cmake -DMAKEFILE=... -DSOURCE_DIR=$PWD/vendor/ghidra/Ghidra/Features/Decompiler/src/decompile/cpp -P .../cmake/CheckMakefileManifest.cmake` reported every group matching (`CORE`, `DECCORE`, `SLEIGH`, `GHIDRA`, `SLACOMP`, `SPECIAL`, `EXTRA`).
- **No-JDK Fedora container proof green:** using external-drive-backed Podman root/runroot/build storage and `--security-opt label=disable` for the read-only linked-worktree bind mount, `registry.fedoraproject.org/fedora:44` had no `java` before or after dependency install, configured the upstream subtree, built it, and passed `ctest --test-dir /b --output-on-failure -j1` 10/10. This also re-proved `manifest_matches_makefile`, `decomp_unittests`, `decomp_datatests`, all three SLEIGH smoke fixtures, capability linkage, no-JVM linkage/runtime, and no `ghidra_process` symbols inside the JDK-less image.
- **JVM-free replay proof refreshed:** under `env -i PATH=/usr/bin:/bin HOME=/nonexistent LANG=C TMPDIR=$PWD/agentdecompile-native-out/tmp`, `gnsdk-selftest --sleigh-home native/build/relwithdebinfo/ghidra-decomp/sleigh-home`, `gnsdk-batch --snapshot tests/fixtures/native_snapshot/test_x86_64`, and the dependency-free Python `gnsdk.batch` JSONL client all exited 0. `strace -f -e execve` logs for the same three commands are retained under `agentdecompile-native-out/env-i-proof/`; grepping the logs for Java/JDK execs reported 0 for `selftest.execve`, `batch.execve`, and `python-batch.execve`.
- **Root cause closed:** the savefile normalizer's first undefined-type repair matched only bare `<typegrp>` blocks, while the real shipped-`sleigh` savefiles use attributed groups such as `<typegrp structalign="4">`. Those files still carried a forward `<typeref name="undefined" id="0xc000000000000000"/>` before the matching special base type definition, so native restore failed with `Unable to resolve type: undefined`. The normalizer now preserves attributes with `<typegrp(?:\s+[^>]*)?>` and moves only that exact undefined base type definition ahead of forward references.
- **Existing external snapshot repaired using the exporter pipeline's normalizer:** applying `normalize_savefile_for_native_restore_in_place` to `<repo-root>-native-out/wp10-sleigh-bench/normalized-sleigh-snapshot/functions/*.xml` saw 3,061 savefiles and changed 236, exactly matching the prior native-error count.
- **Native batch and benchmark evidence:** a targeted rerun over the previous failing sample produced 7/7 `ok`. The full benchmark report was written outside the repo at `<repo-root>-native-out/wp10-sleigh-bench/full-renormalized-20260910T171858Z/{bench.json,bench.md}`. All lanes completed the same 3,061 functions with options SHA-256 `2e75caa0d92c9acf77937d919df8f0aa7754847884e41aeebf8640492fd32e28`: `parallel-4` 101.919s, `parallel-8` 111.330s, `parallel-11` 117.429s, `serial` 855.906s, `export` 39.043s, `native-console` 40.389s, `native-batch` 33.655s. The report names `parallel-4` as best Java lane, `native-batch` as best native lane, and `k_star=0.5719434040755322`. The optional `ghidrecomp` row is still absent until its measurement definition is separated from exporter/import/analyze costs.
- **Differential agreement refreshed:** `python -m agentdecompile_recovery.native_snapshot diff ... --mode batch --timeout-s 60 --workers 1` now writes a meaningful report at `<repo-root>-native-out/wp10-sleigh-bench/diff-renormalized-patched/` with `match=1014`, `mismatch-content=2047`, `native-error=0`, `native-crash=0`. `parity.ok` remains false because the compiled native `.sla` hash still differs from the Java-export `.sla` hash and content mismatches remain. `native/bench/expected_agreement/shipped-sleigh-12.1.3.json` was refreshed to pin that classified result instead of the stale 236 infrastructure failures.
- **Harness fix:** `BatchReplayer` now places its temporary result file under the caller-provided `--tmpdir` and uses a snapshot-size-aware subprocess timeout. The old fixed `timeout_s + 10` budget killed real snapshot-mode runs before `gnsdk-batch` could finish the 3,061-function corpus.
- **Validated:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 TMPDIR=$PWD/agentdecompile-native-out/tmp .venv/bin/python -m pytest tests/test_native_snapshot_manifest.py::test_savefile_normalizer_moves_undefined_type_before_forward_reference -q` passed 1/1, the focused native snapshot/replay/differential/bench unit set passed 52/52, `.venv/bin/ruff check --no-fix src/agentdecompile_recovery/native_snapshot/exporter.py src/agentdecompile_recovery/native_snapshot/replay.py tests/test_native_snapshot_manifest.py tests/test_native_expected_agreement.py` passed, direct `gnsdk-batch --snapshot` over the renormalized shipped-`sleigh` snapshot completed 3,061/3,061 in 81.65s, the patched Python differential wrapper produced the refreshed counts above, and `TMPDIR=$PWD/agentdecompile-native-out/tmp ctest --test-dir native/build/relwithdebinfo --output-on-failure -j1` passed 42/42.
- **Next:** run the focused unit/ruff/native gates for the touched replay/expected-agreement paths, commit this fix slice, then continue the remaining merge-gate audit.

### 2026-09-10 (default unit gate restored after workbench drift)

- **Default no-native-build unit gate green:** with temp files pinned to the external-drive-backed worktree, `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' TMPDIR=$PWD/agentdecompile-native-out/tmp .venv/bin/python -m pytest -m unit -q` passed: 2,183 passed, 1 skipped, 243 deselected, 116 warnings, 39 subtests passed in 685.34 seconds. `.venv/bin/ruff check --no-fix src/ tests/ native/python/gnsdk` also passed.
- **Root-cause repairs:** staged browser-drop resolution now stays inside the supplied `drop-staging/<id>` directory, including `.rep -> .gpr` recursion, instead of walking the whole checkout/home fallback set before returning. Unit fixtures that previously copied or searched live Ghidra warehouse data now use bounded synthetic projects or explicit staged-drop IDs. Current `ghidra://` project inspection expectations use the RMI access label, and duplicate binary registration asserts the content-identity reuse contract instead of expecting a second slug for identical bytes.
- **Other default-gate drift fixed:** corpus export source labels again preserve the distinction between compiled-seed evidence, independently verified recovery identity, and verified recovery without independent identity; durable preparation workflow stage merging preserves receipt order while appending newly introduced stages; integrator worktree creation rejects a subdirectory that merely inherits a parent repository; unified-page tests now track the React shell redirects and the current workbench API split.
- **Host caveat:** `/home` was observed at 100% use with only 2.6 GiB free during this run. Heavy native/JVM/snapshot work must continue to keep `TMPDIR`, Java temp/cache/home, build trees, and bench output on the external-drive-backed worktree or `AgentDecompile-native-out/`.
- **Next:** commit this default-gate stabilization slice, then return to the full shipped-`sleigh` native batch/benchmark evidence and remaining merge-gate checks.

### 2026-09-10 (WP11 Python ctypes consumer hardened)

- **Shared Python/Rust consumers verified locally:** a fresh shared SDK build completed with `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' TMPDIR=$PWD/agentdecompile-native-out/tmp cmake -S native -B native/build/shared -G Ninja -DGNSDK_SHARED=ON -DCMAKE_BUILD_TYPE=RelWithDebInfo` followed by `cmake --build native/build/shared --target gnsdk_shared --parallel 4`. The real Python integration then passed with `GNSDK_SHARED_LIBRARY=$PWD/native/build/shared/sdk/libgnsdk.so GNSDK_SLEIGH_HOME=$PWD/native/build/shared/ghidra-decomp/sleigh-home GNSDK_LIBRARY_PATH=$PWD/native/build/shared/sdk/libgnsdk.so PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_native_python_bindings.py tests/test_gnsdk_ctypes_errors.py -q` (10/10), including raw x86 image decompile through ctypes. Rust passed with `GNSDK_LIB_DIR=$PWD/native/build/shared/sdk GNSDK_SLEIGH_HOME=$PWD/native/build/shared/ghidra-decomp/sleigh-home LD_LIBRARY_PATH=$PWD/native/build/shared/sdk CARGO_TARGET_DIR=$PWD/native/build/cargo-target cargo test --manifest-path native/rust/Cargo.toml --workspace` (2/2 library tests plus doc-test crates).
- **Landed:** `tests/test_gnsdk_ctypes_errors.py` now pins the dependency-free Python `gnsdk` package behavior without requiring a native build: loader diagnostics list every attempted path, `GnsdkError` renders known/unknown statuses with stable names, `Session` refuses ABI-major mismatch, session-create failures raise named errors, `version()` decodes the Ghidra/source strings, and `_abi.sized()` writes the ctypes struct size. `native/python/gnsdk/session.py` was cleaned up to remove semicolon-packed calls and an unused decompile status while preserving the public wrapper surface.
- **Validated:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_gnsdk_ctypes_errors.py -q` passed 6/6, and `.venv/bin/ruff check --no-fix native/python/gnsdk tests/test_gnsdk_ctypes_errors.py` passed. The previous D-state pytest failure cleared after the Codex runtime cache relocation; `/home` remains tight and should still be kept out of heavy Ghidra/cache paths.
- **Next:** add CI/docs only where the submodule/gitlink state makes the lane truthful; keep the full branch gate open because WP10 native-batch still fails the large shipped-`sleigh` benchmark lane.

### 2026-09-10 (WP11 CI/docs scaffold added)

- **Added locally:** `.github/workflows/native-sdk.yml` defines manual-only `build-test`, `jvm-free-smoke`, `asan`, `rust`, `differential`, and `macos` lanes behind a `submodule-preflight` job that shallow-fetches the recorded `vendor/ghidra` gitlink before recursive checkout. The workflow is deliberately not advertised as green because the current native-SDK upstream CMake gitlink comes from a linked worktree and may not be fetchable by GitHub Actions until that branch is published. `test-unit.yml` now includes `native/python/gnsdk` in the Ruff path.
- **Docs:** the Tier 1 reverse-engineering ladder in `src/agentdecompile_cli/CLAUDE.md`, `.agents/skills/tiered-re-analysis/SKILL.md`, and `skills/tiered-re-analysis/SKILL.md` now names native snapshot replay for JVM-free sweeps/regression checks while keeping the Java-required export boundary explicit. `native/README.md` records the workflow/gitlink caveat.
- **Validated for this slice:** `ruby -e 'require "yaml"; YAML.load_file(".github/workflows/native-sdk.yml"); YAML.load_file(".github/workflows/test-unit.yml")'` passed, and `.venv/bin/ruff check --no-fix native/python/gnsdk tests/test_gnsdk_ctypes_errors.py` passed. The full `src/ tests/ native/python/gnsdk` Ruff command currently fails on pre-existing non-native-sdk lint debt in `src/agentdecompile_cli/mcp_server/session_context.py`, `src/agentdecompile_recovery/corpus/*`, dashboard modules, and several tests; do not report the default no-native-build merge gate green until that unrelated baseline is either fixed or explicitly descoped by policy.
- **Next:** commit this CI/docs slice, then return to the WP6/WP10 native-batch shipped-`sleigh` hang and the complete equality-checked benchmark report.

### 2026-09-10 (native snapshot restore diagnostics and savefile ordering repair)

- **Root cause narrowed:** the large shipped-`sleigh` native-batch partial JSONL used `id`/`seq` rather than `addr`; mapping those IDs back to the manifest showed many `snapshot open failed` rows interspersed with successful later rows, plus isolated timeout/HELLO failures that succeeded when rerun as a tiny subset. After preserving the worker's structured `ERROR` payload in `gnsdk-batch`, a targeted rerun showed the persistent open failures are native restore provider failures with diagnostics `Unable to resolve type: undefined`. The failing Java debug savefiles contain a forward `<typeref name="undefined" id="0xc000000000000000"/>` before the matching special base type definition in the same `<typegrp>`.
- **Added locally:** `src/agentdecompile_recovery/native_snapshot/exporter.py` now normalizes future Java debug savefiles after a successful export by moving only that exact `undefined` base type definition to the start of the affected type group when a forward reference exists. `native/worker/main.cpp` now includes session diagnostics in `OPEN_SNAPSHOT` error replies, and `native/tools/gnsdk_batch/main.cpp` writes structured open-failure records instead of collapsing them to `"snapshot open failed"`. Failure records now include `elapsed_ms`.
- **Validated:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_native_snapshot_manifest.py -q` passed 31/31; `.venv/bin/ruff check --no-fix src/agentdecompile_recovery/native_snapshot/exporter.py tests/test_native_snapshot_manifest.py` passed; `TMPDIR=$PWD/agentdecompile-native-out/tmp cmake --build native/build/relwithdebinfo --target gnsdk-worker gnsdk-batch --parallel 4` passed; `GNSDK_BUILD_DIR=$PWD/native/build/relwithdebinfo PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_native_batch_integration.py -q` passed 1/1; `ctest --test-dir native/build/relwithdebinfo -R '^(worker_e2e|gnsdk_batch_)' --output-on-failure -j1` passed 2/2.
- **Caveat:** an attempted non-mutating copy/normalization of the full external shipped-`sleigh` snapshot under `AgentDecompile-native-out/wp10-sleigh-bench/normalized-sleigh-snapshot` entered kernel `D` state on the external-drive filesystem before producing usable evidence. Do not claim the full shipped-`sleigh` batch/bench gate green until a regenerated or normalized full snapshot is replayed successfully and the equality-checked report is written.

### 2026-09-10 (default Ruff gate restored)

- **Landed locally:** repository-wide Ruff debt that blocked the updated `test-unit.yml` path was cleaned without changing native SDK contracts: unused imports removed, simple one-line statements split, an unused dashboard ingest/admission local removed, a dashboard lambda converted to a nested function, a duplicate test name disambiguated, and the missing `pytest` import added for an existing rollback test.
- **Validated:** `.venv/bin/ruff check --no-fix src/ tests/ native/python/gnsdk` passed. Focused tests over the touched areas passed with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests/test_corpus_cross_place.py tests/test_corpus_match_status.py tests/test_corpus_workspace_skeleton.py tests/test_dashboard_runtime.py -q` (27/27).
- **Next:** the no-native-build default test gate still needs the full `uv run pytest -m unit` command from the merge gate; the lint half is now green.

### 2026-09-10 (WP10 benchmark report contract tightened)

- **Java/export lane producer added locally:** `scripts/bench_pygidra_lane.py` emits one fresh-process JSONL lane per invocation for `serial`, `parallel-4`, `parallel-8`, `parallel-11`, and `export`. It uses the existing `serial_decompile_one`, private-pool `decompile_functions_iter`, and official native snapshot exporter paths rather than a duplicate pipeline. Because executing a script from `scripts/` put that directory at `sys.path[0]` and caused PyGhidra launcher recursion, the script now forces the repo root to the front before starting Ghidra. The runner also accepts `--java-user-home` and `--tmpdir`, passing `-Duser.home`/`-Djava.io.tmpdir` so full-corpus JVM lanes can keep caches and temp files off the nearly full `/home`. A real tiny comparison wrote `<repo-root>-native-out/wp10-java-lanes/full-tiny-20260910T132536Z/report/{bench.json,bench.md}`: `serial`, `parallel-4`, `export`, `native-console`, and `native-batch` all completed the same three addresses; best Java was `parallel-4`, best native was `native-console`, and `k_star=1.7789405597473231`.
- **Large `sleigh` corpus benchmark partially observed, then refused:** using `<repo-root>-native-out/wp10-sleigh-bench/full-20260910T132822Z/`, fresh-process Java lanes completed all 3,061 shipped-`sleigh` snapshot addresses: `parallel-4` 101.919s, `parallel-8` 111.330s, `parallel-11` 117.429s, and `serial` 855.906s. The `export` row was filled from the prior official exporter-produced snapshot manifest (`wall_s=39.043`, 3,061 ok, 303 thunk skips) after a duplicate export subprocess entered kernel `D` state before producing savefiles. The full report was not written because the live `native-batch` lane reached only 2,718 rows and then exposed the same class of uninterruptible wait/worker-failure behavior; the harness was terminated and reported `native-batch exited -15`. This is a real WP6/WP10 native-batch robustness/performance defect, not a passing bench gate.
- **Landed:** `scripts/bench_native_sdk.py` now has a reusable lane-file contract for externally observed fresh-JVM lanes and a real measured native collector for `native-console` and `native-batch`. The report layer now records the held-constant function count, best Java/native lanes, resource fields (`cpu_s`, `rss_hwm_mb`, `jvm_heap_max_mb`, child high-water marks), and recognizes `parallel-4`/`parallel-8`/`parallel-11` as Java comparison lanes. The command refuses completion drift with exit 3 before rates are computed.
- **Validated:** `uv run pytest tests/test_native_bench_report.py -q` passed 6/6, and `uv run ruff check --no-fix src/agentdecompile_recovery/native_snapshot/bench.py scripts/bench_native_sdk.py tests/test_native_bench_report.py` passed. A real tiny native run wrote `agentdecompile-native-out/bench/20260910T131958Z-test_x86_64-wp10/{bench.json,bench.md,native-batch.jsonl}`: `native-console` and `native-batch` both completed the same three addresses; `native-batch` recorded `cpu_s=0.11`, `rss_hwm_mb=35.6`, and `child_hwm=1`; `k_star` correctly remained `never` because no Java/export lane file was supplied.
- **Next:** run the full `sleigh` corpus benchmark with `serial`, `parallel-4`, `parallel-8`, `parallel-11`, `export`, `native-console`, and `native-batch`; add the optional `ghidrecomp` row only after deciding how to measure analysis-inclusive `ghidrecomp` without conflating it with the exporter.

### 2026-09-10 (batch replay path added)

- **WP9 shipped-`sleigh` expected agreement pinned locally:** the installed Ghidra 12.1.3 `Ghidra/Features/Decompiler/os/linux_x86_64/sleigh` binary hash matched `native/bench/corpora.json` (`593d75ff9eebbf7a972a6a06307c860b2335e128bdf09b6e5fe1e628b6087863`). The exporter could not use a project path under `.claude/worktrees` because Ghidra `ProjectLocator` rejects path elements beginning with `.`, so the reproducible heavy snapshot/project were written on external-drive at `<repo-root>-native-out/wp9-shipped-sleigh/`. Export produced 3,061 ok functions, 0 timeouts/errors, 303 thunk skips, and 39.6 MiB of savefiles. The batch differential completed all 3,061 replay rows with `match=1008`, `mismatch-content=1817`, `native-error=236`, `native-crash=0`, and this is pinned in `native/bench/expected_agreement/shipped-sleigh-12.1.3.json`. Parity is intentionally false for this slow corpus because native `.sla` hash drift coincides with content mismatches; the tiny fixture still reports the same hash drift only as a warning because all rows match. Verification passed: `uv run pytest tests/test_native_expected_agreement.py tests/test_native_bench_report.py tests/test_native_differential_unit.py -q` (10/10); `uv run pytest tests/test_native_replay_unit.py tests/test_native_differential_unit.py tests/test_native_snapshot_cli_unit.py tests/test_native_expected_agreement.py tests/test_native_bench_report.py -q` (19/19); `uv run ruff check --no-fix` on touched replay/differential/CLI/test files; real tiny `diff --mode batch` wrote `parity.ok=true`, one `.sla` warning, and `counts.match=3`; real shipped-`sleigh` `diff --mode batch` wrote `parity.ok=false`, `match=1008`, `mismatch-content=1817`, `native-error=236`, and 0 crashes.
- **WP9 ConsoleReplayer bounded reuse landed locally:** console replay now chunks up to `--per-process` functions through one `decomp_console` process (default 200) by concatenating restore/decompile/marker blocks into one script, then starts a fresh console for the next chunk. The single-function `replay()` path remains available for direct callers. Verification passed: `uv run pytest tests/test_native_replay_unit.py tests/test_native_snapshot_cli_unit.py tests/test_native_differential_unit.py tests/test_native_canonicalize.py -q` (13/13); `uv run ruff check --no-fix src/agentdecompile_recovery/native_snapshot/replay.py src/agentdecompile_recovery/native_snapshot/cli.py tests/test_native_replay_unit.py tests/test_native_snapshot_cli_unit.py`; real `replay --mode console --per-process 200` against `tests/fixtures/native_snapshot/test_x86_64` produced 3 ok rows; real `diff --mode console --per-process 200` classified all 3 rows as `match`; and `GNSDK_BUILD_DIR=native/build/relwithdebinfo uv run pytest tests/test_native_replay_integration.py -q` passed 1/1.
- **WP9 native sig-pair parity exposed locally:** `gnsdk_version_info` now appends size-tagged `engine_sig_major`/`engine_sig_minor` fields populated from upstream `ArchitectureCapability`, the worker includes those values as optional `engine.sig_major`/`engine.sig_minor` HELLO metadata, `gnsdk-batch` emits them in each JSONL record, and the Python batch differential gate requires the snapshot's `engine.sig_*` pair to appear in replay metadata. Existing prefix callers remain covered by `abi_struct_prefix`; the worker wire version was not bumped because the new engine keys are optional metadata. Verification passed: `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' cmake --build native/build/relwithdebinfo --target gnsdk gnsdk-worker gnsdk-batch gnsdk-selftest gnsdk-lifecycle protocol_roundtrip pool_supervisor_smoke -j4`; `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' ctest --test-dir native/build/relwithdebinfo -R 'abi_version_source|protocol_roundtrip|worker_e2e|pool_supervisor_smoke|gnsdk_batch_version|pool_real_decompile_x86' --output-on-failure` (6/6); `uv run pytest tests/test_native_replay_unit.py tests/test_native_differential_unit.py tests/test_native_snapshot_cli_unit.py -q` (10/10); `uv run ruff check --no-fix` on the touched replay/differential/CLI/test files; real `gnsdk-batch --snapshot tests/fixtures/native_snapshot/test_x86_64` showed `sig_major=6` and `sig_minor=1`; real `diff --mode batch` wrote `parity.ok=true` and `counts.match=3`; and full native `ctest --test-dir native/build/relwithdebinfo --output-on-failure` passed 42/42.
- **WP9 native parity gate strengthened locally:** the pool now retains worker `HELLO_ACK` engine metadata, `gnsdk-batch` stamps JSONL records with native engine `source`/ABI/capabilities, `BatchReplayer` preserves that metadata, and `diff --mode batch` records a report-level `parity` object and exits nonzero if the native source does not match the snapshot's Ghidra producer version prefix. This uses the existing frozen worker protocol metadata; no wire-format bump was made. Verification passed: `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' cmake --build native/build/relwithdebinfo --target gnsdk-batch pool_supervisor_smoke -j4`; `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' ctest --test-dir native/build/relwithdebinfo -R 'pool_supervisor_smoke|gnsdk_batch_version|pool_real_decompile_x86' --output-on-failure` (3/3); `uv run pytest tests/test_native_replay_unit.py tests/test_native_differential_unit.py tests/test_native_snapshot_cli_unit.py -q` (10/10); `uv run ruff check --no-fix` on the touched replay/differential/CLI/test files; real `diff --mode batch` against `tests/fixtures/native_snapshot/test_x86_64` wrote `agentdecompile-native-out/wp9-parity-diff/report.json` with `parity.ok=true` and `counts.match=3`; and full native `ctest --test-dir native/build/relwithdebinfo --output-on-failure` passed 42/42.
- **WP9 differential taxonomy/report/CLI strengthened locally:** `e721018` expands differential classes to the planned oracle absence, native missing dependency/error/timeout/crash, strict layout-only, and content-mismatch set; writes content diffs; and moves the default report layout to `<snapshot>/differential/{report.json,report.md,diff/,native/}`. `4733afc` adds a separate `replay` subcommand, lets `diff` select `--mode console|batch`, writes replay JSONL, and fixes report path serialization when `--output` is outside the snapshot. Verification passed: `uv run pytest tests/test_native_snapshot_cli_unit.py tests/test_native_replay_unit.py tests/test_native_differential_unit.py tests/test_native_canonicalize.py -q` (10/10), `uv run ruff check --no-fix` on the touched replay/differential/CLI files, real `replay --mode batch` against `tests/fixtures/native_snapshot/test_x86_64` (3 ok), and real `diff --mode batch` against the same fixture (3 match, exit 0).
- **WP9 Path B strengthened locally:** `996b1e4` adds `BatchReplayer`, which drives `gnsdk-batch --snapshot`, parses the WP6 JSONL result stream, and returns the same `ReplayResult` shape as the console path. Unit coverage verifies command construction and JSONL parsing. Verification passed: `GNSDK_BUILD_DIR=native/build/relwithdebinfo uv run pytest tests/test_native_replay_unit.py tests/test_native_batch_integration.py -q` (4 passed before semicolon-only style cleanup), `uv run ruff check --no-fix src/agentdecompile_recovery/native_snapshot/replay.py tests/test_native_replay_unit.py tests/test_native_batch_integration.py`, and a direct `uv run python` BatchReplayer smoke. A repeated pytest invocation was interrupted while importing global `tests/conftest.py` before collection, with no native child process present.
- **WP9 implementation checklist satisfied locally:** the remaining branch merge gate still depends on WP10/WP11/CI/bench completion, but WP9's own replay/canonicalization/differential checklist and named slow-lane verification have run and are recorded above.

### 2026-09-10 (pool startup cleanup and real timeout coverage)

- **WP6 final focused gate green, but package still not claim-complete:** after `56b8c5b` corrected cgroup delegation detection to resolve the current `/proc/self/cgroup` scope and write cgroupfs control files with `open`/`write`, the focused WP6 native suite passed: `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` (19/19). The broader native relwithdebinfo suite also passed: `ctest --preset relwithdebinfo --output-on-failure -j1` (42/42). `GNSDK_BUILD_DIR=native/build/relwithdebinfo uv run pytest tests/test_native_batch_integration.py -q` passed (1/1). Post-suite `ps -C gnsdk-worker -o pid=,cmd=` and tmp-probe checks printed no leftovers. Review result: the tested fault matrix is green, but the plan's original asynchronous wording (`one poll() thread`, `SIGCHLD` reaper, queue-count and outstanding-result buffering, startup sweep of dead-pid tmpdir/cgroup dirs) is broader than the current synchronous pool implementation, so WP6 remains partially satisfied rather than checkbox-complete.
- **WP6 resource/admission coverage strengthened locally:** `5b33bd1` makes `Config::tmpdir` a real startup contract by creating/probing/removing a sentinel file before workers spawn, and makes `max_queue_bytes` reject oversized request payloads before touching a worker. It adds `pool_queue_bytes`, `pool_enospc`, and `pool_fd_exhaustion` regressions. Verification passed with `TMPDIR` on the external-drive output area: `cmake --build --preset relwithdebinfo --target pool_queue_bytes pool_enospc pool_fd_exhaustion --parallel 4`; `ctest --preset relwithdebinfo -R '^(pool_queue_bytes|pool_enospc|pool_fd_exhaustion)$' --output-on-failure -j1` (3/3); and `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` (17/17). Post-suite checks found no `gnsdk-worker` process and no `.gnsdk-pool-probe-*` files under `agentdecompile-native-out/tmp`.
- **WP6 stderr diagnostic capture landed locally:** `7962ecc` gives each worker a nonblocking supervisor-owned stderr pipe, keeps a capped stderr tail, drains it during requests/retirement/stop, and exposes `Supervisor::stderr_tail()` for diagnostics. `pool_stderr_flood` now asserts the tail is actually populated while stdout protocol framing still succeeds. Verification passed: `cmake --build --preset relwithdebinfo --target pool_fake_mode_reply --parallel 4`; `ctest --preset relwithdebinfo -R '^pool_stderr_flood$' --output-on-failure -j1` (1/1); and the widened `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` remained green (17/17). Post-suite `pgrep -af '[/]gnsdk-worker'` printed no workers.
- **WP6 optional cgroup path landed locally:** `34cc6f7` adds `Config::cgroup_memory_max` and `Supervisor::hard_memory_cap()`. The supervisor attempts a cgroup-v2 `memory.max` cap only when `/sys/fs/cgroup/cgroup.subtree_control` is writable; otherwise it falls back to advisory rlimits and reports `hard_memory_cap=false`. Worker cgroup directories are removed on startup failure, retirement, and stop. The same commit corrects the captured stderr tail cap to the RFC's 64 KiB. Verification passed: `cmake --build --preset relwithdebinfo --target pool_cgroup_optional --parallel 4`; `ctest --preset relwithdebinfo -R '^pool_cgroup_optional$' --output-on-failure -j1` (1/1; this host exercised the non-delegated fallback); and the widened `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` passed 18/18. Post-suite `ps -C gnsdk-worker -o pid=,cmd=` printed no workers and no tmp probe files remained.
- **WP6 batch CLI surface filled locally:** `f3ac8cd` adds `--mem`, `--cgroup-mem`, and `--tmpdir` to `gnsdk-batch`, parses K/M/G suffixes, and wires the values into the pool rlimit/cgroup/tmpdir config. The real native batch integration test now exercises `--timeout`, `--workers`, `--mem`, `--cgroup-mem`, and `--tmpdir` while replaying the checked-in `test_x86_64` snapshot and comparing against Java oracles. Verification passed: `cmake --build --preset relwithdebinfo --target gnsdk-batch --parallel 4`; `GNSDK_BUILD_DIR=native/build/relwithdebinfo uv run pytest tests/test_native_batch_integration.py -q` (1 passed); and the widened `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` passed 18/18. Post-suite process/tmp checks found no workers and no probe leftovers.
- **WP6 real successful pool decompile landed locally:** `d0e88af` adds `pool_real_decompile_x86`, which opens the checked-in `test_x86_64` savefile through the real `gnsdk-worker`, decompiles address `0x0000000100000470`, parses the RESULT JSON, and asserts the emitted C contains `_add`. Verification passed: `cmake --build --preset relwithdebinfo --target pool_real_decompile_x86 --parallel 4`; `ctest --preset relwithdebinfo -R '^pool_real_decompile_x86$' --output-on-failure -j1` (1/1); and the widened `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` passed 19/19. Post-suite checks found no workers and no tmp probe files.
- **WP6 fault matrix strengthened locally:** `f7002f3` made worker startup read framed `HELLO_ACK` incrementally until the startup deadline, so byte-by-byte slow consumers no longer fail the supervisor handshake spuriously; it also added real `pool_slow_consumer`, `pool_stderr_flood`, and `pool_kill9_worker` coverage. `e95060b` adds configurable `startup_grace`, a fast parent-death/startup cleanup regression, and a real `gnsdk-worker` timeout regression against the exported `test_x86_64` savefile fixture. Verification passed with `TMPDIR` on the external-drive output area: `cmake --build --preset relwithdebinfo --target pool_parent_death pool_real_timeout --parallel 4`; `ctest --preset relwithdebinfo -R '^(pool_parent_death|pool_real_timeout)$' --output-on-failure -j1` (2/2); and `ctest --preset relwithdebinfo -R '^(worker_e2e|pool_|gnsdk_batch_version)' --output-on-failure -j1` (14/14). A post-suite `pgrep -af '[/]gnsdk-worker'` check printed no workers.
- **Still required:** WP6 is close but not yet closed. `max_queue` is not meaningful until/if the pool grows an async queue, and the final full fault-matrix/tmpdir-clean proof plus WP6 code-quality/security review must run against the accumulated pool diff before claiming the work package complete.

### 2026-09-10 (worker max-frame and pool respawn retry)

- **WP5/WP6 partial strengthened locally:** the real worker now accepts `--max-frame BYTES`, advertises it in HELLO, and the real worker E2E verifies the negotiated cap. `gnsdk-batch` accepts `--workers N` for JSONL input while preserving one-worker snapshot mode because snapshot restore owns one process-local session. The POSIX supervisor now reuses one launch/handshake path for startup and replacement, ignores SIGPIPE at supervisor start so broken protocol pipes become write failures, cleans up failed handshakes, and retries one request after worker EOF/fatal framing by respawning that slot. `pool_respawn_retry` covers a worker that replies once and exits. Verification passed: `ctest --test-dir native/build/relwithdebinfo -R '^(pool_|gnsdk_batch_)' --output-on-failure -j1` (8/8) and `ctest --test-dir native/build/relwithdebinfo -R '^worker_e2e$' --output-on-failure -j1` (1/1), both with `TMPDIR` on the external-drive output area after `/tmp` quota blocked compiler temp files.
- **Still required:** this is not the full WP6 matrix. Queue/backpressure, stderr tail capture, tmpdir accounting, cgroup/memory flags, real timeout/decompile pool tests, `pgrep` orphan proof, and final resource classifications remain open.

### 2026-09-10 (expanded fuzz smoke coverage landed)

- **WP7 fuzz/docs slice landed locally:** `031a08a` adds checked-in seed corpora plus libFuzzer smoke coverage for the production protocol frame decoder, SLEIGH disassembly, and p-code lifting. The fuzz preset now pins system linker tooling on this host, uses an explicit empty LSan suppression file, and keeps the CTest workload at `-runs=1000` with a 300-second per-test ceiling for cold SLEIGH/ASan startup. `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' cmake --build --preset fuzz --parallel 4` passed, followed by `env -u 'BASH_FUNC_module%%' -u 'BASH_FUNC_ml%%' ctest --preset fuzz -R '^fuzz_smoke_' --output-on-failure` passing 3/3 in 43.47 seconds. `native/README.md` now documents the linked-worktree submodule-status quirk, fuzz targets, R01/no-JVM proof shape, cgroup boundary, and TSan non-claim. WP7's fuzz/docs checklist is materially covered; the full branch remains blocked on the broader WP0/WP1/WP3/WP6/WP9/WP10/WP11 gaps recorded below.

### 2026-09-10 (benchmark report safety core)

- **Default native verification baseline:** after the worker parent-identity change, `ctest --test-dir native/build/relwithdebinfo --output-on-failure` passed 31/31. The receipt is retained under `agentdecompile-native-out/test-receipts/`; this does not complete any partial work package whose named acceptance cases are still absent.
- **WP7 toolchain repair in progress:** GCC 16's installed ASan linker script points at the absent `/usr/lib64/libasan.so.8.0.0`, so the old ASan build could not link `sleigh_compiler`. The ASan preset now selects the installed Clang 22 toolchain, whose `libclang_rt.asan` runtime is present; fresh configuration succeeded. The old incomplete GCC build was moved under gitignored `agentdecompile-native-out/abandoned-builds/`, and the Clang ASan build/test receipt remains required.
- **WP7 isolation-test tool selection repaired:** the ASan cache had selected a Linuxbrew `nm` from `PATH`, which wedged while scanning the instrumented archive. The preset now pins `/usr/bin/nm`, and `ctest --preset asan -R '^no_ghidra_process_symbols$' --output-on-failure` passed 1/1 in 8.85 seconds. A complete clean ASan suite remains required before this package can be called green.
- **WP7 ASan gate green:** a fresh Clang 22 AddressSanitizer build completed, followed by `ctest --preset asan` passing 31/31 in 138.46 seconds. The receipt is retained in `agentdecompile-native-out/test-receipts/`. This proves the full current native suite under ASan; UBSan, expanded fuzz coverage/corpus, and the remaining non-sanitizer merge gates are still open.
- **WP7 UBSan gate green after upstream correctness fixes:** Clang 22 UBSan exposed five definedness defects that normal builds did not surface: an uninitialized SLEIGH `ConstTpl::select`, full-width mask shifts in `PcodeCompile::assignBitRange`, signed shifts in `sign_extend`, signed/out-of-range SLEIGH pattern left shifts, and an undefined float-to-integer conversion in the upstream test's own range guard. The fixes preserve bit-vector semantics (unsigned shifts with explicit out-of-range handling) and keep the test's intended representable-only domain. After rebuilding every native target, `ctest --preset ubsan --output-on-failure` passed 31/31 in 29.60 seconds with no UBSan diagnostics; receipt: `agentdecompile-native-out/test-receipts/ubsan-clang-full-20260910T051735Z.log`. This completes the ASan/UBSan CTest portion of WP7 only; the checked-in fuzz corpus/expanded targets and remaining merge gates are still open.
- **WP10 partial landed locally:** `3c1e54b` adds the native benchmark report builder. It consumes observed lane addresses and timings, refuses any non-identical completion set before calculating rates, percentiles, or `k_star`, and writes a JSON plus Markdown table. `tests/test_native_bench_report.py` passed 3/3, including refusal and `k_star = never` cases. This is deliberately not a performance result: lane collectors, the required corpora, and a real report under `agentdecompile-native-out/bench/` remain open.
- **Native-only collector evidence:** `f077e47` adds `scripts/bench_native_sdk.py`. A real fixture run wrote `agentdecompile-native-out/bench/20260910T034933Z-test_x86_64/{bench.json,bench.md,native-batch.jsonl}`. Both console and batch lanes completed exactly the same three addresses. The table explicitly records `export_requires_java_decompile: true` and `k_star: never`; it is not a serial/parallel/export comparison and therefore cannot satisfy the full benchmark gate yet.
- **WP6 fault cleanup strengthened locally:** `978240e` retires/reaps a worker immediately when a write, poll, framing, EOF, or wrong-ID fault occurs instead of leaving it alive until `stop()`. `132c7b6` adds a crash-mid-frame regression. The focused pool fault set passed 5/5, with explicit zero-live-worker assertions after wrong-ID and truncated-response faults. Respawn/retry policy, queue accounting, cgroups, and the remaining plan fault cases are still open.
- **WP11 Rust consumer has a real lifecycle test:** `b751226` adds a raw x86 image test for the safe `Session` wrapper. With the shared SDK and its compiled SLEIGH home, `cargo test --manifest-path native/rust/Cargo.toml --workspace` now runs one actual init/create/load/decompile/drop test successfully (rather than a zero-test workspace). Publish/install policy and CI remain open.
- **WP5 real cancellation evidence landed locally:** `e5b4b61` adds a test-hook-only delay to the test build of `gnsdk-worker`. The real worker e2e sends SIGUSR1 during an active decompile, receives a cancelled reply, then proves the same worker serves the next request. `worker_e2e` passed with the hook compiled under `GNSDK_ENABLE_TEST_HOOKS`; production workers do not contain the hook.
- **WP5 parent identity and production-shaped test coverage strengthened locally:** `59c448e` keeps the cancellation probe conditional on `GNSDK_ENABLE_TEST_HOOKS`, so the ordinary HELLO/open/decompile/BYE path remains valid when test hooks are absent. The pending worker change makes the real worker verify `GNSDK_EXPECTED_PPID` after `PR_SET_PDEATHSIG`, while the supervisor supplies a fresh value instead of inheriting one from its environment. Focused hooked and hook-free `worker_e2e` runs passed, as did the hooked supervisor spawn test. The full default-suite receipt must be rerun cleanly after this change; restart/retry, queue accounting, cgroups, and the remaining pool matrix remain open.

### 2026-09-10 (checked-in three-function native replay fixture)

- **WP8/WP9 evidence added locally:** the official PyGhidra exporter created `tests/fixtures/native_snapshot/test_x86_64` from the existing x86-64 fixture on the installed Ghidra 12.1.3 runtime. Its manifest validates and contains exactly three successful savefiles and Java oracles (`_add`, `_multiply`, `entry`). `tests/test_native_replay_integration.py` is opt-in through `GNSDK_BUILD_DIR` so ordinary Python runs remain native-build-free; against `native/build/relwithdebinfo`, the replay unit, differential unit, and three-function real console lane passed 5/5 with every classification exactly `match`. The fixture is a reproducible exporter product, not a hand-authored C baseline.
- **WP6 JVM-free evidence added locally:** `tests/test_native_batch_integration.py` feeds that same fixture through `gnsdk-batch` and strictly classifies all emitted C against the Java oracles. The real batch and console tests passed 2/2. Separately, `env -i PATH=/usr/bin HOME=/nonexistent LANG=C gnsdk-batch --snapshot ...` completed all three functions, so this replay path does not need a Java runtime. `native/bench/environment.json` records the host/tool versions for forthcoming measurements.

### 2026-09-10 (first end-to-end native snapshot batch result)

- **WP6 partial landed locally:** `0586fdf` adds `gnsdk-batch` for `--snapshot` and explicit snapshot-job JSONL. It opens each savefile in the real worker and emits a JSONL decompile result. `d1b9804` makes the standalone Python batch consumer use this actual file-based input/output contract. A real export of `test_x86_64` ran through Python client -> `gnsdk-batch` -> worker and returned `_add` C; `pool_supervisor_smoke` and `gnsdk_batch_version` passed 2/2. This intentionally uses one worker because session affinity and pool-wide routing are not implemented. Queue bounds, multi-worker scheduling, retries, cgroups, resource classifications, and the required fault matrix remain open.

### 2026-09-10 (first real native console replay match)

- **WP9 partial landed locally:** `e0aaabc` adds `ConsoleReplayer`, which runs the real upstream console with `SLEIGHHOME` set to the compiled home, restores a savefile, loads its recorded function name, decompiles, and extracts C between standalone console markers without discarding leading source layout. A fresh real PyGhidra export of `test_x86_64` then replayed `_add` through `decomp_console`; strict canonical differential classification was `match`. The focused replay plus classifier suite passed 3/3. The report CLI, committed fixture snapshot, multi-function run, and full differential lane remain required.

### 2026-09-09 (native Python/Rust consumers and usable shared target)

- **WP11 partial landed locally:** `af8cde6` adds the dependency-free Python ctypes package and a real shared-library raw-image decompile test. It also fixes the CMake target graph: `gnsdk` and `gnsdk_shared` now depend on compiled SLEIGH definitions, so a direct shared-target build creates a usable SLEIGH home instead of an empty directory. The Python suite passed 3/3 against `libgnsdk.so`; `abi_shared_exports` passed 1/1. `e9afc08` adds the Rust workspace: bindgen reads frozen `gnsdk.h`, the safe Session wrapper is `!Send + !Sync`, and its x86-64 example produced real decompiled C. CI cannot yet truthfully build this lane from a normal checkout because the standalone upstream-CMake submodule commit is local-only; no deceptive workflow was added.
- **Still required:** the Rust consumer needs a publish/install policy, the JSONL batch executable is not implemented, and CI can only be enabled after the gitlink target is fetchable by GitHub Actions.

### 2026-09-09 (export/batch verified; pool and fuzz foundations added)

- **WP8 landed locally:** `71c749b` exports a read-only PyGhidra program into a manifest plus one savefile/XML/options bundle per selected function. The transaction guard permits only the proven empty PyGhidra bootstrap transaction and rejects real caller mutations. `tests/test_native_snapshot_export_integration.py` passed 9/9 against the installed Ghidra 12.1.3 runtime, and `tests/test_native_snapshot_manifest.py` passed 30/30.
- **WP10 landed locally:** `b9f7ded` adds bounded private-pool PyGhidra decompilation and preserves existing corpus persistence behavior. Its unit suite passed 12/12 and the real serial-versus-two-thread integration test passed with byte-identical C text.
- **WP6 remains incomplete, but its tested foundation landed locally:** `28a9dfa` adds a `posix_spawn` supervisor with dedicated stdin/stdout protocol pipes, HELLO negotiation, pidfds when supported, and a SIGUSR1 -> SIGTERM -> SIGKILL deadline ladder. `ctest --test-dir native/build/relwithdebinfo -R '^pool_supervisor_smoke$' --output-on-failure` passed 1/1 against two fake workers. The full fault matrix, respawn policy, JSONL batch CLI, cgroups, and real pool tests remain required.
- **WP7 partial landed locally:** `27828fb` adds Debug/RelWithDebInfo/ASan/UBSan/libFuzzer presets and a chunk-boundary fuzzer for the production protocol decoder. `cmake --preset fuzz -S native`, build of `protocol_fuzzer`, and `protocol_fuzzer -runs=1000 -seed=12345` passed. Sanitizer CTest lanes and a checked-in corpus remain required.
- **Next:** implement the batch/replay runners and their report artifacts, then finish pool fault handling, bindings, CI, benchmarks, and all merge-gate lanes. No package described as partial above is a completed work package.

### 2026-09-09 (real worker e2e and narrow differential core)

- **Landed:** `13e3729` adds `gnsdk-worker` over the frozen protocol and C ABI: HELLO negotiation, raw/snapshot sessions, DISASM/LIFT/DECOMPILE, SIGUSR1 cancellation, parent-death signal, and self-applied address-space/CPU rlimits. Its real-worker test ran HELLO -> OPEN_RAW -> DECOMPILE -> BYE against compiled x86-64 SLEIGH specs and passed: `ctest --test-dir native/build/relwithdebinfo -R '^worker_e2e$' --output-on-failure -j1` (1/1). `gnsdk-selftest`, protocol roundtrip, fake-worker smoke, and its full misbehavior matrix also passed from the CTest log. `c5d77a9` and `8eda04f` add the intentionally narrow canonicalization and the strict `match` / `mismatch-layout-only` / `mismatch-content` / `native-crash` classifier; their focused pytest suites passed.
- **Partial:** WP8 remains uncommitted. The real PyGhidra export test still reaches an unresolved transaction-lifecycle condition after `open_program(..., analyze=True)`; no snapshot manifest was created and the export suite is not green. The implementation must preserve the read-only transaction requirement while repairing the fixture/program lifecycle.
- **Next:** finish console/batch replay and report writing; then repair and re-run the real exporter before committing WP8. Pool supervision, fuzzing, bindings, CI, and benchmark work are still absent and remain required by the merge gate.

### 2026-09-09 (upstream CMake repaired; downstream audit)

- **WP3/WP4, green and committed locally:** `fdca4b6` adds the public C ABI, session lifecycle implementation, and direct lifecycle tests; `d2180d8` registers the protocol round-trip and fake-worker misbehavior matrix; `14c6963` adds `gnsdk-selftest`. `ctest --test-dir native/build/relwithdebinfo --output-on-failure -j1` passed 22/22 before the selftest was added. `ctest --test-dir native/build/relwithdebinfo -R '^gnsdk_selftest$' --output-on-failure` then passed 1/1 and the executable printed real x86-64 SLEIGH disassembly (`PUSH RBP`, `MOV RBP,RSP`, `XOR EAX,EAX`, `POP RBP`, `RET`) plus Ghidra `12.1.3` provenance. The post-analysis PyGhidra export integration remains open: `getCurrentTransactionInfo()` can retain a stale record after analysis, so the exporter now consults the current transaction id where available; the real export suite still requires a clean captured result before WP8 is committed.

- **WP1/WP2, green and committed locally:** `vendor/ghidra` commit `7309d92206` adds the standalone CMake entrypoint and the three reviewed SLEIGH smoke fixtures; parent commit `496a366` advances the gitlink. `cmake --build native/build/upstream -j4 && ctest --test-dir native/build/upstream --output-on-failure` passed all 10 tests, including `decomp_unittests` (204/204), every smoke fixture, `no_jvm_runtime`, and `no_ghidra_process_symbols`. Unit coverage required compiling the Toy, PowerPC, and MIPS processor definitions in addition to x86, ARM, and AARCH64. Smoke output had process-address instability in LOAD/STORE space IDs; the smoke printer now emits the semantic `spaceid[ram]` token, and repeated x86-64 runs hash identically.
- **WP3 is not commit-ready:** `cmake -S native -B native/build/relwithdebinfo ...` fails at generation because `native/sdk/CMakeLists.txt` declares `src/abi.cpp`, but that implementation is absent. The C ABI header and session internals remain uncommitted work until a complete boundary implementation and lifecycle tests exist.
- **WP4 is not commit-ready:** fake-worker/protocol test sources exist, but `native/tests/` has no `CMakeLists.txt`, so these tests are not part of any build or ctest target.
- **WP8 unit schema is green; real export is blocked by the fixture:** `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run pytest -q tests/test_native_snapshot_manifest.py tests/test_parallel_decompile_unit.py` passed 40 checks. `tests/test_native_snapshot_export_integration.py` then failed because its `pyghidra.open_program(..., analyze=True)` fixture retains a current analysis transaction. The exporter correctly rejects that state before exporting; do not weaken its transaction precondition. Repair the fixture/program lifecycle and rerun the real export suite before committing WP8.

### 2026-09-09 (first run interrupted; packages restarted)

- **WP0, verified on disk:** worktree HEAD is `2db9f47` "wip: native SDK contracts and protocol codec snapshot" on `feat/native-sdk`, on top of `85e0238` (the pointer move) and master `22cbd8a`. `vendor/ghidra` is a linked worktree on `native-sdk/cmake-standalone`; `git describe --tags --abbrev=0` prints `Ghidra_12.1.3_build`, plain `describe --tags` prints `Ghidra_12.1.3_build-1-gf323dec82f` because the branch now carries one commit (`f323dec82f` "wip: standalone CMake helper modules"). HEAD records that commit as the gitlink. `$HOME/ghidra-install/ghidra_12.1.3_PUBLIC/Ghidra/application.properties` has `application.version=12.1.3`. `.venv` still reports pyghidra 3.0.2. `native/bench/environment.json` does not exist. WP0 boxes stay open until the `pypkg` install and the environment file are verified.
- **First agent run interrupted.** WP1, WP2, WP3, WP4, WP8, and WP10 were restarted on 2026-09-09 and are in progress. No box in those packages is checked; no verification command from those packages has been recorded here.
- **On disk at the time of this delta (unverified, not built):** upstream subtree has `cpp/cmake/{CheckMakefileManifest,GhidraDecompSources,NoJvmCheck,SleighCompileSpecs}.cmake`, `GhidraDecompilerConfig.cmake.in`, and `cmake/smoke/`; no `cpp/CMakeLists.txt` yet. AgentDecompile side has `native/conformance/status_codes.json`, `native/sdk/include/gnsdk/gnsdk.h`, `native/worker/{protocol.hpp,protocol.cpp,json_min.hpp,json_min.cpp,CMakeLists.txt}`. Missing: `native/CMakeLists.txt`, `src/agentdecompile_recovery/native_snapshot/`, `src/agentdecompile_cli/mcp_utils/parallel_decompile.py`, `scripts/bench_native_sdk.py`, `.github/workflows/native-sdk.yml`, and every `tests/test_native_*` and `tests/test_parallel_decompile_*` file.
- **Docs landed in this delta:** the row for this plan in `docs/plans/README.md`, `docs/brainstorms/2026-09-08-ghidra-native-sdk-requirements.md`, and the STRATEGY track "Native decompiler tier (JVM-free replay)". The priority ladder is unchanged and the ladder plan stays the `active_living_plan`. Still owed by the owning agents: README/USAGE subsection, the Tier 1 line in `src/agentdecompile_cli/CLAUDE.md` section 20 and the tiered-re-analysis skill, `native/README.md`, upstream `cpp/cmake/README.md`.

### 2026-09-08 (plan opened)

- **WP0, verified on disk:** worktree `.claude/worktrees/native-sdk` is on `feat/native-sdk`; HEAD `85e0238` "chore: pin vendor/ghidra to Ghidra_12.1.3_build for the native SDK series" on top of master `22cbd8a`. `vendor/ghidra/.git` is a file (linked worktree of the module repo, no second clone), branch `native-sdk/cmake-standalone`, `git describe --tags` prints `Ghidra_12.1.3_build` (`8b4c91d4d5`). Ghidra 12.1.3 is installed at `$HOME/ghidra-install/ghidra_12.1.3_PUBLIC` (`application.version=12.1.3`, build date 2026-Aug-17).
- **WP0, not yet verified:** `.venv` still reports pyghidra 3.0.2 (the 12.1.3 `pypkg` install has not been confirmed); `native/bench/environment.json` does not exist yet. Boxes stay open.
- **In progress by parallel agents:** WP1, WP2 (upstream subtree), WP3 (sdk), WP4 (protocol), WP8 (exporter), WP10 (Java batch and bench). At the time of this delta the only file under `native/` in the worktree is `native/.gitignore`; no `CMakeLists.txt` exists yet in the upstream subtree and `src/agentdecompile_recovery/native_snapshot/` does not exist yet.
- **Docs in this delta:** this plan was opened. The row in `docs/plans/README.md`, `docs/brainstorms/2026-09-08-ghidra-native-sdk-requirements.md`, and the STRATEGY track had not landed when the first agent run was interrupted; see the 2026-09-09 delta.
- **Host recorded for the bench environment file (to be written by WP0/WP10):** cmake 4.3.0, ninja 1.13.2, gcc 16.2.1, clang 22.1.8, OpenJDK 21.0.11, podman 5.8.4, 12 CPUs, 31 GB RAM, system pyghidra 3.1.0, `.venv` pyghidra 3.0.2.

---

## Deferred backlog

Unchecked. Each item names the RFC id it comes from. None of these is in progress.

- [ ] **P06 (Java side).** Java additions to `DecompilerCallback` or `ParallelDecompiler`. Needs a Gradle/JDK toolchain and maintainer agreement. The Python-over-JPype batch API (WP10) is the v0 answer.
- [ ] **P08.** Database and cache optimization for repeated decompiles.
- [ ] **P09.** In-process concurrency. Blocked on an audit of the non-reentrant XML, bison, and flex parsers and on a real teardown upstream.
- [ ] **P10.** JVM-free ingestion and loaders. v0 export still needs Ghidra to load and analyze the program.
- [ ] **P11.** Release and compatibility graduation: an ABI stability declaration needs two independent consumers over time.
- [ ] **X01.** GraalVM.
- [ ] Binary snapshot schema v1: compression, multi-function archive.
- [ ] nanobind binding behind the same `session.py` surface.
- [ ] MCP `decompile-functions-batch` tool over WP10's API.
- [ ] The upstream PR itself: needs a fork remote and maintainer contact per `CONTRIBUTING.md`; content is WP1 and WP2 files only, squashed, manifest check re-run against master.

---

## Sources & Research

- `~/.claude/plans/rfc-and-implementation-structured-dongarra.md` (approved plan; outside the repo).
- `STRATEGY.md` (priority ladder, tracks). `docs/plans/README.md` (living vs frozen).
- `docs/plans/2026-07-24-perf-recovery-one-shot-living-plan.md` Baseline table (the one measured number).
- `src/agentdecompile_cli/mcp_utils/decompiler_util.py` `_configure_decompiler_for_program` (shared option source).
- `src/agentdecompile_recovery/corpus/decompile_text.py` `persist_text`, `pending_addrs`.
- `vendor/ghidra` at `Ghidra_12.1.3_build`: `Ghidra/Features/Decompiler/src/decompile/cpp/{Makefile,libdecomp.cc,sleigh_arch.cc,xml_arch.cc,consolemain.cc,ghidra_process.cc,slaformat.cc,signature_ghidra.cc}`, `Ghidra/Features/Decompiler/src/main/java/ghidra/app/decompiler/DecompInterface.java`, `Ghidra/Framework/Project/src/main/java/ghidra/util/Lock.java`, `CONTRIBUTING.md`.
- `.github/workflows/test-headless.yml` (Ghidra install and `pypkg` steps to copy).
