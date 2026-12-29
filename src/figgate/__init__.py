"""figgate: Zero-execution publication figure linter, JOURNAL.md spec library & MCP server."""

from __future__ import annotations

from figgate.core.engine import audit_figure, compare_figures
from figgate.models import AuditReport, BBox, Finding, JournalSpec, Severity
from figgate.specs import list_journals, load_journal, render_journal_md

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "AuditReport",
    "BBox",
    "Finding",
    "JournalSpec",
    "Severity",
    "audit_figure",
    "compare_figures",
    "list_journals",
    "load_journal",
    "render_journal_md",
]
