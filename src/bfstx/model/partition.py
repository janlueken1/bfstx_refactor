"""``PartitionPlan``: everything derived from splitting a round into partitions of length λ.

A round of ρ' = slots_in_round(N, Ns) slots is executed as Np partitions of λ slots each
(the first one possibly shorter: ``lam_zero`` = ρ' mod λ). After each partition the node
sleeps until the capacitor is recharged. If a round outlasts ``tsync``, the nodes
must resynchronise inside the round (``Ns`` extra sync floods). Otherwise they
resynchronise between rounds (``Ns_external``).

All quantities are lazily computed and cached. Quantities that depend on the number of
syncs are available for an arbitrary ``n_sync`` through the ``*_at(n_sync)`` methods; the
plain properties use the plan's own ``Ns`` (0 when Ns is undefined, i.e. None).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .system import System


class InfeasiblePlan(ValueError):
    """The plan's round quantities are undefined (e.g. in-round sync leaves no room for data)."""


class PartitionPlan:
    def __init__(self, system: "System", lam: int):
        self.system = system
        self.lam = lam
        self._at: dict = {}

    def __repr__(self):
        return f"PartitionPlan(lam={self.lam}, atom={self.system.atom}, rho={self.system.rho})"

    # ------------------------------------------------------- Ns-independent
    @cached_property
    def seq(self):
        return self.system.seq(self.lam)

    @property
    def cost(self) -> float:
        """Worst-case slot energy of the partition (without wake-up)."""
        return self.seq.cost

    @cached_property
    def e_partition(self) -> float:
        return self.system.e_active(self.lam)

    @cached_property
    def _t(self) -> tuple[float, float]:
        return self.system.t_partition(self.lam)

    @property
    def t_partition(self) -> float:
        """Active time of one partition (slots + wake-up)."""
        return self._t[0]

    @property
    def t_charge(self) -> float:
        """Recharge time after one partition."""
        return self._t[1]

    @property
    def t_period(self) -> float:
        return self._t[0] + self._t[1]

    @cached_property
    def valid_for_sync(self) -> bool:
        """A single partition (+ recharge) fits within tsync."""
        return self.t_period <= self.system.tsync

    @cached_property
    def sync_internal(self) -> bool:
        """Whether resynchronisation must happen inside the round."""
        sys = self.system
        t_atom, tc_atom = sys.t_partition(sys.atom)
        return (self.t_round_at(0) + t_atom + 2 * tc_atom) > sys.tsync

    @cached_property
    def Np_sync(self) -> int:
        """Partitions that fit between two synchronisations."""
        return math.floor(self.system.tsync / self.t_period)

    @cached_property
    def Ns(self) -> int | None:
        """Sync floods required inside the round. 0 if sync is external. None if in-round sync is
        impossible: the slots between two syncs (λ·Np_sync) do not exceed one sync flood (atom), so no data
        slots would remain (KNOWN_ISSUES #7, fixed)."""
        sys = self.system
        if not self.sync_internal:
            return 0
        n_p_sync = self.Np_sync
        if n_p_sync < 1:
            raise ValueError(f"Multiple synchronizations required within a single partition, "
                             f"somethings wrong, N_p_sync:{n_p_sync}")
        data_slots_per_sync = self.lam * n_p_sync - sys.atom
        if data_slots_per_sync <= 0:
            return None
        return math.ceil(sys.rho / data_slots_per_sync)

    @cached_property
    def Ns_external(self) -> int:
        """Sync floods between rounds (0 if sync is internal)."""
        if self.sync_internal:
            return 0
        n_p, _, _, tc_rest = self._rest(0)
        tc_last = tc_rest if n_p == 0 else self.t_charge   # λ > ρ: the only partition is the remainder
        ns = math.floor((self.t_round_at(0) + tc_last) / self.system.tsync)
        return 1 if ns == 0 else ns

    @property
    def Ns_eff(self) -> int:
        """``Ns`` for computing round quantities. Raises :class:`InfeasiblePlan` when ``Ns`` is None,
        instead of silently assuming 0 syncs (KNOWN_ISSUES #8, fixed)."""
        ns = self.Ns
        if ns is None:
            raise InfeasiblePlan(f"λ={self.lam}: in-round synchronisation impossible "
                                 f"(λ·Np_sync={self.lam * self.Np_sync} ≤ atom={self.system.atom})")
        return ns

    # ---------------------------------------------------------- Ns-dependent
    def Np_lamzero_at(self, n_sync: int) -> tuple[int, int]:
        """(number of partitions incl. remainder, length of remainder partition)."""
        n_p, lam_zero = divmod(self.system.rho_sync(n_sync), self.lam)
        if lam_zero > 0:
            n_p += 1
        return n_p, lam_zero

    def _rest(self, n_sync):
        n_p, lam_zero = self.Np_lamzero_at(n_sync)
        if lam_zero > 0:
            trest, tc_rest = self.system.t_partition(lam_zero)
            n_p -= 1
        else:
            trest, tc_rest = (0, 0)
        return n_p, lam_zero, trest, tc_rest

    def t_round_at(self, n_sync: int) -> float:
        """Start of first to end of last exchange (last recharge excluded)."""
        key = ("tround", n_sync)
        if key not in self._at:
            n_p, _, trest, tc_rest = self._rest(n_sync)
            if n_p == 0:
                # λ > ρ': the whole round is the (single) remainder partition; its recharge is the last one
                self._at[key] = trest
            else:
                self._at[key] = n_p * self.t_partition + (n_p - 1) * self.t_charge + (trest + tc_rest)
        return self._at[key]

    def t_ready_at(self, n_sync: int) -> float:
        """Time to complete the exchange and recharge, incl. external sync floods."""
        key = ("tready", n_sync)
        if key not in self._at:
            ns_external = 0 if self.sync_internal else self.Ns_external
            t_sf, tc_sf = self.system.t_syncflood
            n_p, _, trest, tc_rest = self._rest(n_sync)
            self._at[key] = (n_p * (self.t_partition + self.t_charge) + (trest + tc_rest)
                             + ns_external * (t_sf + tc_sf))
        return self._at[key]

    def e_round_at(self, n_sync: int) -> float:
        """Estimated energy of a round."""
        sys = self.system
        n_p, lam_zero = self.Np_lamzero_at(n_sync)
        e_part = self.seq.cost + sys.radio.e_wakeup
        if lam_zero > 0:
            erest = sys.costmap[lam_zero].cost + sys.radio.e_wakeup
            n_p -= 1
        else:
            erest = 0
        return erest + n_p * e_part

    # convenience properties using the plan's own Ns
    @property
    def Np(self) -> int:
        return self.Np_lamzero_at(self.Ns_eff)[0]

    @property
    def lam_zero(self) -> int:
        return self.Np_lamzero_at(self.Ns_eff)[1]

    @property
    def t_round(self) -> float:
        return self.t_round_at(self.Ns_eff)

    @property
    def t_ready(self) -> float:
        return self.t_ready_at(self.Ns_eff)

    @property
    def e_round(self) -> float:
        return self.e_round_at(self.Ns_eff)

    @property
    def t_sync_real(self) -> float:
        """Actual time between syncs: Np_sync partition periods."""
        return self.t_period * self.Np_sync

    def summary(self) -> dict:
        """All scalar quantities as a flat dict (errors become None)."""
        out = {"lam": self.lam}
        for name in ("cost", "e_partition", "t_partition", "t_charge", "valid_for_sync", "sync_internal",
                     "Np_sync", "Ns", "Ns_external", "Np", "lam_zero", "t_round", "t_ready", "e_round"):
            try:
                out[name] = getattr(self, name)
            except (ValueError, ZeroDivisionError):
                out[name] = None
        return out

    # ------------------------------------------------- layout and timeline
    def layout(self, n_sync: int | None = None) -> list[tuple[int, int]]:
        """Partitions in execution order as ``(length, sync_slots)``.

        The remainder partition (``lam_zero``) comes first. A partition carrying a sync flood
        spends ``atom`` of its slots on it. Same placement rule as the original
        ``sync_sequence_string``."""
        atom, lam = self.system.atom, self.lam
        N_s = self.Ns_eff if n_sync is None else n_sync
        N_p, lamzero = self.Np_lamzero_at(N_s)
        if N_s == 0:
            return ([(lamzero, 0)] if lamzero > 0 else []) + [(lam, 0)] * (N_p - (lamzero > 0))
        N_p_sync = self.Np_sync
        parts, since = [], math.inf
        if lamzero > 0:
            if lamzero > atom and (N_p_sync == 1 or N_p_sync * N_s > N_p):
                parts.append((lamzero, atom))
                since = 1
            else:
                parts.append((lamzero, 0))
        p = 1 if lamzero > 0 else 0
        while p < N_p:
            if since >= N_p_sync:
                parts.append((lam, atom))
                since = 1
            else:
                parts.append((lam, 0))
                since += 1
            p += 1
        return parts

    def timeline(self, n_sync: int | None = None) -> "Timeline":
        """Step through the round: active and recharge segments with absolute start/end times.

        Every recharge is computed by the system's charge model with its actual start time,
        so time-varying models (harvesting traces) work here. With the default constant-power
        model, ``t_round``/``t_ready`` equal the closed-form values."""
        sys = self.system
        N_s = self.Ns_eff if n_sync is None else n_sync
        segs, t = [], 0.0
        for i, (length, sync_slots) in enumerate(self.layout(N_s)):
            ta = sys.t_active(length)
            segs.append(Segment(i, "active", t, t + ta, length, sync_slots))
            t += ta
            tc = sys.recharge(sys.e_active(length), ta, t_start=t)
            segs.append(Segment(i, "charge", t, t + tc, length, sync_slots))
            t += tc
        ext = 0 if self.sync_internal else self.Ns_external
        sf = sys.sync_flood
        for j in range(ext):
            ta = sf.L * sys.radio.t_slot + sys.radio.t_wu
            segs.append(Segment(len(segs) // 2 + j, "sync_external", t, t + ta, sf.L, sf.L))
            t += ta
            tc = sys.recharge(sf.cost + sys.radio.e_wakeup, ta, t_start=t)
            segs.append(Segment(len(segs) // 2 + j, "charge", t, t + tc, sf.L, sf.L))
            t += tc
        return Timeline(self.lam, N_s, ext, sys.tsync, tuple(segs))

    def ascii(self, n_sync: int | None = None) -> str:
        """Partition/sync layout: one line per partition, 'x' = sync slot, '.' = data slot."""
        N_s = self.Ns_eff if n_sync is None else n_sync
        parts = self.layout(N_s)
        lines = ["x" * k + "." * (n - k) for n, k in parts]
        if N_s == 0 and self.Np_lamzero_at(0)[1] == 0:
            lines.insert(0, "")  # legacy rendering: empty first line when there is no remainder
        return "".join(line + "\n" for line in lines)


@dataclass(frozen=True)
class Segment:
    partition: int      # partition index (execution order)
    kind: str           # "active" | "charge" | "sync_external"
    start: float        # s
    end: float          # s
    length: int         # slots in the partition
    sync_slots: int     # slots of it used by a sync flood

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass(frozen=True)
class Timeline:
    lam: int
    n_sync: int
    n_sync_external: int
    tsync: float
    segments: tuple[Segment, ...]

    @property
    def t_round(self) -> float:
        """End of the last in-round active segment."""
        return max(s.end for s in self.segments if s.kind == "active")

    @property
    def t_ready(self) -> float:
        return self.segments[-1].end if self.segments else 0.0

    def sync_times(self) -> list[float]:
        """Start times of partitions carrying a sync flood (in-round and external)."""
        return [s.start for s in self.segments if s.kind in ("active", "sync_external") and s.sync_slots > 0]

    def to_frame(self):
        import pandas as pd
        return pd.DataFrame([s.__dict__ for s in self.segments])
