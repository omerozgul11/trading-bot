"""Max-drawdown kill switch (04-risk-and-safety.md §4).

Tracks peak equity and trips when drawdown from that peak breaches the limit. Once tripped it
**stays tripped** regardless of recovery — halting new entries — until an operator resets it
deliberately (`reset(confirm=True)`). Reset is never automatic. The core fail-closed control.
"""

from __future__ import annotations

from decimal import Decimal


class KillSwitch:
    """Trips (and stays tripped) when equity falls ``max_drawdown_pct`` from its peak."""

    def __init__(self, max_drawdown_pct: float) -> None:
        if not 0 < max_drawdown_pct <= 1:
            raise ValueError("max_drawdown_pct must be in (0, 1]")
        self._limit = Decimal(str(max_drawdown_pct))
        self._peak: Decimal | None = None
        self._tripped = False
        self._reason = ""

    @property
    def is_tripped(self) -> bool:
        return self._tripped

    @property
    def peak_equity(self) -> Decimal | None:
        return self._peak

    @property
    def reason(self) -> str:
        return self._reason

    def drawdown(self, equity: Decimal) -> Decimal:
        """Current fractional drawdown from peak (0 if no peak or at/above peak)."""
        if self._peak is None or self._peak <= 0:
            return Decimal(0)
        dd = (self._peak - equity) / self._peak
        return dd if dd > 0 else Decimal(0)

    def update(self, equity: Decimal) -> bool:
        """Feed the latest equity; trip if drawdown breaches the limit. Returns is_tripped.

        Once tripped, this is a no-op (fail closed): recovery does not clear the trip.
        """
        if self._tripped:
            return True
        if self._peak is None or equity > self._peak:
            self._peak = equity
        if self.drawdown(equity) >= self._limit:
            self._trip(
                f"max-drawdown breached: drawdown {self.drawdown(equity):.2%} "
                f">= limit {self._limit:.2%} (peak {self._peak}, equity {equity})"
            )
        return self._tripped

    def _trip(self, reason: str) -> None:
        self._tripped = True
        self._reason = reason

    def reset(self, *, confirm: bool) -> None:
        """Deliberately clear the trip. ``confirm=True`` is required (never automatic)."""
        if not confirm:
            raise ValueError("kill-switch reset must be explicit: pass confirm=True")
        self._tripped = False
        self._reason = ""
        self._peak = None
