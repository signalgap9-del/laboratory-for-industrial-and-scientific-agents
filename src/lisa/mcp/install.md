# Installing the LISA MCP server

The server is pure stdlib Python over stdio — no extra dependencies beyond LISA itself.
It speaks the dual-era MCP protocol: the legacy `initialize` handshake (revisions
2024-11-05 through 2025-11-25) and the modern stateless revision 2026-07-28
(`server/discover` plus per-request `_meta` versioning), verified against
modelcontextprotocol.io in December 2026.

Prerequisite: install LISA first so `python -m lisa.mcp` resolves.

```bash
python -m pip install -e .
```

## Claude Code

One line (stdio is the default transport for command-based servers):

```bash
claude mcp add lisa -- python -m lisa.mcp
```

Register once for every project instead of only the current one:

```bash
claude mcp add --scope user lisa -- python -m lisa.mcp
```

Equivalent `.mcp.json` project config:

```json
{
  "mcpServers": {
    "lisa": {
      "command": "python",
      "args": ["-m", "lisa.mcp"]
    }
  }
}
```

Verify with `claude mcp list`.

## Codex

One line:

```bash
codex mcp add lisa -- python -m lisa.mcp
```

Equivalent `~/.codex/config.toml` (or `.codex/config.toml` in a trusted project):

```toml
[mcp_servers.lisa]
command = "python"
args = ["-m", "lisa.mcp"]
```

## Generic MCP config JSON

For any other MCP-capable harness (Cursor, custom runtimes):

```json
{
  "mcpServers": {
    "lisa": {
      "command": "python",
      "args": ["-m", "lisa.mcp"]
    }
  }
}
```

On Windows, if `python` is not on the harness's PATH, use the absolute interpreter
path as `command` (the same one LISA was installed into).

## Tools exposed

| Tool | Purpose |
|---|---|
| `lisa_validate` | Validate one task fixture; machine-readable summary |
| `lisa_inspect` | Role-scoped task view — `solver` omits oracle verifier expectations |
| `lisa_verify` | Independent oracle verdict on a copied candidate workspace |
| `lisa_run` | Run a fixture suite with the deterministic offline mock provider; harness regression floor, not a model benchmark |

Every tool result carries the `lisa.cli-result/v1alpha1` envelope as
`structuredContent` (and serialized in the text content block), identical to
`python -m lisa ... --format json` output.
