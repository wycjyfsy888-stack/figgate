"""Data models for figgate deterministic publication figure auditing."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Severity(str, Enum):
    """Rule violation severity levels."""

    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass(frozen=True)
class BBox:
    """Normalized bounding box in [0.0, 1.0] figure coordinates (top-left origin)."""

    x0: float
    y0: float
    x1: float
    y1: float

    def clamp(self) -> BBox:
        x0 = max(0.0, min(1.0, self.x0))
        y0 = max(0.0, min(1.0, self.y0))
        x1 = max(x0, min(1.0, self.x1))
        y1 = max(y0, min(1.0, self.y1))
        return BBox(x0=round(x0, 4), y0=round(y0, 4), x1=round(x1, 4), y1=round(y1, 4))

    @property
    def width(self) -> float:
        return max(0.0, self.x1 - self.x0)

    @property
    def height(self) -> float:
        return max(0.0, self.y1 - self.y0)

    @property
    def area(self) -> float:
        return self.width * self.height

    def intersection_area(self, other: BBox) -> float:
        ix0 = max(self.x0, other.x0)
        iy0 = max(self.y0, other.y0)
        ix1 = min(self.x1, other.x1)
        iy1 = min(self.y1, other.y1)
        if ix1 <= ix0 or iy1 <= iy0:
            return 0.0
        return (ix1 - ix0) * (iy1 - iy0)

    def iou(self, other: BBox) -> float:
        inter = self.intersection_area(other)
        if inter <= 0.0:
            return 0.0
        union = self.area + other.area - inter
        return inter / union if union > 0.0 else 0.0

    def to_dict(self) -> dict[str, float]:
        c = self.clamp()
        return {"x0": c.x0, "y0": c.y0, "x1": c.x1, "y1": c.y1}


@dataclass(frozen=True)
class Finding:
    """Single deterministic audit diagnostic."""

    code: str
    gate: str
    severity: Severity
    penalty: int
    message: str
    fix_hint: str
    bbox: BBox | None = None
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "gate": self.gate,
            "severity": self.severity.value,
            "penalty": self.penalty,
            "message": self.message,
            "fix_hint": self.fix_hint,
        }
        if self.bbox is not None:
            payload["bbox"] = self.bbox.to_dict()
        if self.metrics:
            payload["metrics"] = self.metrics
        return payload


@dataclass(frozen=True)
class JournalSpec:
    """Machine-readable publication figure specification for a journal or conference."""

    id: str
    name: str
    publisher: str
    single_column_mm: float
    double_column_mm: float
    max_height_mm: float
    min_font_pt: float
    max_font_pt: float
    recommended_fonts: tuple[str, ...]
    panel_label_style: str
    min_dpi_lineart: int
    min_dpi_halftone: int
    min_line_width_pt: float
    ban_type3_fonts: bool
    require_embedded_fonts: bool
    min_cvd_delta_e2000: float
    min_grayscale_delta_l: float
    width_tolerance_pct: float
    preferred_formats: tuple[str, ...]
    official_guideline_url: str
    notes: tuple[str, ...] = ()

    def target_width_mm(self, layout: str = "single") -> float:
        key = layout.strip().lower()
        if key in {"double", "two", "full", "wide"}:
            return self.double_column_mm
        return self.single_column_mm

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["recommended_fonts"] = list(self.recommended_fonts)
        data["preferred_formats"] = list(self.preferred_formats)
        data["notes"] = list(self.notes)
        return data


@dataclass
class AuditReport:
    """Complete deterministic audit report for a single figure artifact."""

    file_path: str
    file_format: str
    journal_id: str
    journal_name: str
    layout: str
    target_width_mm: float
    score: int
    pass_threshold: int
    passed: bool
    elapsed_ms: float
    metadata: dict[str, Any] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    overlay_path: str | None = None

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    @property
    def verdict_label(self) -> str:
        if self.passed and self.error_count == 0:
            return f"{self.journal_id.upper()} READY"
        if self.score >= 70:
            return "NEEDS REVISION"
        return "DESK REJECT RISK"

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "file_format": self.file_format,
            "journal_id": self.journal_id,
            "journal_name": self.journal_name,
            "layout": self.layout,
            "target_width_mm": self.target_width_mm,
            "score": self.score,
            "pass_threshold": self.pass_threshold,
            "passed": self.passed,
            "verdict": self.verdict_label,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "elapsed_ms": round(self.elapsed_ms, 1),
            "overlay_path": self.overlay_path,
            "metadata": self.metadata,
            "findings": [f.to_dict() for f in self.findings],
        }
