from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

COMPLIANT_DOCKERFILE = """\
FROM python:3.12-slim
WORKDIR /app
COPY app.py .
EXPOSE 8080
USER app
CMD ["python","app.py"]
"""

TASK_ID = "dockerfile-latest-no-user"


class MCPClient:
    """Minimal newline-delimited JSON-RPC client driving one server subprocess."""

    def __init__(self, proc: subprocess.Popen[bytes]) -> None:
        self.proc = proc
        self._next_id = 0
        self._lines: queue.Queue[bytes] = queue.Queue()
        self._reader = threading.Thread(target=self._pump, daemon=True)
        self._reader.start()

    def _pump(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self._lines.put(line)
        self._lines.put(b"")  # EOF sentinel: the server closed stdout

    def send_raw(self, payload: bytes) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(payload + b"\n")
        self.proc.stdin.flush()

    def read_line(self, timeout: float = 60.0) -> bytes:
        line = self._lines.get(timeout=timeout)
        assert line, "server closed stdout without responding"
        return line

    def request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        message: dict = {"jsonrpc": "2.0", "id": self._next_id, "method": method}
        if params is not None:
            message["params"] = params
        self.send_raw(json.dumps(message).encode("utf-8"))
        response = json.loads(self.read_line())
        assert response["jsonrpc"] == "2.0"
        assert response["id"] == self._next_id
        return response

    def notify(self, method: str, params: dict | None = None) -> None:
        message: dict = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        self.send_raw(json.dumps(message).encode("utf-8"))


def spawn_server(repo_root: Path) -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.Popen(
        [sys.executable, "-m", "lisa.mcp"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=repo_root,
        env=env,
    )


@pytest.fixture(scope="module")
def mcp_server(repo_root: Path) -> MCPClient:
    proc = spawn_server(repo_root)
    client = MCPClient(proc)
    yield client
    assert proc.stdin is not None
    proc.stdin.close()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=15)


def call_tool(client: MCPClient, name: str, arguments: dict, params_extra: dict | None = None) -> dict:
    params = {"name": name, "arguments": arguments}
    if params_extra:
        params.update(params_extra)
    return client.request("tools/call", params)


def task_dir(repo_root: Path) -> Path:
    return repo_root / "fixtures" / "infra-config" / TASK_ID


# --- lifecycle ---------------------------------------------------------------


def test_initialize_handshake_legacy(mcp_server: MCPClient) -> None:
    response = mcp_server.request(
        "initialize",
        {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "1.0"},
        },
    )
    result = response["result"]
    assert result["protocolVersion"] == "2025-11-25"
    assert "tools" in result["capabilities"]
    assert result["serverInfo"]["name"] == "lisa"
    assert result["serverInfo"]["version"]
    assert "instructions" in result


def test_initialize_negotiates_unknown_version_to_latest_legacy(mcp_server: MCPClient) -> None:
    response = mcp_server.request(
        "initialize",
        {"protocolVersion": "1999-01-01", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1.0"}},
    )
    assert response["result"]["protocolVersion"] == "2025-11-25"


def test_notifications_are_silently_ignored(mcp_server: MCPClient) -> None:
    mcp_server.notify("notifications/initialized")
    mcp_server.notify("notifications/bogus-custom")
    mcp_server.notify("totally/unknown-notification", {"some": "params"})
    # The next response on the wire must belong to this ping; any answer to a
    # notification would arrive first and misalign the id assertion.
    response = mcp_server.request("ping")
    assert response["result"] == {}


def test_ping_returns_empty_result(mcp_server: MCPClient) -> None:
    response = mcp_server.request("ping")
    assert response["result"] == {}


def test_server_discover_advertises_dual_era_versions(mcp_server: MCPClient) -> None:
    response = mcp_server.request(
        "server/discover",
        {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}},
    )
    result = response["result"]
    assert result["resultType"] == "complete"
    assert "2026-07-28" in result["supportedVersions"]
    assert "2025-11-25" in result["supportedVersions"]
    assert "tools" in result["capabilities"]
    server_info = result["_meta"]["io.modelcontextprotocol/serverInfo"]
    assert server_info["name"] == "lisa"


# --- tools/list ----------------------------------------------------------------


def test_tools_list_exposes_four_lisa_tools(mcp_server: MCPClient) -> None:
    response = mcp_server.request("tools/list")
    tools = {tool["name"]: tool for tool in response["result"]["tools"]}
    assert set(tools) == {"lisa_validate", "lisa_verify", "lisa_inspect", "lisa_run"}
    for name, tool in tools.items():
        schema = tool["inputSchema"]
        assert schema["type"] == "object", name
        assert schema["additionalProperties"] is False, name
        assert schema["required"], name
        assert isinstance(tool["description"], str) and tool["description"], name
        assert tool["outputSchema"]["properties"]["schema_version"]["const"] == "lisa.cli-result/v1alpha1", name

    assert set(tools["lisa_validate"]["inputSchema"]["required"]) == {"task_dir"}
    assert set(tools["lisa_verify"]["inputSchema"]["required"]) == {"task_dir", "workspace"}
    assert set(tools["lisa_run"]["inputSchema"]["required"]) == {"suite_dir", "out_dir"}
    role_schema = tools["lisa_inspect"]["inputSchema"]["properties"]["role"]
    assert role_schema["enum"] == ["solver", "author", "verifier"]


# --- tools/call happy paths ----------------------------------------------------


def assert_cli_envelope(envelope: dict, command: str) -> None:
    assert envelope["schema_version"] == "lisa.cli-result/v1alpha1"
    assert envelope["command"] == command
    assert isinstance(envelope["ok"], bool)
    assert envelope["exit_code"] in (0, 1, 2)
    assert isinstance(envelope["warnings"], list)
    assert isinstance(envelope["errors"], list)
    assert envelope["lisa_version"]


def test_call_validate_fixture(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_validate", {"task_dir": str(task_dir(repo_root))})
    result = response["result"]
    assert result["isError"] is False
    envelope = result["structuredContent"]
    assert_cli_envelope(envelope, "validate")
    assert envelope["ok"] is True
    assert envelope["exit_code"] == 0
    assert envelope["result"]["valid"] is True
    assert envelope["result"]["task_id"] == TASK_ID
    assert envelope["result"]["expectation_count"] > 0


def test_structured_content_matches_text_content(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_validate", {"task_dir": str(task_dir(repo_root))})
    result = response["result"]
    text_blocks = [block for block in result["content"] if block["type"] == "text"]
    assert len(text_blocks) == 1
    assert json.loads(text_blocks[0]["text"]) == result["structuredContent"]


def test_call_verify_unrepaired_workspace_is_negative_verdict_not_error(repo_root: Path, mcp_server: MCPClient) -> None:
    fixture = task_dir(repo_root)
    response = call_tool(
        mcp_server,
        "lisa_verify",
        {"task_dir": str(fixture), "workspace": str(fixture / "input")},
    )
    result = response["result"]
    # A negative oracle verdict is control-plane data: exit_code 1, never isError.
    assert result["isError"] is False
    envelope = result["structuredContent"]
    assert_cli_envelope(envelope, "verify")
    assert envelope["ok"] is False
    assert envelope["exit_code"] == 1
    assert envelope["errors"] == []
    assert envelope["result"]["completed"] is True
    assert envelope["result"]["passed"] is False
    assert envelope["result"]["verification"]["failed_checks"] > 0


def test_call_verify_repaired_workspace_passes(repo_root: Path, mcp_server: MCPClient, tmp_path: Path) -> None:
    fixture = task_dir(repo_root)
    workspace = tmp_path / "workspace"
    shutil.copytree(fixture / "input", workspace)
    (workspace / "Dockerfile").write_text(COMPLIANT_DOCKERFILE, encoding="utf-8")

    response = call_tool(mcp_server, "lisa_verify", {"task_dir": str(fixture), "workspace": str(workspace)})
    result = response["result"]
    assert result["isError"] is False
    envelope = result["structuredContent"]
    assert_cli_envelope(envelope, "verify")
    assert envelope["ok"] is True
    assert envelope["exit_code"] == 0
    assert envelope["result"]["passed"] is True
    assert envelope["result"]["completed"] is True


def test_call_inspect_solver_role_omits_oracle_expectations(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_inspect", {"task_dir": str(task_dir(repo_root)), "role": "solver"})
    envelope = response["result"]["structuredContent"]
    assert_cli_envelope(envelope, "inspect")
    inspection = envelope["result"]
    assert inspection["role"] == "solver"
    assert inspection["oracle_expectations_included"] is False
    assert "expectations" not in json.dumps(inspection["view"])
    assert "verify" not in inspection["view"]


def test_call_inspect_author_role_includes_oracle_expectations(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_inspect", {"task_dir": str(task_dir(repo_root)), "role": "author"})
    inspection = response["result"]["structuredContent"]["result"]
    assert inspection["oracle_expectations_included"] is True
    assert inspection["view"]["verify"]["expectations"]


def test_call_inspect_default_role_is_solver(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_inspect", {"task_dir": str(task_dir(repo_root))})
    inspection = response["result"]["structuredContent"]["result"]
    assert inspection["role"] == "solver"
    assert inspection["oracle_expectations_included"] is False


def test_call_run_suite_offline_mock(repo_root: Path, mcp_server: MCPClient, tmp_path: Path) -> None:
    suite = tmp_path / "suite"
    suite.mkdir()
    shutil.copytree(task_dir(repo_root), suite / TASK_ID)
    out_dir = tmp_path / "out"

    response = call_tool(mcp_server, "lisa_run", {"suite_dir": str(suite), "out_dir": str(out_dir)})
    result = response["result"]
    assert result["isError"] is False
    envelope = result["structuredContent"]
    assert_cli_envelope(envelope, "run")
    assert envelope["ok"] is True
    assert envelope["exit_code"] == 0
    run_result = envelope["result"]
    assert run_result["task_count"] == 1
    assert run_result["status_counts"] == {"solved": 1}
    assert run_result["all_solved"] is True
    evidence_path = Path(run_result["results"][0]["evidence_path"])
    assert evidence_path.is_file()
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert evidence["schema_version"] == "lisa.evidence/v1alpha1"


# --- error taxonomy -------------------------------------------------------------


def test_unknown_method_is_method_not_found(mcp_server: MCPClient) -> None:
    response = mcp_server.request("bogus/method")
    assert response["error"]["code"] == -32601
    assert "bogus/method" in response["error"]["message"]


def test_unknown_tool_is_invalid_params(mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_bogus", {})
    assert response["error"]["code"] == -32602
    assert "Unknown tool" in response["error"]["message"]
    assert "lisa_bogus" in response["error"]["message"]


def test_missing_required_argument_is_tool_execution_error(mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_validate", {})
    result = response["result"]
    assert result["isError"] is True
    assert "task_dir" in result["content"][0]["text"]


def test_invalid_role_is_tool_execution_error(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_inspect", {"task_dir": str(task_dir(repo_root)), "role": "overlord"})
    result = response["result"]
    assert result["isError"] is True
    assert "solver" in result["content"][0]["text"]


def test_unknown_argument_is_tool_execution_error(repo_root: Path, mcp_server: MCPClient) -> None:
    response = call_tool(mcp_server, "lisa_validate", {"task_dir": str(task_dir(repo_root)), "surprise": "x"})
    assert response["result"]["isError"] is True
    assert "surprise" in response["result"]["content"][0]["text"]


def test_nonexistent_task_is_operational_tool_error(mcp_server: MCPClient, tmp_path: Path) -> None:
    missing = tmp_path / "missing-task"
    response = call_tool(mcp_server, "lisa_validate", {"task_dir": str(missing)})
    result = response["result"]
    assert result["isError"] is True
    envelope = result["structuredContent"]
    assert_cli_envelope(envelope, "validate")
    assert envelope["ok"] is False
    assert envelope["exit_code"] == 2
    assert envelope["result"] is None
    assert envelope["errors"][0]["code"] == "OPERATIONAL_ERROR"


def test_malformed_json_is_parse_error(mcp_server: MCPClient) -> None:
    mcp_server.send_raw(b"{not valid json")
    response = json.loads(mcp_server.read_line())
    assert response["error"]["code"] == -32700
    assert response["id"] is None


# --- modern-era (2026-07-28) versioning ------------------------------------------


def test_modern_versioned_request_is_accepted_and_decorated(repo_root: Path, mcp_server: MCPClient) -> None:
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}
    response = call_tool(
        mcp_server,
        "lisa_validate",
        {"task_dir": str(task_dir(repo_root))},
        params_extra={"_meta": meta},
    )
    result = response["result"]
    assert result["resultType"] == "complete"
    assert result["structuredContent"]["ok"] is True
    server_info = result["_meta"]["io.modelcontextprotocol/serverInfo"]
    assert server_info["name"] == "lisa"


def test_unsupported_modern_version_is_rejected(mcp_server: MCPClient) -> None:
    response = mcp_server.request(
        "tools/list",
        {"_meta": {"io.modelcontextprotocol/protocolVersion": "1999-01-01"}},
    )
    assert response["error"]["code"] == -32022
    assert response["error"]["data"]["requested"] == "1999-01-01"
    assert "2026-07-28" in response["error"]["data"]["supported"]


def test_supported_legacy_version_in_meta_is_accepted(repo_root: Path, mcp_server: MCPClient) -> None:
    response = mcp_server.request(
        "tools/list",
        {"_meta": {"io.modelcontextprotocol/protocolVersion": "2025-11-25"}},
    )
    assert "result" in response
    assert len(response["result"]["tools"]) == 4


# --- framing robustness -----------------------------------------------------------


def test_string_request_ids_are_echoed(mcp_server: MCPClient) -> None:
    message = {"jsonrpc": "2.0", "id": "claude-code-style-string-id", "method": "ping"}
    mcp_server.send_raw(json.dumps(message).encode("utf-8"))
    response = json.loads(mcp_server.read_line())
    assert response["id"] == "claude-code-style-string-id"
    assert response["result"] == {}


def test_jsonrpc_batch_is_answered_as_batch(mcp_server: MCPClient) -> None:
    batch = [
        {"jsonrpc": "2.0", "id": 901, "method": "ping"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 902, "method": "tools/list"},
    ]
    payload = json.dumps(batch).encode("utf-8")
    assert b"\n" not in payload  # framing invariant: no embedded newlines
    mcp_server.send_raw(payload)
    response = json.loads(mcp_server.read_line())
    assert isinstance(response, list)
    assert len(response) == 2  # the notification contributes no response
    by_id = {item["id"]: item for item in response}
    assert by_id[901]["result"] == {}
    assert len(by_id[902]["result"]["tools"]) == 4


# --- shutdown -------------------------------------------------------------------


def test_server_exits_cleanly_when_stdin_closes(repo_root: Path) -> None:
    proc = spawn_server(repo_root)
    client = MCPClient(proc)
    handshake = client.request(
        "initialize",
        {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1.0"}},
    )
    assert handshake["result"]["serverInfo"]["name"] == "lisa"
    assert proc.stdin is not None
    proc.stdin.close()
    return_code = proc.wait(timeout=15)
    assert return_code == 0
    assert proc.stderr is not None
    assert proc.stderr.read() == b""
