from __future__ import annotations

import pytest

from agent.data.briefs import BriefError, parse_brief
from agent.data.store import DataStore

BRIEF = """# Acme · Get people to try the thing

- **Campaign ID** `campaign_77`

## What the campaign is about

Get first-time buyers to try the thing.

Second paragraph.

## Success criteria

- **Primary metric** Cost per first order.
- **Qualifying outcome** The first paid order.

## Budget

- **Total budget** USD 1,250.
- **Testing allowance** Up to USD 310.50 of the total.
- **Decision deadline** Within three days of the reporting cutoff.
"""


def test_parse_fields() -> None:
    b = parse_brief(BRIEF, "acme.md")
    assert b.campaign_id == "campaign_77"
    assert (b.brand, b.headline) == ("Acme", "Get people to try the thing")
    assert b.about == "Get first-time buyers to try the thing.\n\nSecond paragraph."
    assert b.primary_metric_text == "Cost per first order."
    assert b.qualifying_outcome == "The first paid order."
    assert b.total_budget_usd == 1250.0
    assert b.testing_allowance_usd == 310.5
    assert b.decision_deadline_text == "Within three days of the reporting cutoff."
    assert b.source_id == "campaign_77"
    assert b.raw_markdown == BRIEF


def test_campaign_id_comes_from_the_line_not_the_file_name() -> None:
    assert parse_brief(BRIEF, "campaign_01.md").campaign_id == "campaign_77"


@pytest.mark.parametrize("line", ["- **Total budget**", "- **Qualifying outcome**", "- **Campaign ID**"])
def test_missing_field_raises(line: str) -> None:
    text = "\n".join(row for row in BRIEF.splitlines() if not row.startswith(line))
    with pytest.raises(BriefError, match="missing"):
        parse_brief(text, "acme.md")


def test_unreadable_budget_raises() -> None:
    with pytest.raises(BriefError, match="USD amount"):
        parse_brief(BRIEF.replace("USD 1,250", "twelve hundred"), "acme.md")


def test_missing_about_section_raises() -> None:
    with pytest.raises(BriefError, match="What the campaign is about"):
        parse_brief(BRIEF.replace("## What the campaign is about", "## Background"), "acme.md")


def test_all_dataset_briefs_parse(store: DataStore) -> None:
    assert len(store.briefs) == 30
    for cid, b in store.briefs.items():
        assert cid == b.campaign_id
        assert b.total_budget_usd > 0, cid
        assert 0 < b.testing_allowance_usd <= b.total_budget_usd, cid
        assert b.brand and b.about and b.qualifying_outcome and b.decision_deadline_text, cid


def test_known_brief(store: DataStore) -> None:
    b = store.briefs["campaign_23"]
    assert b.brand == "Stripe"
    assert (b.total_budget_usd, b.testing_allowance_usd) == (620.0, 310.0)
    assert b.primary_metric_text == "Cost per completed test checkout."
