"""Finding and verdict types shared by the check modules."""

from __future__ import annotations

from dataclasses import dataclass, field


SEVERITIES = ("FAIL", "WARN", "INFO", "N/A")


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    message: str
    group: str
    trace_ref: str | None = None

    def line(self) -> str:
        where = f" ({self.trace_ref})" if self.trace_ref else ""
        return f"{self.code}: {self.message}{where}"


def verdict_of(findings: list[Finding], *, judge_warn: bool = False) -> str:
    """FAIL beats WARN beats PASS. The judge can raise WARN and cannot clear a FAIL."""
    if any(f.severity == "FAIL" for f in findings):
        return "FAIL"
    if judge_warn or any(f.severity == "WARN" for f in findings):
        return "WARN"
    return "PASS"


def by_code(findings: list[Finding]) -> dict[str, list[Finding]]:
    out: dict[str, list[Finding]] = {}
    for finding in findings:
        out.setdefault(finding.code, []).append(finding)
    return out


@dataclass
class CaseVerdict:
    case_id: str
    verdict: str
    findings: list[Finding] = field(default_factory=list)
    judge: dict | None = None
    judge_warn: bool = False
    judge_error: str | None = None
    baseline: dict | None = None
    objective: str = ""
    budget_usd: float | None = None
    allocated_usd: float | None = None
    unallocated_usd: float | None = None

    def codes(self, severity: str | None = None) -> list[str]:
        return [f.code for f in self.findings if severity is None or f.severity == severity]
