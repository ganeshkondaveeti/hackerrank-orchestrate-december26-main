"""Per-case state shared by the tools: the cutoff view, the request facts, the ledger, and
the run's model-backed readers (vision and test-design), which are shared across cases."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from agent.data.asof import AsOfView
from agent.data.store import DataStore
from agent.models import Request, RequestFacts
from agent.tools.calc_tools import CalcLedger

if TYPE_CHECKING:
    from agent.creative.inspector import Inspector
    from agent.tools.ab_tools import AbReader


@dataclass
class CaseContext:
    view: AsOfView
    facts: RequestFacts = field(default_factory=RequestFacts)
    ledger: CalcLedger = field(default_factory=CalcLedger)
    inspector: Inspector | None = None
    ab_reader: AbReader | None = None

    @property
    def request(self) -> Request:
        return self.view.request

    @classmethod
    def build(cls, store: DataStore, req: Request, facts: RequestFacts | None = None, *,
              inspector: Inspector | None = None, ab_reader: AbReader | None = None) -> CaseContext:
        facts = facts or RequestFacts()
        windows = ({req.secondary_metric: facts.stated_secondary_window_days}
                   if facts.stated_secondary_window_days else None)
        return cls(view=AsOfView(store, req, stated_windows=windows), facts=facts,
                   inspector=inspector, ab_reader=ab_reader)
