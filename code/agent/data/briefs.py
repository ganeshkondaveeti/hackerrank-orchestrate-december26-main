"""Parse campaign brief markdown files.

A brief looks like this (values shortened)::

    # <Brand> · <headline>

    - **Campaign ID** `<id>`

    ## What the campaign is about
    <paragraphs>

    ## Success criteria
    - **Primary metric** <text>
    - **Qualifying outcome** <text>

    ## Budget
    - **Total budget** USD <amount>.
    - **Testing allowance** Up to USD <amount> of the total.
    - **Decision deadline** <text>

The campaign ID comes from the ``**Campaign ID**`` line, never from the file name. A brief
missing a required field raises ``BriefError`` instead of being guessed at.
"""

from __future__ import annotations

import re
from pathlib import Path

from agent.models import Brief


class BriefError(ValueError):
    """A brief is missing a required field or holds one that cannot be read."""


_TITLE_RE = re.compile(r"^#\s+(?P<title>.+?)\s*$", re.MULTILINE)
_SECTION_RE = re.compile(r"^##\s+(?P<title>.+?)\s*$", re.MULTILINE)
_FIELD_RE = re.compile(r"^\s*[-*]\s+\*\*(?P<label>[^*]+?)\*\*\s*:?\s*(?P<value>.*?)\s*$", re.MULTILINE)
_CODE_RE = re.compile(r"`(?P<value>[^`]+)`")
_MONEY_RE = re.compile(r"(?:USD|US\$|\$)\s*(?P<amount>\d[\d,]*(?:\.\d+)?)")

_ABOUT_SECTION = "what the campaign is about"
_REQUIRED = {
    "campaign id": "campaign ID",
    "primary metric": "primary metric",
    "qualifying outcome": "qualifying outcome",
    "total budget": "total budget",
    "testing allowance": "testing allowance",
    "decision deadline": "decision deadline",
}


def _money(text: str, label: str, where: str) -> float:
    match = _MONEY_RE.search(text)
    if not match:
        raise BriefError(f"{where}: cannot read a USD amount from {label!r}: {text!r}")
    return float(match.group("amount").replace(",", ""))


def _sections(markdown: str) -> dict[str, str]:
    """Map lower-cased ``##`` titles to the text under them."""
    heads = list(_SECTION_RE.finditer(markdown))
    out: dict[str, str] = {}
    for i, head in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(markdown)
        out[head.group("title").strip().lower()] = markdown[head.end():end].strip()
    return out


def parse_brief(markdown: str, file_name: str = "<brief>") -> Brief:
    title_match = _TITLE_RE.search(markdown)
    if not title_match:
        raise BriefError(f"{file_name}: no '# ' title line")
    title = title_match.group("title")
    brand, sep, headline = title.partition(" · ")
    if not sep:
        brand, headline = title, ""

    fields: dict[str, str] = {}
    for match in _FIELD_RE.finditer(markdown):
        label = match.group("label").strip().rstrip(":").lower()
        if label in fields:
            raise BriefError(f"{file_name}: field {match.group('label')!r} appears twice")
        fields[label] = match.group("value")

    missing = [name for key, name in _REQUIRED.items() if not fields.get(key)]
    about = _sections(markdown).get(_ABOUT_SECTION, "")
    if not about:
        missing.append("'What the campaign is about' section")
    if missing:
        raise BriefError(f"{file_name}: missing {', '.join(missing)}")

    code = _CODE_RE.search(fields["campaign id"])
    campaign_id = (code.group("value") if code else fields["campaign id"]).strip()

    return Brief(
        campaign_id=campaign_id,
        brand=brand.strip(),
        headline=headline.strip(),
        about=about,
        primary_metric_text=fields["primary metric"],
        qualifying_outcome=fields["qualifying outcome"],
        total_budget_usd=_money(fields["total budget"], "Total budget", file_name),
        testing_allowance_usd=_money(fields["testing allowance"], "Testing allowance", file_name),
        decision_deadline_text=fields["decision deadline"],
        file_name=file_name,
        raw_markdown=markdown,
    )


def load_briefs(folder: Path) -> dict[str, Brief]:
    """Parse every ``*.md`` brief in ``folder``, keyed by campaign ID."""
    if not folder.is_dir():
        raise BriefError(f"brief folder not found: {folder}")
    briefs: dict[str, Brief] = {}
    for path in sorted(folder.glob("*.md")):
        brief = parse_brief(path.read_text(encoding="utf-8"), path.name)
        if brief.campaign_id in briefs:
            other = briefs[brief.campaign_id].file_name
            raise BriefError(f"{path.name}: campaign ID {brief.campaign_id!r} also in {other}")
        briefs[brief.campaign_id] = brief
    return briefs
