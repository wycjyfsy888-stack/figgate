"""Unit tests for built-in journal specs and JOURNAL.md generation."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from figgate.specs import list_journals, load_journal, render_journal_md, resolve_journal_and_layout


def test_all_six_flagship_journals_loaded_with_official_widths() -> None:
    specs = list_journals()
    ids = [s.id for s in specs]
    assert ids[:6] == ["nature", "science", "ieee", "neurips", "cell", "pnas"]

    by_id = {s.id: s for s in specs}
    assert by_id["nature"].single_column_mm == pytest.approx(89.0)
    assert by_id["nature"].double_column_mm == pytest.approx(183.0)
    assert by_id["science"].single_column_mm == pytest.approx(55.0)
    assert by_id["ieee"].single_column_mm == pytest.approx(88.9)
    assert by_id["ieee"].double_column_mm == pytest.approx(181.9)
    assert by_id["ieee"].ban_type3_fonts is True
    assert by_id["neurips"].single_column_mm == pytest.approx(139.7)
    assert by_id["cell"].single_column_mm == pytest.approx(85.0)
    assert by_id["pnas"].single_column_mm == pytest.approx(87.0)


def test_journal_aliases_and_layout_resolution() -> None:
    spec, layout = resolve_journal_and_layout("ieee_double")
    assert spec.id == "ieee"
    assert layout == "double"
    assert spec.target_width_mm(layout) == pytest.approx(181.9)

    spec2, layout2 = resolve_journal_and_layout("ICML")
    assert spec2.id == "neurips"
    assert layout2 == "single"

    with pytest.raises(ValueError, match="Unknown journal"):
        load_journal("nonexistent_journal")


def test_render_journal_md_contains_contract_and_cross_language_snippets() -> None:
    md = render_journal_md()
    assert "# JOURNAL.md" in md
    assert "pdf.fonttype" in md
    assert "cairo_pdf" in md
    assert "exportgraphics" in md
    for jid in ("nature", "science", "ieee", "neurips", "cell", "pnas"):
        assert f"`{jid}`" in md


def test_journal_coverage_ledger_matches_specs() -> None:
    root = Path(__file__).resolve().parents[1]
    csv_path = root / "docs" / "journal-coverage.csv"
    md_path = root / "docs" / "journal-coverage.md"
    assert csv_path.is_file()
    assert md_path.is_file()

    with csv_path.open(encoding="utf-8", newline="") as handle:
        rows = {row["journal_id"]: row for row in csv.DictReader(handle)}

    specs = list_journals()
    assert set(rows) == {s.id for s in specs}
    md_text = md_path.read_text(encoding="utf-8")
    for spec in specs:
        row = rows[spec.id]
        assert float(row["single_column_mm"]) == pytest.approx(spec.single_column_mm)
        assert float(row["double_column_mm"]) == pytest.approx(spec.double_column_mm)
        assert float(row["min_font_pt"]) == pytest.approx(spec.min_font_pt)
        assert int(row["min_dpi_halftone"]) == spec.min_dpi_halftone
        assert int(row["min_dpi_lineart"]) == spec.min_dpi_lineart
        assert f"`{spec.id}`" in md_text
