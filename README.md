# AgentDecompile

**Recover readable source across related binaries, with AI-ready Ghidra tools and byte-backed proof.**

Give AgentDecompile a family of compiled binaries plus their existing Ghidra analysis. It is the higher-level reverse-engineering workbench around Ghidra: it relates each real build, cross-matches code and data, recovers C/C++ that can compile to match the originals, and exposes supported ABI, event, argument, memory, graphics and runtime knowledge for Lua/native shim, DLL, hook and code-cave workflows. The target binaries remain distinct; there is no fictitious merged executable.

AgentDecompile exposes live Ghidra state through the open [Model Context Protocol (MCP)](https://modelcontextprotocol.io), alongside its shared recovery and runtime workflows, so agents and people can use functions, references, memory, cross-matches, and decompilation instead of guessing from filenames. AI can propose or operate tools, but the deterministic workflow does not require an AI service and model output is never proof. See the [consolidated user intent](docs/USER_INTENT.md) for exact inputs, outputs, pipeline, supported WASM/graphics/runtime surfaces, and proof boundaries.

[Quick start](#installation) · [Usage guide](USAGE.md) · [Tool list](TOOLS_LIST.md) · [Docs site](https://arrenkaetris.github.io/AgentDecompile/) · [Doc index](docs/INDEX.md)

```mermaid
flowchart TD
  A[MCP client] --> B[mcp-agentdecompile or agentdecompile-mcp]
  A --> C[agentdecompile-server streamable-http]
  B --> D[AgentDecompile runtime]
  C --> D
  D --> E[PyGhidra and Ghidra projects]
  D --> F[75 canonical tools, 71 advertised, 4 GUI-only]
  D --> G[Corpus pipeline]
```

## What it does

1. **Analyze with agents** — MCP tools read live Ghidra state (functions, xrefs, memory, decompilation) instead of guessing from file names.
2. **Recover rebuildable C** — The reconstruct pipeline only promotes functions that compile and pass objdiff with zero differences. Everything else stays in advisory folders with honest labels.
3. **Run your way** — Stdio for desktop MCP clients, HTTP at `/mcp` for scripts and remote use, optional browser UI when you start the server locally.

A finished dashboard job is not a match. Verified C requires compile plus objdiff 0; terminal recovery additionally requires a fresh whole-image byte-identical rebuild, with C+assembly-floor and max-C variants separately measured.

Source lives at [github.com/arrenkaetris/AgentDecompile](https://github.com/arrenkaetris/AgentDecompile). The published container image is still `docker.io/bolabaden/agentdecompile-mcp`. The Pages site is [arrenkaetris.github.io/AgentDecompile](https://arrenkaetris.github.io/AgentDecompile/).

## Installation

Pick one start path. Use **stdio** if your editor or Claude Desktop will spawn the server. Use **HTTP** if you want a URL you can point the CLI or another client at. Use **Docker** if you want Ghidra and the server in one image.

### 1. Stdio (desktop MCP clients)

```bash
uv run mcp-agentdecompile
# or, without a local checkout:
uvx --from git+https://github.com/arrenkaetris/AgentDecompile mcp-agentdecompile
```

Success: the MCP client stays connected and can call `tools/list`.

### 2. HTTP / uvx

```bash
uv run agentdecompile-server -t streamable-http
# or:
uvx --from git+https://github.com/arrenkaetris/AgentDecompile agentdecompile-server -t streamable-http
```

The MCP endpoint is `http://127.0.0.1:8080/mcp`. `/` and `/api` are metadata only. `/api/mcp` is not supported.

```bash
uv run agentdecompile-cli --server-url http://127.0.0.1:8080/mcp tool --list-tools
```

**Current recovery operations:** reuse the existing listener on 8080. Inspect
`GET /api/v1/actions` and submit work through the advertised catalog.
Do not start a second server, Vite on 5174, a watcher or an alternate port.
[AGENTS.md](AGENTS.md) owns process/mission rules. Startup commands above are
installation reference, not instructions to replace an active owner.

For a browser IDE, set `VITE_AGENTDECOMPILE_WEB_IDE_URL` while building or
running Vite and expose the same origin to the dashboard process as either
`AGENTDECOMPILE_WEB_IDE_URL` or `VITE_AGENTDECOMPILE_WEB_IDE_URL`. Embedding
also requires `VITE_AGENTDECOMPILE_WEB_IDE_EMBED=1` and a browser IDE whose
frame policy permits this dashboard origin; otherwise the workbench keeps the
external browser-IDE link as the honest fallback.

Success: the CLI prints the advertised tool list.

From source:

```bash
git clone https://github.com/arrenkaetris/AgentDecompile.git
cd AgentDecompile
uv sync
export GHIDRA_INSTALL_DIR=/path/to/ghidra
```

### 3. Docker

```bash
docker run --rm \
  --add-host host.docker.internal:host-gateway \
  -p 8080:8080 \
  docker.io/bolabaden/agentdecompile-mcp:latest
```

Then point a client at `http://127.0.0.1:8080/mcp`. For a client that spawns stdio:

```bash
docker run --rm -i \
  --add-host host.docker.internal:host-gateway \
  --entrypoint /ghidra/venv/bin/agentdecompile-server \
  docker.io/bolabaden/agentdecompile-mcp:latest \
  -t stdio
```

.NET/IL decompilation needs [ilspycmd](https://github.com/icsharpcode/ILSpy) separately (`dotnet tool install -g ilspycmd`). It is not a pip extra.

## First-run environment

| Variable | Purpose |
|----------|---------|
| `GHIDRA_INSTALL_DIR` | Local Ghidra install (source checkouts) |
| `AGENT_DECOMPILE_MCP_SERVER_URL` | CLI connect URL, usually `http://127.0.0.1:8080/mcp` |
| `AGENT_DECOMPILE_GHIDRA_SERVER_HOST` / `_PORT` / `_USERNAME` / `_PASSWORD` | Ghidra Server (shared repos). With `AGENT_DECOMPILE_AUTH_ENABLED` on, `_USERNAME` / `_PASSWORD` are also the MCP HTTP auth pair |

HTTP examples in this README bind `127.0.0.1`. Do not set `AGENT_DECOMPILE_HOST=0.0.0.0` without `AGENT_DECOMPILE_AUTH_ENABLED` and a firewall. See [docs/MCP_CONFIGURATION_SECURITY.md](docs/MCP_CONFIGURATION_SECURITY.md).

The full env-var and HTTP-header catalog lives in [USAGE.md](USAGE.md).

## Corpus recovery

For more than one build, use the corpus actions advertised on 8080. Register each binary. Mark the STABS/DWARF build as `--donor`. Recover a function once on the easy build, then propagate. Do not re-analyze a Ghidra program that already has analysis. A green dashboard label is not proof.

Implementation CLI reference (current recovery uses the 8080 catalog):

```bash
uv run agentdecompile-corpus init --id my-corpus --out target/corpus.json
uv run agentdecompile-corpus add-binary --corpus target/corpus.json \
  --id debug-build --path /path/to/debug-binary --debug stabs --donor
uv run agentdecompile-corpus run --corpus target/corpus.json \
  --snapshot-dir target/extracts --work-dir target/corpus-run --stop-after compile
```

`--stop-after compile` stops after donor C compiles. It is not a byte match. The workbench is `/dashboard` on the same HTTP server as `/mcp` (default 8080).

The [interface guide](src/agentdecompile_recovery/corpus/dashboard/frontend/README.md) distinguishes the static workbench source from the React frontend and its packaged routes. Use the current 8080 serving mode; source or asset presence does not prove a completed migration.

Cross-build identity is a `logical_id`, not a virtual address. After the store has bindings, inspect `corpus.export-hookpack` in the live catalog. Its implementation CLI equivalent is:

```bash
uv run agentdecompile-corpus export-hookpack --db target/corpus.sqlite --out target/hookpack.json
```

KotorPhasor already loads v1 packs, but exported names/build profiles and ABI adapters still require alignment. Resolution, installation, calls and observed behavior have separate gates. [Runtime reuse](docs/RUNTIME_REUSE.md) is useful before whole-image recovery and does not count original-code execution as recovered source.

Contract: [docs/CORPUS_PIPELINE.md](docs/CORPUS_PIPELINE.md). Bet: [STRATEGY.md](STRATEGY.md). Single-binary reconstruct (not the default): [docs/CRITICAL_PATH.md](docs/CRITICAL_PATH.md).

## Next

- Day-to-day CLI, sessions, Web UI, and failures: [USAGE.md](USAGE.md)
- Tool parameters: [TOOLS_LIST.md](TOOLS_LIST.md)
- Windows / Podman: [docs/Podman-Windows-Complete-Setup-Guide.md](docs/Podman-Windows-Complete-Setup-Guide.md)
- Security reports: [SECURITY.md](SECURITY.md)
- Vocabulary: [CONCEPTS.md](CONCEPTS.md)
- Full map: [docs/INDEX.md](docs/INDEX.md)

CLI command recipes belong in USAGE. This file only changes when install or start-path text changes.

## License

GNU Affero General Public License v3.0. See [LICENSE](LICENSE).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
