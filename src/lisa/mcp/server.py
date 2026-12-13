"""Model Context Protocol (MCP) stdio server for LISA.

A thin adapter over the CLI-result contract: every tool invokes the same code
paths as ``python -m lisa ... --format json`` and returns the
``lisa.cli-result/v1alpha1`` envelope unchanged. No verification logic lives
here; independent verifiers remain the only correctness judges.

Protocol facts verified 2026-12 against modelcontextprotocol.io and the
modelcontextprotocol specification repository:

- stdio transport: newline-delimited UTF-8 JSON-RPC 2.0 messages; messages
  must not contain embedded newlines; stdout carries protocol messages only;
  stderr may carry logging.
- Legacy revisions (2024-11-05 through 2025-11-25): the client opens with an
  ``initialize`` request, the server answers with capabilities, and the
  client then sends ``notifications/initialized`` before normal operation.
- Modern revision 2026-07-28: the protocol core is stateless. Every request
  carries its protocol version in
  ``params._meta["io.modelcontextprotocol/protocolVersion"]``; servers must
  implement ``server/discover``; unsupported versions are rejected with error
  code -32022 whose ``data`` lists the supported versions.
- This server is dual-era, as the 2026-07-28 versioning document describes:
  an ``initialize`` request selects legacy semantics, while requests carrying
  modern per-request ``_meta`` are served statelessly. Tool semantics are
  identical across eras.
- Error taxonomy: unknown tool names and malformed requests are JSON-RPC
  protocol errors; input validation and operational failures are tool
  execution errors reported in results with ``isError: true``. A negative
  oracle verdict (envelope ``ok`` false with ``exit_code`` 1) is data for the
  solver to act on, not a tool error.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from importlib.resources import files
from typing import Any

from .. import __version__
from ..cli import main as cli_main
from ..hashing import canonical_json

JSONRPC_PARSE_ERROR = -32700
JSONRPC_INVALID_REQUEST = -32600
JSONRPC_METHOD_NOT_FOUND = -32601
JSONRPC_INVALID_PARAMS = -32602
MCP_UNSUPPORTED_PROTOCOL_VERSION = -32022

LATEST_LEGACY_VERSION = "2025-11-25"
SUPPORTED_LEGACY_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SUPPORTED_MODERN_VERSIONS = ("2026-07-28",)
SUPPORTED_VERSIONS = SUPPORTED_MODERN_VERSIONS + SUPPORTED_LEGACY_VERSIONS

MODERN_PROTOCOL_VERSION_KEY = "io.modelcontextprotocol/protocolVersion"
MODERN_SERVER_INFO_KEY = "io.modelcontextprotocol/serverInfo"

SERVER_NAME = "lisa"
SERVER_TITLE = "LISA verification control plane"

SERVER_INSTRUCTIONS = (
    "LISA verification control plane: the solver proposes, the independent oracle decides. "
    "Solver loop: (1) lisa_inspect the task with role 'solver' — verifier expectations are "
    "deliberately omitted from that view; (2) copy the task input files into your own scratch "
    "workspace and edit them there; (3) lisa_verify the workspace — the oracle verdict is the "
    "only valid correctness signal and solver self-assessment is not evidence. A failed "
    "verification (ok=false with exit_code=1) is oracle data to act on, not a tool error. "
    "lisa_validate checks fixture structure without running anything. lisa_run executes a "
    "suite with the deterministic offline mock provider — a harness regression floor, never "
    "a model benchmark."
)

_NO_ID = object()


def _envelope_output_schema() -> dict[str, Any]:
    """Load the canonical CLI-result schema so tool output schemas never drift from it."""

    schema_path = files("lisa").joinpath("schemas", "cli-result.schema.json")
    return json.loads(schema_path.read_text(encoding="utf-8"))


def _string_property(description: str) -> dict[str, Any]:
    return {"type": "string", "minLength": 1, "description": description}


def _build_tools() -> list[dict[str, Any]]:
    output_schema = _envelope_output_schema()

    def tool(
        name: str,
        description: str,
        properties: dict[str, Any],
        required: list[str],
        *,
        read_only: bool,
        idempotent: bool,
    ) -> dict[str, Any]:
        return {
            "name": name,
            "description": description,
            "inputSchema": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
            "outputSchema": output_schema,
            "annotations": {
                "readOnlyHint": read_only,
                "destructiveHint": False,
                "idempotentHint": idempotent,
                "openWorldHint": False,
            },
        }

    task_dir = _string_property("Path to the task directory containing task.yaml (or the task.yaml file itself).")
    return [
        tool(
            "lisa_validate",
            "Validate one LISA task fixture without running a solver. Returns the CLI-result envelope whose "
            "result summarizes task id, kind, input file count, expectation count, and the iteration bound.",
            {"task_dir": task_dir},
            ["task_dir"],
            read_only=True,
            idempotent=True,
        ),
        tool(
            "lisa_inspect",
            "Return a role-scoped machine-readable view of one LISA task. Role 'solver' deliberately omits "
            "oracle verifier expectations — a solver must use it; roles 'author' and 'verifier' include them "
            "for fixture authoring and debugging.",
            {
                "task_dir": task_dir,
                "role": {
                    "type": "string",
                    "enum": ["solver", "author", "verifier"],
                    "default": "solver",
                    "description": "Task-view role; defaults to 'solver'.",
                },
            },
            ["task_dir"],
            read_only=True,
            idempotent=True,
        ),
        tool(
            "lisa_verify",
            "Independently verify a copied candidate workspace against a task's oracle expectations. Never "
            "invokes a solver and never mutates the workspace. The verdict in the envelope result "
            "(passed/completed plus per-check evidence) is the only valid correctness signal. ok=false with "
            "exit_code=1 is a negative oracle verdict to repair against, not a tool failure.",
            {
                "task_dir": task_dir,
                "workspace": _string_property(
                    "Path to the copied candidate workspace to judge. Must be a real directory, not a symlink."
                ),
            },
            ["task_dir", "workspace"],
            read_only=True,
            idempotent=True,
        ),
        tool(
            "lisa_run",
            "Run every task in a fixture suite end to end with the deterministic offline mock provider, "
            "writing evidence bundles, a suite summary, and a report under out_dir. This exercises harness "
            "wiring as a regression floor; mock pass counts are not a model benchmark.",
            {
                "suite_dir": _string_property("Suite directory containing direct-child task directories."),
                "out_dir": _string_property("Output root for evidence bundles and the suite summary; created if missing."),
            },
            ["suite_dir", "out_dir"],
            read_only=False,
            idempotent=False,
        ),
    ]


_TOOLS = _build_tools()
_TOOLS_BY_NAME = {tool["name"]: tool for tool in _TOOLS}

# Each validator returns an actionable error message for the caller, or None.
# Keys map to whether the argument is required.


def _check_string_arguments(arguments: dict[str, Any], allowed: dict[str, bool]) -> str | None:
    unknown = sorted(set(arguments) - set(allowed))
    if unknown:
        return f"unknown argument(s) {', '.join(unknown)!r}; allowed arguments: {', '.join(sorted(allowed))}"
    for key, required in allowed.items():
        value = arguments.get(key)
        if value is None:
            if required:
                return f"missing required argument {key!r}"
            continue
        if not isinstance(value, str) or not value:
            return f"argument {key!r} must be a non-empty string"
    return None


def _validate_tool_arguments(name: str, arguments: dict[str, Any]) -> str | None:
    if name == "lisa_validate":
        return _check_string_arguments(arguments, {"task_dir": True})
    if name == "lisa_verify":
        return _check_string_arguments(arguments, {"task_dir": True, "workspace": True})
    if name == "lisa_run":
        return _check_string_arguments(arguments, {"suite_dir": True, "out_dir": True})
    if name == "lisa_inspect":
        error = _check_string_arguments(arguments, {"task_dir": True, "role": False})
        if error is not None:
            return error
        role = arguments.get("role", "solver")
        if role not in {"solver", "author", "verifier"}:
            return f"argument 'role' must be one of: solver, author, verifier (got {role!r})"
        return None
    return f"unknown tool {name!r}"


def _tool_argv(name: str, arguments: dict[str, Any]) -> list[str]:
    if name == "lisa_validate":
        return ["validate", "--task", arguments["task_dir"], "--format", "json"]
    if name == "lisa_inspect":
        return ["inspect", "--task", arguments["task_dir"], "--role", arguments.get("role", "solver"), "--format", "json"]
    if name == "lisa_verify":
        return ["verify", "--task", arguments["task_dir"], "--workspace", arguments["workspace"], "--format", "json"]
    if name == "lisa_run":
        return ["run", "--suite", arguments["suite_dir"], "--out", arguments["out_dir"], "--format", "json"]
    raise ValueError(f"unknown tool {name!r}")


def _crash_envelope(command: str, message: str) -> dict[str, Any]:
    """Synthesize a schema-conformant envelope when the CLI adapter itself fails loudly."""

    return {
        "schema_version": "lisa.cli-result/v1alpha1",
        "command": command,
        "lisa_version": __version__,
        "ok": False,
        "exit_code": 2,
        "result": None,
        "warnings": [],
        "errors": [{"code": "INTERNAL_ERROR", "type": "MCPAdapterError", "message": message}],
    }


def _invoke_cli_envelope(argv: list[str]) -> dict[str, Any]:
    """Run the CLI in-process and parse the single JSON envelope it writes to stdout.

    The CLI's JSON mode already converts expected operational failures into an
    error envelope with exit code 2. Only adapter-level breakage (unparseable
    output, argparse rejection, unexpected exceptions) reaches the fallback
    envelopes, and those failures surface to the caller as tool errors rather
    than being swallowed.
    """

    command = argv[0] if argv else "unknown"
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            cli_main(argv)
    except SystemExit as exc:
        return _crash_envelope(command, f"argument parser rejected MCP-constructed arguments (SystemExit {exc.code})")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as exc:
        # The CLI already converts expected operational failures into an error
        # envelope internally, so these are unexpected escapes. They surface as
        # a loud tool error for this one request instead of killing the whole
        # stdio session; anything more exotic still crashes the server loudly.
        return _crash_envelope(command, f"unexpected {type(exc).__name__}: {exc}")
    text = buffer.getvalue()
    try:
        envelope = json.loads(text)
    except json.JSONDecodeError:
        return _crash_envelope(command, "CLI stdout was not a parseable JSON envelope")
    if not isinstance(envelope, dict) or envelope.get("schema_version") != "lisa.cli-result/v1alpha1":
        return _crash_envelope(command, "CLI stdout was not one lisa.cli-result/v1alpha1 object")
    return envelope


class LisaMcpServer:
    """Dual-era newline-delimited JSON-RPC server exposing LISA CLI primitives as MCP tools."""

    def __init__(self) -> None:
        self.tools = _TOOLS

    # --- response helpers -------------------------------------------------

    def _encode(self, payload: Any) -> bytes:
        # compact canonical JSON ends with exactly one newline and contains no
        # embedded newlines, which is the stdio framing the spec mandates.
        return canonical_json(payload, pretty=False).encode("utf-8")

    @staticmethod
    def _error_response(msg_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
        error: dict[str, Any] = {"code": code, "message": message}
        if data is not None:
            error["data"] = data
        return {"jsonrpc": "2.0", "id": msg_id, "error": error}

    @staticmethod
    def _result_response(msg_id: Any, result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": msg_id, "result": result}

    # --- framing entry point ----------------------------------------------

    def handle_payload(self, payload: bytes | str) -> bytes | None:
        """Handle one newline-delimited message; return the response line, or None for notifications."""

        try:
            message = json.loads(payload)
        except ValueError as exc:
            # Covers JSONDecodeError and the UnicodeDecodeError raised for
            # non-UTF-8 bytes; both are parse-level failures.
            return self._encode(self._error_response(None, JSONRPC_PARSE_ERROR, f"Parse error: invalid JSON ({exc})"))
        if isinstance(message, list):
            if not message:
                return self._encode(self._error_response(None, JSONRPC_INVALID_REQUEST, "Invalid Request: empty batch"))
            responses = [response for response in (self._dispatch(item) for item in message) if response is not None]
            if not responses:
                return None
            return self._encode(responses)
        response = self._dispatch(message)
        if response is None:
            return None
        return self._encode(response)

    # --- request dispatch ---------------------------------------------------

    def _dispatch(self, message: Any) -> dict[str, Any] | None:
        if not isinstance(message, dict):
            return self._error_response(None, JSONRPC_INVALID_REQUEST, "Invalid Request: message must be a JSON-RPC object")
        msg_id = message.get("id", _NO_ID)
        if msg_id is _NO_ID or msg_id is None:
            # Notifications never produce responses, including unknown or
            # malformed ones; ignoring them gracefully is spec-compliant.
            return None
        method = message.get("method")
        if not isinstance(method, str):
            return self._error_response(msg_id, JSONRPC_INVALID_REQUEST, "Invalid Request: method must be a string")
        params = message.get("params") if isinstance(message.get("params"), dict) else {}

        modern = False
        if method != "server/discover":
            version = self._modern_protocol_version(params)
            if version is not None:
                if version not in SUPPORTED_VERSIONS:
                    return self._error_response(
                        msg_id,
                        MCP_UNSUPPORTED_PROTOCOL_VERSION,
                        "Unsupported protocol version",
                        {"supported": list(SUPPORTED_VERSIONS), "requested": version},
                    )
                modern = version in SUPPORTED_MODERN_VERSIONS

        if method == "initialize":
            return self._result_response(msg_id, self._initialize_result(params))
        if method == "server/discover":
            return self._result_response(msg_id, self._discover_result())
        if method == "ping":
            return self._result_response(msg_id, self._modern_result({}, modern))
        if method == "tools/list":
            return self._result_response(msg_id, self._modern_result({"tools": self.tools}, modern))
        if method == "tools/call":
            return self._handle_tools_call(msg_id, message.get("params"), modern)
        return self._error_response(msg_id, JSONRPC_METHOD_NOT_FOUND, f"Method not found: {method!r}")

    @staticmethod
    def _modern_protocol_version(params: dict[str, Any]) -> str | None:
        meta = params.get("_meta")
        if isinstance(meta, dict):
            version = meta.get(MODERN_PROTOCOL_VERSION_KEY)
            if isinstance(version, str):
                return version
        return None

    def _modern_result(self, result: dict[str, Any], modern: bool) -> dict[str, Any]:
        """Identify the server in result ``_meta`` when serving modern-era requests."""

        if modern:
            decorated = dict(result)
            meta = dict(decorated.get("_meta") or {})
            meta[MODERN_SERVER_INFO_KEY] = {"name": SERVER_NAME, "version": __version__}
            decorated["_meta"] = meta
            return decorated
        return result

    # --- lifecycle and discovery --------------------------------------------

    @staticmethod
    def _initialize_result(params: dict[str, Any]) -> dict[str, Any]:
        requested = params.get("protocolVersion")
        if isinstance(requested, str) and requested in SUPPORTED_LEGACY_VERSIONS:
            negotiated = requested
        else:
            # initialize is a legacy-only method; an unrecognized or modern
            # version negotiates down to the latest legacy revision, and the
            # client decides whether to continue (per legacy version rules).
            negotiated = LATEST_LEGACY_VERSION
        return {
            "protocolVersion": negotiated,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "title": SERVER_TITLE, "version": __version__},
            "instructions": SERVER_INSTRUCTIONS,
        }

    @staticmethod
    def _discover_result() -> dict[str, Any]:
        return {
            "resultType": "complete",
            "supportedVersions": list(SUPPORTED_VERSIONS),
            "capabilities": {"tools": {"listChanged": False}},
            "_meta": {MODERN_SERVER_INFO_KEY: {"name": SERVER_NAME, "version": __version__}},
            "instructions": SERVER_INSTRUCTIONS,
        }

    # --- tools/call -----------------------------------------------------------

    def _handle_tools_call(self, msg_id: Any, raw_params: Any, modern: bool) -> dict[str, Any]:
        if not isinstance(raw_params, dict):
            return self._error_response(msg_id, JSONRPC_INVALID_PARAMS, "Invalid params: tools/call requires an object")
        name = raw_params.get("name")
        arguments = raw_params.get("arguments", {})
        if not isinstance(name, str) or not isinstance(arguments, dict):
            return self._error_response(
                msg_id,
                JSONRPC_INVALID_PARAMS,
                "Invalid params: tools/call requires string 'name' and object 'arguments'",
            )
        if name not in _TOOLS_BY_NAME:
            return self._error_response(msg_id, JSONRPC_INVALID_PARAMS, f"Unknown tool: {name}")

        validation_error = _validate_tool_arguments(name, arguments)
        if validation_error is not None:
            return self._result_response(msg_id, self._tool_error_result(validation_error, modern))

        envelope = _invoke_cli_envelope(_tool_argv(name, arguments))
        return self._result_response(msg_id, self._tool_envelope_result(envelope, modern))

    def _tool_envelope_result(self, envelope: dict[str, Any], modern: bool) -> dict[str, Any]:
        # Exit codes 0 and 1 are both completed oracle/control-plane outcomes;
        # only exit code 2 (operational or adapter failure) is a tool error.
        is_error = envelope.get("exit_code") == 2
        result: dict[str, Any] = {
            "content": [{"type": "text", "text": canonical_json(envelope, pretty=True)}],
            "structuredContent": envelope,
            "isError": is_error,
        }
        if modern:
            result["resultType"] = "complete"
        return self._modern_result(result, modern)

    def _tool_error_result(self, message: str, modern: bool) -> dict[str, Any]:
        result: dict[str, Any] = {
            "content": [{"type": "text", "text": f"Invalid arguments: {message}"}],
            "isError": True,
        }
        if modern:
            result["resultType"] = "complete"
        return self._modern_result(result, modern)


def _input_stream() -> Any:
    return getattr(sys.stdin, "buffer", sys.stdin)


def _write_line(data: bytes) -> None:
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(data)
        buffer.flush()
        return
    sys.stdout.write(data.decode("utf-8"))
    sys.stdout.flush()


def serve() -> int:
    """Serve newline-delimited JSON-RPC on stdio until the client closes stdin."""

    server = LisaMcpServer()
    for raw_line in _input_stream():
        if isinstance(raw_line, str):
            raw_line = raw_line.encode("utf-8")
        line = raw_line.strip()
        if not line:
            continue
        response = server.handle_payload(line)
        if response is not None:
            _write_line(response)
    return 0


def main() -> int:
    try:
        return serve()
    except BrokenPipeError:
        # The client vanished mid-write; there is nothing left to report to.
        # Any other unexpected exception propagates, printing a traceback on
        # stderr and exiting nonzero — the loudest possible failure.
        return 0
