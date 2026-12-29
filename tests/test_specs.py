"""Unit tests for built-in journal specs and JOURNAL.md generation."""

from __future__ import annotations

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
