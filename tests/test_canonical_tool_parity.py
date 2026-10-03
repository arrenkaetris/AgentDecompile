from __future__ import annotations

import asyncio
import json

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, ClassVar, cast
from unittest.mock import MagicMock

import agentdecompile_cli.mcp_server.program_metadata as program_metadata_module
import agentdecompile_cli.mcp_server.providers.dissect as dissect_module
import agentdecompile_cli.mcp_server.providers.prompts as prompts_module
import pytest

from agentdecompile_cli.bridge import AgentDecompileMcpClient, ClientError
from agentdecompile_cli.mcp_server.providers.dataflow import DataFlowToolProvider
from agentdecompile_cli.mcp_server.providers.decompiler import DecompilerToolProvider
from agentdecompile_cli.mcp_server.providers.dissect import GetFunctionAioToolProvider
from agentdecompile_cli.mcp_server.providers.prompts import PromptToolProvider
from agentdecompile_cli.mcp_server.providers.script import ScriptToolProvider
from agentdecompile_cli.mcp_server.providers.search_everything import SearchEverythingToolProvider
from agentdecompile_cli.mcp_server.response_formatter import _render_execute_script, _render_get_function
from agentdecompile_cli.mcp_server.tool_providers import ToolProvider, ToolProviderManager, create_success_response
from agentdecompile_cli.registry import DISABLED_GUI_ONLY_TOOLS, Tool, _build_advertised_tools, get_active_tool_surface_profile, get_advertised_tools_for_list, resolve_tool_name
from mcp import types

if TYPE_CHECKING:
    from agentdecompile_cli.launcher import ProgramInfo  # pyright: ignore[reportMissingImports]
    from ghidra.program.model.listing import (  # pyright: ignore[reportMissingTypeStubs, reportMissingImports, reportMissingModuleSource]  # noqa: F401, E408
        Function as GhidraFunction,
        Program as GhidraProgram,
    )


class DummyResponseFormatProvider(ToolProvider):
    HANDLERS: ClassVar[dict[str, str]] = {"dummyresponseformat": "_handle"}

    def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name="dummy-response-format",
                description="Test helper tool",
                inputSchema={"type": "object", "properties": {}},
            )
        ]

    async def _handle(self, args: dict[str, object]) -> list[types.TextContent]:
        return create_success_response({"success": True, "payload": {"value": 7}})


class DummyGetFunctionProvider(ToolProvider):
    HANDLERS: ClassVar[dict[str, str]] = {"getfunction": "_handle"}

    def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name="get-function",
                description="Test helper get-function tool",
                inputSchema={"type": "object", "properties": {}},
            )
        ]

    async def _handle(self, args: dict[str, object]) -> list[types.TextContent]:
        return create_success_response(
            {
                "tool": "get-function",
                "name": "entry",
                "address": "1000004b0",
                "signature": "void entry(void)",
                "metadata": {"sizeBytes": 1},
                "decompilation": "void entry(void) { }",
                "disassembly": {"instructions": [], "count": 0, "truncated": False},
                "callers": [],
                "callees": [],
                "crossReferences": [],
                "outboundReferences": [],
                "comments": {},
                "labels": [],
                "bookmarks": [],
                "stackFrame": {},
                "memoryBlock": {},
                "namespace": "Global",
                "targetFunction": {"name": "entry", "address": "1000004b0"},
                "callGraphTree": {"callers": [], "callees": []},
                "callerDetails": [],
                "calleeDetails": [],
            }
        )


class DummyRequestedProgramProvider(ToolProvider):
    HANDLERS: ClassVar[dict[str, str]] = {"dummyrequestedprogram": "_handle"}

    def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name="dummy-requested-program",
                description="Test helper requested-program tool",
                inputSchema={"type": "object", "properties": {"programPath": {"type": "string"}}},
            )
        ]

    async def _handle(self, _arguments: dict[str, object], *, program_info=None) -> list[types.TextContent]:
        return create_success_response(
            {
                "success": True,
                "programPath": str(getattr(program_info, "file_path", "")),
                "programName": str(getattr(program_info, "name", "")),
            }
        )


@pytest.mark.asyncio
async def test_direct_provider_call_uses_lifecycle_fallback_and_preserves_explicit_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    domain_file = SimpleNamespace(
        getPathname=lambda: "/prog/lifecycle.exe",
        getSharedProjectURL=lambda _ref: None,
        getProjectLocator=lambda: None,
    )
    lifecycle_info = SimpleNamespace(
        program=SimpleNamespace(getDomainFile=lambda: domain_file),
        file_path="/prog/lifecycle.exe",
    )
    provider = DummyResponseFormatProvider(program_info=lifecycle_info)
    monkeypatch.setattr(
        program_metadata_module,
        "collect_project_context",
        lambda _session_id: {"activeProgram": "/prog/session.exe"},
    )

    lifecycle_result = await provider.call_tool(
        "dummy-response-format",
        {"responseFormat": "json"},
    )
    none_result = await provider.call_tool(
        "dummy-response-format",
        {"responseFormat": "json"},
        program_info=None,
    )

    lifecycle_context = json.loads(lifecycle_result[0].text)["projectContext"]
    assert lifecycle_context["scope"] == "target-program"
    assert lifecycle_context["activeProgram"] == "/prog/lifecycle.exe"
    assert "projectContext" not in json.loads(none_result[0].text)
    assert provider.program_info is lifecycle_info


@pytest.mark.asyncio
async def test_prompt_dispatch_keeps_lifecycle_context_and_wrapper(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def info(path):
        domain_file = SimpleNamespace(
            getPathname=lambda: path,
            getSharedProjectURL=lambda _ref: None,
            getProjectLocator=lambda: None,
        )
        return SimpleNamespace(
            program=SimpleNamespace(getDomainFile=lambda: domain_file),
            file_path=path,
        )

    lifecycle_info = info("/prog/a.exe")
    override_info = info("/prog/b.exe")
    provider = PromptToolProvider()
    provider.program_info = lifecycle_info
    lifecycle_wrapper = object()
    provider.ghidra_tools = lifecycle_wrapper
    setter = MagicMock(wraps=provider.set_program_info)
    monkeypatch.setattr(provider, "set_program_info", setter)
    monkeypatch.setattr(
        program_metadata_module,
        "collect_project_context",
        lambda _session_id: {"activeProgram": "/prog/session.exe"},
    )
    monkeypatch.setattr(
        prompts_module.prompt_providers,
        "list_prompts",
        lambda: [types.Prompt(
            name="scope-probe",
            description="Inspect a program",
            arguments=[types.PromptArgument(name="target", description="Program", required=True)],
        )],
    )
    expected_prompts = [{
        "name": "scope-probe",
        "description": "Inspect a program",
        "arguments": [{"name": "target", "description": "Program", "required": True}],
    }]

    override_result = await provider.call_tool("list-prompts", {}, program_info=override_info)
    override_payload = json.loads(override_result[0].text)
    assert override_payload["prompts"] == expected_prompts
    assert override_payload["projectContext"]["activeProgram"] == "/prog/b.exe"
    assert provider.program_info is lifecycle_info
    assert provider.ghidra_tools is lifecycle_wrapper
    setter.assert_not_called()

    none_result = await provider.call_tool("list-prompts", {}, program_info=None)
    none_payload = json.loads(none_result[0].text)
    assert none_payload["prompts"] == expected_prompts
    assert "projectContext" not in none_payload
    assert provider.program_info is lifecycle_info
    assert provider.ghidra_tools is lifecycle_wrapper
    setter.assert_not_called()

    # Case/punctuation aliases still pass through the same normalized boundary.
    fallback_result = await provider.call_tool("LIST_PROMPTS", {"RESPONSE FORMAT": "json"})
    fallback_payload = json.loads(fallback_result[0].text)
    assert fallback_payload["prompts"] == expected_prompts
    assert fallback_payload["projectContext"]["activeProgram"] == "/prog/a.exe"
    assert provider.program_info is lifecycle_info
    assert provider.ghidra_tools is lifecycle_wrapper
    setter.assert_not_called()


class DummyControlOutcomeProvider(ToolProvider):
    """No-keyword control handler for failure and cancellation dispatch paths."""

    HANDLERS: ClassVar[dict[str, str]] = {"dummycontroloutcome": "_handle"}

    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def _handle(self, args: dict[str, object]) -> list[types.TextContent]:
        self.started.set()
        if args["outcome"] == "exception":
            raise RuntimeError("Control handler failed")
        await self.release.wait()
        return create_success_response({"success": True})


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["exception", "cancellation"])
@pytest.mark.parametrize("empty_override", [False, True])
async def test_control_failure_preserves_lifecycle_state(
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
    empty_override: bool,
) -> None:
    provider = DummyControlOutcomeProvider()
    lifecycle_info = SimpleNamespace(program=None, path="/prog/a.exe")
    provider.program_info = lifecycle_info
    lifecycle_wrapper = object()
    provider.ghidra_tools = lifecycle_wrapper
    setter = MagicMock(wraps=provider.set_program_info)
    monkeypatch.setattr(provider, "set_program_info", setter)
    override_info = None if empty_override else SimpleNamespace(program=None, path="/prog/b.exe")

    call = asyncio.create_task(provider.call_tool(
        "DUMMY_CONTROL_OUTCOME", {"OUT-COME": outcome}, program_info=override_info,
    ))
    try:
        await asyncio.wait_for(provider.started.wait(), timeout=3)
        assert provider.program_info is lifecycle_info
        assert provider.ghidra_tools is lifecycle_wrapper
        if outcome == "cancellation":
            call.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(call, timeout=3)
        else:
            result = await asyncio.wait_for(call, timeout=3)
            assert json.loads(result[0].text)["success"] is False
            assert "Control handler failed" in result[0].text
    finally:
        provider.release.set()
        if not call.done():
            call.cancel()
            await asyncio.gather(call, return_exceptions=True)
    assert provider.program_info is lifecycle_info
    assert provider.ghidra_tools is lifecycle_wrapper
    setter.assert_not_called()


@pytest.mark.asyncio
async def test_manager_override_without_program_path_binds_response_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manager = ToolProviderManager()
    manager._register(DummyResponseFormatProvider())
    override_info = SimpleNamespace(
        program=None,
        path="/prog/override.exe",
        name="override.exe",
    )
    monkeypatch.setattr(
        program_metadata_module,
        "collect_project_context",
        lambda _session_id: {"activeProgram": "/prog/session.exe"},
    )

    result = await manager.call_tool(
        "dummy-response-format",
        {"responseFormat": "json"},
        program_info=override_info,
    )

    context = json.loads(result[0].text)["projectContext"]
    assert context["scope"] == "target-program"
    assert context["activeProgram"] == "/prog/override.exe"


class DummyImportBinaryProvider(ToolProvider):
    """Mirrors the shape of ImportExportToolProvider._handle_import (import_export.py ~1682-1728):
    the handler resolves its own freshly-imported program_info and passes it directly to
    create_success_response, independent of whatever call-scoped program_info the manager
    dispatched with. import-binary's "path" argument does not alias to "programpath"
    (registry.py TOOL_PARAM_ALIASES), so the manager calls it with program_info=None.
    """

    # HANDLERS key must be the real "importbinary" norm name: ToolProviderManager.call_tool
    # special-cases norm_name == "importbinary" to skip its own program-resolution-from-"path"
    # pass (tool_providers.py ~2712), which is what makes it dispatch with program_info=None
    # instead of erroring out before ever reaching this handler.
    HANDLERS: ClassVar[dict[str, str]] = {"importbinary": "_handle"}

    def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name="import-binary",
                description="Test helper import-binary tool",
                inputSchema={"type": "object", "properties": {"path": {"type": "string"}}},
            )
        ]

    async def _handle(self, args: dict[str, object], *, program_info=None) -> list[types.TextContent]:
        # The real handler ignores the incoming (manager-scoped) program_info for the
        # response it builds once a program has actually been imported; it binds the
        # response to the just-imported program instead.
        assert program_info is None
        domain_file = SimpleNamespace(
            getPathname=lambda: "/imported.exe",
            getSharedProjectURL=lambda _ref: None,
            getProjectLocator=lambda: SimpleNamespace(
                getMarkerFile=lambda: SimpleNamespace(getAbsolutePath=lambda: "/projects/demo.gpr"),
                getName=lambda: "demo",
            ),
        )
        imported_info = SimpleNamespace(
            program=SimpleNamespace(getDomainFile=lambda: domain_file),
            name="imported.exe",
        )
        return create_success_response(
            {
                "success": True,
                "importedPrograms": [{"programName": "imported.exe", "programPath": "/imported.exe"}],
            },
            program_info=imported_info,
        )


@pytest.mark.asyncio
async def test_import_binary_self_attaches_context_despite_manager_none_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R2: a project open, no active program, manager dispatches import-binary with
    program_info=None (the restored 3fedee3 contract skips manager-level injection for
    an explicit None). The response must still carry projectContext.projectPath because
    the import handler attaches it itself from the program it just resolved.
    """
    manager = ToolProviderManager()
    manager._register(DummyImportBinaryProvider())
    monkeypatch.setattr(
        program_metadata_module,
        "collect_project_context",
        lambda _session_id: {"activeProgram": "/prog/session.exe"},
    )

    result = await manager.call_tool(
        "import-binary",
        {"path": "/tmp/game.exe", "responseFormat": "json"},
        program_info=None,
    )

    context = json.loads(result[0].text)["projectContext"]
    assert context["scope"] == "target-program"
    assert context["activeProgram"] == "/imported.exe"
    assert context["projectPath"] == "/projects/demo.gpr"


class FakeProgram:
    def __init__(self, name: str) -> None:
        self._name: str = name

    def getName(self) -> str:
        return self._name

    def getMemory(self):
        return None

    def getListing(self):
        return None

    def getFunctionManager(self):
        return None

    def getSymbolTable(self):
        return None

    def getReferenceManager(self):
        return None

    def getDataTypeManager(self):
        return None

    def getLanguage(self):
        return None

    def getCompilerSpec(self):
        return None

    def getAddressFactory(self):
        return None

    def getBookmarkManager(self):
        return None

    def getEquateTable(self):
        return None

    def getExternalManager(self):
        return None

    def getRegister(self):
        return None

    def getProgramContext(self):
        return None


class FakeFunction:
    def __init__(self, name: str = "entry", entry: str = "1400019b0") -> None:
        self._name: str = name
        self._entry: str = entry

    def getEntryPoint(self) -> str:
        return self._entry

    def getName(self) -> str:
        return self._name

    def getSignature(self) -> str:
        return f"undefined {self._name}(void)"

    def getBody(self) -> object:
        return object()

    def getCalledFunctions(self, monitor: object) -> list[object]:
        return []


class FakeFunctionManager:
    def __init__(self, entry: str, func: FakeFunction) -> None:
        self._entry: str = entry
        self._func: FakeFunction = func

    def getFunctionContaining(self, addr: str) -> FakeFunction | None:
        if addr == self._entry:
            return self._func
        return None


@pytest.mark.asyncio
async def test_analyze_data_flow_falls_back_to_resolved_function_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    entry: str = "1400019b0"
    func: FakeFunction = FakeFunction(entry=entry)
    provider: DataFlowToolProvider = DataFlowToolProvider(program_info=SimpleNamespace(program=object(), decompiler=None))  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(provider, "_require_program", lambda **kwargs: None)
    monkeypatch.setattr(provider, "_get_function_manager", lambda program, **kwargs: FakeFunctionManager(entry, func))
    monkeypatch.setattr(provider, "_resolve_address", lambda value, program=None, **kwargs: None)
    monkeypatch.setattr(provider, "_resolve_function", lambda value, program=None, **kwargs: func)

    captured: dict[str, object] = {}

    async def fake_dispatch_handler(args, direction: str, dispatch: object, **kwargs):
        captured.update(kwargs)
        return ["ok"]

    monkeypatch.setattr(provider, "_dispatch_handler", fake_dispatch_handler)

    result: list[str] | Any = await provider._handle({"addressorsymbol": "entry", "direction": "backward"}, program_info=provider.program_info)

    assert result == ["ok"], "Expected to get result from fake_dispatch_handler"
    assert captured["addr"] == entry, "Expected to fall back to function entry address"
    assert captured["func"] is func, "Expected to use resolved function for data flow analysis"


def test_get_function_data_flow_uses_entry_when_seed_address_cannot_resolve(monkeypatch: pytest.MonkeyPatch) -> None:
    entry: str = "1400019b0"
    func: GhidraFunction = cast("GhidraFunction", FakeFunction(entry=entry))
    provider: GetFunctionAioToolProvider = GetFunctionAioToolProvider(program_info=SimpleNamespace(program=None, decompiler=None)) # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(provider, "_resolve_address", lambda value, program=None, **kwargs: None)
    monkeypatch.setattr(provider, "_collect_metadata", lambda current_func: {"size": 1, "returnType": "undefined", "callingConvention": "unknown"})
    monkeypatch.setattr(provider, "_collect_callers", lambda current_func, limit: [])
    monkeypatch.setattr(provider, "_collect_callees", lambda current_func, limit: [])
    monkeypatch.setattr(provider, "_collect_namespace", lambda current_func: {})
    monkeypatch.setattr(provider, "_collect_all_comments", lambda program, body, view: {})
    monkeypatch.setattr(provider, "_collect_labels", lambda program, body: [])
    monkeypatch.setattr(provider, "_collect_xrefs", lambda program, entry_point, limit: [])
    monkeypatch.setattr(provider, "_collect_outbound_refs", lambda program, body, limit: [])
    monkeypatch.setattr(provider, "_collect_bookmarks", lambda program, body: [])
    monkeypatch.setattr(provider, "_collect_stack_frame", lambda current_func: {})
    monkeypatch.setattr(provider, "_collect_memory_block", lambda program, entry_point: {"name": ".text", "start": entry, "end": entry, "size": 1, "permissions": {}})
    monkeypatch.setattr(dissect_module, "collect_function_tags", lambda current_func: [])

    captured: dict[str, object] = {}

    def fake_collect_function_data_flow(program, current_func, seed_address, **kwargs):
        captured["seed_address"] = seed_address
        return {
            "direction": kwargs["direction"],
            "address": str(seed_address),
            "seedCount": 0,
            "analysisDepth": kwargs["max_depth"],
            "pcode": [],
            "note": "No P-code operations mapped directly to the requested address",
        }

    monkeypatch.setattr(dissect_module, "collect_function_data_flow", fake_collect_function_data_flow)

    details = provider._collect_function_details(
        func,
        cast("GhidraProgram", object()),
        timeout=30,
        max_instructions=20,
        max_refs=10,
        max_callers=5,
        max_callees=5,
        data_flow_direction="backward",
        data_flow_address="missing-symbol",
        data_flow_max_ops=25,
        data_flow_max_depth=4,
        include_code=False,
        program_info=provider.program_info,
    )

    assert captured["seed_address"] == entry, "Expected to fall back to function entry address"
    assert details["dataFlow"]["address"] == entry, "Expected data flow address to match function entry"


def test_search_everything_maps_vtable_aliases_to_vtables_scope() -> None:
    provider = SearchEverythingToolProvider()

    scopes = provider._collect_scopes({"scopes": ["vtable", "vftable", "vtables"]})

    assert scopes == ["vtables"]


def test_render_get_function_includes_data_flow_section() -> None:
    rendered = _render_get_function(
        {
            "name": "entry",
            "address": "1400019b0",
            "signature": "undefined entry(void)",
            "metadata": {"size": 1, "returnType": "undefined", "callingConvention": "unknown"},
            "decompilation": "",
            "disassembly": {"instructions": [], "count": 0, "truncated": False},
            "comments": {},
            "labels": [],
            "callers": [],
            "callees": [],
            "crossReferences": [],
            "outboundReferences": [],
            "tags": [],
            "bookmarks": [],
            "stackFrame": {},
            "memoryBlock": {},
            "dataFlow": {
                "direction": "backward",
                "address": "1400019b0",
                "seedCount": 0,
                "analysisDepth": 4,
                "pcode": [],
                "note": "No P-code operations mapped directly to the requested address",
            },
        }
    )

    assert "### Data flow (backward)" in rendered
    assert "**Seed address:** `1400019b0`" in rendered


@pytest.mark.asyncio
async def test_tool_provider_manager_honors_response_format_json() -> None:
    manager = ToolProviderManager()
    manager._register(DummyResponseFormatProvider())

    result = await manager.call_tool("dummy-response-format", {"responseFormat": "json"})

    assert len(result) == 1
    assert result[0].text == '{"success": true, "payload": {"value": 7}}'


@pytest.mark.asyncio
async def test_get_function_honors_response_format_json() -> None:
    manager = ToolProviderManager()
    manager._register(DummyGetFunctionProvider())

    result = await manager.call_tool("get-function", {"responseFormat": "json"})

    assert len(result) == 1
    assert result[0].text.startswith('{"tool": "get-function"')
    assert not result[0].text.startswith("## Function:")


def test_decompile_function_is_advertised_by_default() -> None:
    manager = ToolProviderManager()
    manager.register_all_providers()

    tool_names = {tool.name for tool in manager.list_tools()}

    assert "decompile-function" in tool_names


def test_decompile_function_description_mentions_recovery_profile() -> None:
    provider = DecompilerToolProvider()
    tool = provider.list_tools()[0]
    assert "recovery source language profile" in tool.description
    assert "C-like pseudocode" not in tool.description


def test_default_surface_advertises_all_non_gui_canonical_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "AGENTDECOMPILE_TOOL_SURFACE",
        "AGENT_DECOMPILE_TOOL_SURFACE",
        "AGENTDECOMPILE_ENABLE_LEGACY_TOOLS",
        "AGENTDECOMPILE_SHOW_LEGACY_TOOLS",
        "AGENTDECOMPILE_ENABLE_TOOLS",
        "AGENT_DECOMPILE_ENABLE_TOOLS",
        "AGENTDECOMPILE_DISABLE_TOOLS",
        "AGENT_DECOMPILE_DISABLE_TOOLS",
        "AGENTDECOMPILE_AUTO_CHECKIN",
        "AGENT_DECOMPILE_AUTO_CHECKIN",
    ):
        monkeypatch.delenv(name, raising=False)

    advertised = _build_advertised_tools()

    assert get_active_tool_surface_profile() == "full"
    assert len(advertised) == len(Tool) - len(DISABLED_GUI_ONLY_TOOLS)
    assert {tool.value for tool in DISABLED_GUI_ONLY_TOOLS}.isdisjoint(advertised)
    assert "list-functions" in advertised
    assert "get-functions" in advertised
    assert "search-code" in advertised


TIER01_RUN_TOOLS = (
    "run-file-triage",
    "run-external-re-scan",
    "run-batch-decompile",
    "run-batch-export-gzf",
    "run-batch-bsim-signatures",
    "run-batch-sast-scan",
    "run-decomp-match",
    "reconstruct",
    "status",
    "claim-report",
    "export-context",
    "acquisition-query",
)


@pytest.mark.unit
def test_all_tier01_run_tools_advertised() -> None:
    advertised = set(get_advertised_tools_for_list())
    missing = [name for name in TIER01_RUN_TOOLS if name not in advertised]
    assert not missing, f"Tier 0–1 run-* tools not advertised: {missing}"


def test_canonical_semantic_tool_names_do_not_resolve_to_replacements() -> None:
    for tool_name in (
        "decompile-function",
        "get-call-graph",
        "get-functions",
        "gen-callgraph",
        "search-code",
        "search-constants",
        "search-strings",
        "search-symbols",
    ):
        assert resolve_tool_name(tool_name) == tool_name


@pytest.mark.asyncio
async def test_decompile_function_supports_batch_and_rich_flags(monkeypatch: pytest.MonkeyPatch) -> None:
    program = cast("GhidraProgram", FakeProgram("sample"))
    functions = {
        "entry": cast("GhidraFunction", FakeFunction("entry", "1000")),
        "helper": cast("GhidraFunction", FakeFunction("helper", "1010")),
    }
    provider = DecompilerToolProvider(program_info=SimpleNamespace(program=program, decompiler=None))  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(provider, "_require_program", lambda **kwargs: None)
    monkeypatch.setattr(provider, "_resolve_function", lambda identifier, program=None, **kwargs: functions.get(identifier))
    monkeypatch.setattr(
        provider,
        "_decompile_with_ghidra_api",
        lambda func, current_program, timeout, **kwargs: create_success_response(
            {
                "function": func.getName(),
                "name": func.getName(),
                "address": str(func.getEntryPoint()),
                "signature": str(func.getSignature()),
                "decompilation": f"void {func.getName()}(void) {{}}",
            }
        ),
    )
    monkeypatch.setattr(provider, "_collect_callees", lambda func: [{"name": "callee", "address": "1020"}])
    monkeypatch.setattr(provider, "_collect_referenced_strings", lambda current_program, func: [{"address": "2000", "value": "hello"}])
    monkeypatch.setattr(provider, "_collect_xrefs", lambda current_program, func: [{"from": "3000", "to": str(func.getEntryPoint()), "type": "CALL"}])

    result = await provider.call_tool(
        "decompile-function",
        {
            "nameOrAddress": ["entry", "helper"],
            "includeCallees": True,
            "includeStrings": True,
            "includeXrefs": True,
            "timeout": 17,
        },
    )

    payload = json.loads(result[0].text)
    assert payload["count"] == 2
    assert [row["function"] for row in payload["results"]] == ["entry", "helper"]
    assert payload["results"][0]["code"] == "void entry(void) {}"
    assert payload["results"][0]["callees"] == [{"name": "callee", "address": "1020"}]
    assert payload["results"][0]["referencedStrings"] == [{"address": "2000", "value": "hello"}]
    assert payload["results"][0]["xrefs"] == [{"from": "3000", "to": "1000", "type": "CALL"}]


def test_get_function_decompile_uses_decompile_function_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    program = cast("GhidraProgram", FakeProgram("sample"))
    func = cast("GhidraFunction", FakeFunction("entry", "1000"))
    provider = GetFunctionAioToolProvider(program_info=SimpleNamespace(program=program, decompiler=None))  # pyright: ignore[reportArgumentType]
    captured: dict[str, object] = {}

    def fake_decompile_payload(self, current_func, current_program, timeout, **kwargs):
        captured["function"] = current_func
        captured["program"] = current_program
        captured["timeout"] = timeout
        return {"decompilation": "void entry(void) {}", "code": "void entry(void) {}"}

    monkeypatch.setattr(DecompilerToolProvider, "decompile_function_payload", fake_decompile_payload)

    assert provider._decompile(func, program, 17, program_info=provider.program_info) == "void entry(void) {}"
    assert captured == {"function": func, "program": program, "timeout": 17}


@pytest.mark.asyncio
async def test_execute_script_reports_executed_program_in_json() -> None:
    provider: ScriptToolProvider = ScriptToolProvider(
        program_info=SimpleNamespace(
            program=cast("ProgramInfo", FakeProgram("sample_target_b.exe")),
            flat_api=None,
            decompiler=None,
            name="sample_target_b.exe",
            file_path="/prog/sample_target_b.exe",
        )
    )

    result = await provider._handle_execute({"code": "__result__ = currentProgram.getName()", "programPath": "/prog/sample_target_b.exe"}, program_info=getattr(provider, "program_info", None))

    assert len(result) == 1
    assert '"executedProgram": {"path": "/prog/sample_target_b.exe", "name": "sample_target_b.exe"}' in result[0].text
    assert '"result": "sample_target_b.exe"' in result[0].text


@pytest.mark.asyncio
async def test_execute_script_ignores_gpr_path_argument_for_program_resolution() -> None:
    provider: ScriptToolProvider = ScriptToolProvider(
        program_info=SimpleNamespace(
            program=cast("ProgramInfo", FakeProgram("sample_target_b.exe")),
            flat_api=None,
            decompiler=None,
            name="sample_target_b.exe",
            file_path="/prog/sample_target_b.exe",
        )
    )

    result = await provider._handle_execute(
        {"code": "__result__ = currentProgram.getName()", "path": r"C:\Users\developer\my_project.gpr"}
    , program_info=getattr(provider, "program_info", None))

    assert len(result) == 1
    assert '"executedProgram": {"path": "/prog/sample_target_b.exe", "name": "sample_target_b.exe"}' in result[0].text
    assert 'my_project.gpr' not in result[0].text
    assert '"result": "sample_target_b.exe"' in result[0].text


def test_render_execute_script_includes_executed_program() -> None:
    rendered: str = _render_execute_script(
        {
            "success": True,
            "result": "[]",
            "executedProgram": {
                "name": "sample_target_b.exe",
                "path": "/prog/sample_target_b.exe",
            },
        }
    )

    assert "**Executed Program:** `sample_target_b.exe`" in rendered
    assert "**Program Path:** `/prog/sample_target_b.exe`" in rendered


@pytest.mark.asyncio
async def test_tool_provider_manager_uses_requested_program_for_provider_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    manager: ToolProviderManager = ToolProviderManager()
    provider: DummyRequestedProgramProvider = DummyRequestedProgramProvider()
    manager._register(provider)
    manager.set_program_info(
        SimpleNamespace(
            program=cast("GhidraProgram", FakeProgram("JadeEmpire_pc_2005.exe")),
            flat_api=None,
            decompiler=None,
            name="JadeEmpire_pc_2005.exe",
            file_path="/JE/JadeEmpire_pc_2005.exe",
        )
    )

    requested_program_info: SimpleNamespace = SimpleNamespace(
        program=cast("GhidraProgram", FakeProgram("sample_target_a.exe")),
        flat_api=None,
        decompiler=None,
        name="sample_target_a.exe",
        file_path="/prog/sample_target_a.exe",
    )

    async def _fake_activate(session_id: str, program_path: str) -> SimpleNamespace:
        return requested_program_info

    monkeypatch.setattr(manager, "_activate_requested_program", _fake_activate)

    result = await manager.call_tool(
        "dummy-requested-program",
        {"programPath": "/prog/sample_target_a.exe", "responseFormat": "json"},
    )

    assert len(result) == 1
    assert '"programPath": "/prog/sample_target_a.exe"' in result[0].text
    assert '"programName": "sample_target_a.exe"' in result[0].text


@pytest.mark.asyncio
async def test_tool_provider_manager_does_not_treat_gpr_path_as_program_request(monkeypatch: pytest.MonkeyPatch) -> None:
    manager: ToolProviderManager = ToolProviderManager()
    provider: DummyRequestedProgramProvider = DummyRequestedProgramProvider()
    manager._register(provider)

    active_program_info: SimpleNamespace = SimpleNamespace(
        program=cast("GhidraProgram", FakeProgram("sample_target_a.exe")),
        flat_api=None,
        decompiler=None,
        name="sample_target_a.exe",
        file_path="/prog/sample_target_a.exe",
    )
    manager.set_program_info(active_program_info)

    async def _unexpected_activate(_session_id: str, program_path: str) -> SimpleNamespace:
        raise AssertionError(f"manager attempted to activate project marker as a program: {program_path}")

    monkeypatch.setattr(manager, "_activate_requested_program", _unexpected_activate)

    result = await manager.call_tool(
        "dummy-requested-program",
        {"path": r"C:\Users\developer\my_project.gpr", "responseFormat": "json"},
    )

    assert len(result) == 1
    assert '"programPath": "/prog/sample_target_a.exe"' in result[0].text
    assert '"programName": "sample_target_a.exe"' in result[0].text


def test_extract_result_uses_text_from_model_like_error_content() -> None:
    client = AgentDecompileMcpClient(url="http://127.0.0.1:8080/mcp/message")

    with pytest.raises(ClientError, match="program-resolution-failed"):
        client._extract_result(
            {
                "isError": True,
                "content": [SimpleNamespace(text="program-resolution-failed: requested program path was not found")],
            }
        )
