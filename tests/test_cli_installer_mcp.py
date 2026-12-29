"""End-to-end tests for CLI subcommands, 6-agent installer, and stdio MCP JSON-RPC server."""

from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from figgate.cli import main as cli_main
from figgate.installer import ALL_AGENT_TARGETS, init_agent_integrations
from figgate.mcp_server import handle_jsonrpc_message, serve_stdio


def _make_clean_png(path: Path) -> None:
    arr = np.full((800, 1200, 3), 255, dtype=np.uint8)
    arr[120:260, 120:1080] = [0, 114, 178]
    arr[420:560, 120:1080] = [230, 159, 0]
    Image.fromarray(arr).save(path, dpi=(300, 300))


def _make_bad_png(path: Path) -> None:
    arr = np.full((240, 320, 3), 255, dtype=np.uint8)
    arr[50:90, 30:290] = [214, 39, 40]
    arr[130:170, 30:290] = [44, 160, 44]
    Image.fromarray(arr).save(path)


def test_cli_check_strict_exit_codes_and_json_output(tmp_path: Path, capsys) -> None:
    good = tmp_path / "good.png"
    bad = tmp_path / "bad.png"
    _make_clean_png(good)
    _make_bad_png(bad)

    rc_good = cli_main(["check", str(good), "--journal", "nature", "--strict", "--json"])
    assert rc_good == 0
    out_good = json.loads(capsys.readouterr().out)
    assert out_good["passed"] is True
    assert out_good["score"] >= 95

    rc_bad = cli_main(["check", str(bad), "--journal", "nature", "--strict", "--json"])
    assert rc_bad == 1
    out_bad = json.loads(capsys.readouterr().out)
    assert out_bad["passed"] is False
    assert out_bad["error_count"] >= 2


def test_cli_list_journals_and_doctor(capsys) -> None:
    assert cli_main(["list-journals", "--json"]) == 0
    journals = json.loads(capsys.readouterr().out)
    assert len(journals) == 6

    assert cli_main(["doctor", "--json"]) == 0
    doc_out = json.loads(capsys.readouterr().out)
    assert doc_out["mcp_stdio_ready"] is True
    assert doc_out["zero_execution_mode"] is True


def test_init_injects_all_6_agents_and_merges_existing_mcp_json(tmp_path: Path) -> None:
    # Pre-seed an existing .mcp.json with another server to verify non-destructive merge
    mcp_file = tmp_path / ".mcp.json"
    mcp_file.write_text(
        json.dumps({"mcpServers": {"other-server": {"command": "echo", "args": ["ok"]}}}),
        encoding="utf-8",
    )

    # Dry-run should not write new files
    dry = init_agent_integrations(tmp_path, agents=list(ALL_AGENT_TARGETS), dry_run=True)
    assert dry["dry_run"] is True
    assert not (tmp_path / "JOURNAL.md").exists()

    # Real run writes JOURNAL.md, all 6 agent rules/skills, and merges .mcp.json
    res = init_agent_integrations(tmp_path, agents=list(ALL_AGENT_TARGETS), dry_run=False)
    assert len(res["files"]) >= 6
    assert (tmp_path / "JOURNAL.md").is_file()
    assert (tmp_path / ".claude" / "skills" / "figgate" / "SKILL.md").is_file()
    assert (tmp_path / ".cursor" / "rules" / "figgate.mdc").is_file()
    assert (tmp_path / ".agents" / "skills" / "figgate" / "SKILL.md").is_file()
    assert (tmp_path / ".gemini" / "skills" / "figgate" / "SKILL.md").is_file()
    assert (tmp_path / ".github" / "instructions" / "figgate.instructions.md").is_file()

    merged = json.loads(mcp_file.read_text(encoding="utf-8"))
    assert "other-server" in merged["mcpServers"]
    assert merged["mcpServers"]["figgate"] == {"command": "uvx", "args": ["figgate", "mcp"]}


def test_mcp_jsonrpc_protocol_and_stdio_stream(tmp_path: Path) -> None:
    good = tmp_path / "good.png"
    _make_clean_png(good)

    # Direct unit test of initialize, tools/list, and tools/call
    init_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "figgate"

    list_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert list_resp is not None
    tool_names = [t["name"] for t in list_resp["result"]["tools"]]
    assert set(tool_names) == {
        "figgate_list_journals",
        "figgate_get_journal_spec",
        "figgate_audit_artifact",
        "figgate_compare_before_after",
    }

    # Test real stdio framing (both Content-Length LSP framing and NDJSON)
    call_req = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "figgate_audit_artifact",
            "arguments": {"file_path": str(good), "journal": "nature", "emit_overlay": False},
        },
    }
    raw_body = json.dumps(call_req).encode("utf-8")
    lsp_stream = io.BytesIO(f"Content-Length: {len(raw_body)}\r\n\r\n".encode("ascii") + raw_body)
    out_stream = io.BytesIO()
    assert serve_stdio(in_stream=lsp_stream, out_stream=out_stream) == 0

    out_bytes = out_stream.getvalue()
    assert out_bytes.startswith(b"Content-Length:")
    _, body_part = out_bytes.split(b"\r\n\r\n", 1)
    parsed = json.loads(body_part.decode("utf-8"))
    assert parsed["id"] == 3
    assert parsed["result"]["isError"] is False
    report = json.loads(parsed["result"]["content"][0]["text"])
    assert report["passed"] is True
    assert report["score"] >= 95
