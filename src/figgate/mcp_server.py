"""Zero-dependency pure-Python MCP (Model Context Protocol) JSON-RPC 2.0 stdio server.

Exposes 4 deterministic publication figure tools for Claude Code, Cursor, Antigravity,
Codex, Gemini CLI, and GitHub Copilot CLI without executing any user plotting scripts:
  1. figgate_list_journals
  2. figgate_get_journal_spec
  3. figgate_audit_artifact
  4. figgate_compare_before_after

Supports both LSP-style `Content-Length` framing and newline-delimited JSON-RPC over stdio.
"""

from __future__ import annotations

import json
import sys
from typing import Any, BinaryIO

from figgate import __version__
from figgate.core.engine import audit_figure, compare_figures
from figgate.specs import list_journals, load_journal, render_journal_md

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "figgate_list_journals",
        "description": "List all built-in publication journal specs (Nature, Science, IEEE, NeurIPS, Cell, PNAS) with column widths, font floors, and DPI standards.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "figgate_get_journal_spec",
        "description": "Return the exact machine-readable JSON contract and JOURNAL.md guidelines for a target journal before generating or fixing a figure.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "journal": {
                    "type": "string",
                    "description": "Journal id or alias (nature, science, ieee, ieee_double, neurips, cell, pnas).",
                }
            },
            "required": ["journal"],
            "additionalProperties": False,
        },
    },
    {
        "name": "figgate_audit_artifact",
        "description": "Run zero-execution deterministic quality gates (geometry, Type-3 font ban, effective printed font pt, text/legend bbox collisions, Machado 2009 CVD CIEDE2000) on a PDF, SVG, or PNG figure and optionally render a red-box audit_overlay.png.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute or relative path to the exported figure artifact (.pdf, .svg, .png).",
                },
                "journal": {
                    "type": "string",
                    "description": "Target journal spec (default: nature).",
                    "default": "nature",
                },
                "layout": {
                    "type": "string",
                    "enum": ["single", "double"],
                    "description": "Column layout (single or double).",
                },
                "pass_threshold": {
                    "type": "integer",
                    "description": "Minimum passing score out of 100 (default: 95).",
                    "default": 95,
                },
                "script_path": {
                    "type": "string",
                    "description": "Optional Python plotting script path for static-only AST statistical lint (NEVER executed).",
                },
                "emit_overlay": {
                    "type": "boolean",
                    "description": "If true, renders a numbered red-box audit_overlay.png beside the figure for visual self-healing.",
                    "default": True,
                },
                "overlay_path": {
                    "type": "string",
                    "description": "Optional explicit output path for the red-box overlay PNG.",
                },
            },
            "required": ["file_path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "figgate_compare_before_after",
        "description": "Compare before/after figure artifacts against a journal spec, report score delta and resolved findings, and optionally render a side-by-side comparison PNG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "before_path": {"type": "string"},
                "after_path": {"type": "string"},
                "journal": {"type": "string", "default": "nature"},
                "layout": {"type": "string", "enum": ["single", "double"]},
                "card_output_path": {
                    "type": "string",
                    "description": "Optional PNG path for a side-by-side Before vs After visual showcase card.",
                },
            },
            "required": ["before_path", "after_path"],
            "additionalProperties": False,
        },
    },
]


def dispatch_tool_call(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """Execute a registered figgate MCP tool and return an MCP `tools/call` result payload."""
    args = arguments if isinstance(arguments, dict) else {}
    try:
        if name == "figgate_list_journals":
            payload: Any = [s.to_dict() for s in list_journals()]
        elif name == "figgate_get_journal_spec":
            j = str(args.get("journal") or "nature")
            spec = load_journal(j)
            payload = {"spec": spec.to_dict(), "journal_md": render_journal_md(spec.id)}
        elif name == "figgate_audit_artifact":
            fp = str(args.get("file_path") or "").strip()
            if not fp:
                raise ValueError("Missing required parameter 'file_path'.")
            rep = audit_figure(
                fp,
                journal=str(args.get("journal") or "nature"),
                layout=args.get("layout"),
                pass_threshold=int(args.get("pass_threshold", 95)),
                script_path=args.get("script_path"),
                emit_overlay=bool(args.get("emit_overlay", True)),
                overlay_path=args.get("overlay_path"),
            )
            payload = rep.to_dict()
        elif name == "figgate_compare_before_after":
            bp = str(args.get("before_path") or "").strip()
            ap = str(args.get("after_path") or "").strip()
            if not bp or not ap:
                raise ValueError("Missing required parameters 'before_path' and 'after_path'.")
            payload = compare_figures(
                bp,
                ap,
                journal=str(args.get("journal") or "nature"),
                layout=args.get("layout"),
                card_output_path=args.get("card_output_path"),
            )
        else:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
            }

        return {
            "isError": False,
            "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
        }
    except Exception as exc:
        return {
            "isError": True,
            "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}],
        }


def handle_jsonrpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process one MCP JSON-RPC 2.0 request/notification and return response dict (or None for notifications)."""
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Notifications have no id and expect no reply
    if req_id is None and method in {"notifications/initialized", "notifications/cancelled"}:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "figgate", "version": __version__},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        tool_args = params.get("arguments")
        res = dispatch_tool_call(tool_name, tool_args)
        return {"jsonrpc": "2.0", "id": req_id, "result": res}

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _read_message(stream: BinaryIO) -> tuple[dict[str, Any] | None, str]:
    """Read either a Content-Length framed or NDJSON message from binary stdin."""
    first = stream.readline()
    if not first:
        return None, "ndjson"

    stripped = first.strip()
    if not stripped:
        return _read_message(stream)

    if stripped.startswith(b"{"):
        return json.loads(stripped.decode("utf-8")), "ndjson"

    # Parse LSP/MCP Content-Length headers
    headers: dict[str, str] = {}
    line = first
    while line and line.strip():
        decoded = line.decode("ascii", errors="ignore")
        if ":" in decoded:
            k, v = decoded.split(":", 1)
            headers[k.strip().lower()] = v.strip()
        line = stream.readline()

    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None, "lsp"
    body = stream.read(length)
    if not body:
        return None, "lsp"
    return json.loads(body.decode("utf-8")), "lsp"


def _write_message(stream: BinaryIO, payload: dict[str, Any], mode: str) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if mode == "lsp":
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        stream.write(header + raw)
    else:
        stream.write(raw + b"\n")
    stream.flush()


def serve_stdio(
    in_stream: BinaryIO | None = None,
    out_stream: BinaryIO | None = None,
) -> int:
    """Run the figgate MCP server on stdio until EOF."""
    inp = in_stream or sys.stdin.buffer
    out = out_stream or sys.stdout.buffer
    while True:
        try:
            msg, mode = _read_message(inp)
        except Exception as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            _write_message(out, err, "ndjson")
            continue
        if msg is None:
            break
        resp = handle_jsonrpc_message(msg)
        if resp is not None:
            _write_message(out, resp, mode)
    return 0
