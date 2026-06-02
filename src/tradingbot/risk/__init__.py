"""Risk layer (04-risk-and-safety.md): sizing, limits, SL/TP, and the kill switch.

``RiskManager`` validates an aggregated signal into a sized order intent or a block; ``KillSwitch``
trips on max drawdown and halts new entries until a deliberate manual reset. Everything fails
closed.
"""

from tradingbot.risk.kill_switch import KillSwitch
from tradingbot.risk.manager import RiskDecision, RiskManager

__all__ = ["KillSwitch", "RiskDecision", "RiskManager"]
