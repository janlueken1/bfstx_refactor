"""Protocol abstraction for synchronous-transmission (STX) protocols.

The model only talks to this interface. A concrete protocol (Glossy, later LWB,
Crystal, …) describes:

* which slot types exist (their energy comes from the radio),
* ``atom``: the number of slots of one indivisible operation (one flood),
* ``costmap``: for each window length L, the worst-case energy of any L consecutive slots,
* ``sync_flood``: the worst-case sequence of one synchronisation operation,
* ``slots_in_round``: how many slots a round of N nodes (+ Nsync syncs) occupies.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True)
class Sequence:
    """A worst-case slot sequence of length ``L``."""
    L: int
    cost: float
    sequence: tuple[str, ...] = field(default=(), compare=False)

    @property
    def avgcost(self) -> float:
        return self.cost / self.L


class Costmap(dict):
    """``{L: Sequence}`` for L = 1 .. Lmax (may stop early when ``max_weight`` is hit)."""

    @property
    def max_L(self) -> int:
        return max(self.keys()) if self else 0


class STXProtocol(ABC):
    #: registry name, e.g. "glossy"
    name: ClassVar[str]

    @property
    @abstractmethod
    def atom(self) -> int:
        """Slots in one indivisible protocol operation."""

    @abstractmethod
    def costmap(self, weights: dict[str, float], Lmax: int, max_weight: float = float("inf")) -> Costmap:
        """Worst-case energy of any window of exactly L slots, for L = 1..Lmax."""

    @abstractmethod
    def sync_flood(self, weights: dict[str, float]) -> Sequence:
        """Worst-case sequence of a single synchronisation operation."""

    def slots_in_round(self, nodes: int, n_sync: int = 0) -> int:
        """Slots of a round in which every node (plus n_sync sync operations) gets one atom."""
        return (nodes + n_sync) * self.atom


_REGISTRY: dict[str, type[STXProtocol]] = {}


def register(cls: type[STXProtocol]) -> type[STXProtocol]:
    _REGISTRY[cls.name] = cls
    return cls


def make_protocol(spec: dict | STXProtocol) -> STXProtocol:
    """``{"type": "glossy", "H": 5, "R": 2, "E": 0}`` -> Glossy(5, 2, 0)."""
    if isinstance(spec, STXProtocol):
        return spec
    spec = dict(spec)
    kind = spec.pop("type", "glossy")
    try:
        cls = _REGISTRY[kind]
    except KeyError:
        raise ValueError(f"unknown protocol type '{kind}', known: {sorted(_REGISTRY)}") from None
    return cls(**spec)


def available_protocols() -> list[str]:
    return sorted(_REGISTRY)
