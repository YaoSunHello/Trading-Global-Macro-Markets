"""Downstream signal research and portfolio simulation; Backtrader is optional."""

from .inputs import InputPolicy, InputRequirement, PointInTimeInputs, Universe
from .signals import MomentumRule, SignalDefinition, generate_signals, validate_signals

__all__ = [
    "InputPolicy", "InputRequirement", "PointInTimeInputs", "Universe",
    "MomentumRule", "SignalDefinition", "generate_signals", "validate_signals",
]
