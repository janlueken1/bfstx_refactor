"""Glossy flooding as an extended FSM (EFSM) and its worst-case slot-window costs.

The DP code below (``successors`` … ``get_max_single_traversal``) is a verbatim
port of the original ``fsm.py``; see its docstrings for the algorithm.
States: RE (empty receive), RX, TX, ID (idle); s0 is the flood boundary.
H = network diameter (hops), R = Glossy retransmissions, E = tolerated RX errors.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .base import Costmap, Sequence, STXProtocol, register

from collections import namedtuple, deque
from typing import Generator
import math

# ---------------------------------------------------------------------------
# EFSM state & transition kernel  (f is frozen at 0 throughout)
# ---------------------------------------------------------------------------

State = namedtuple("State", ["node", "f", "c", "r", "e"])

WEIGHTED_NODES = {"RE", "RX", "TX", "ID"}


def successors(s: State, H: int, R: int, E: int) -> Generator[State, None, None]:
    """Yield every EFSM successor of s (f always stays 0 here)."""
    node, f, c, r, e = s
    # f is always 0; we keep it in the tuple for API consistency but never
    # increment it — the window lives entirely within one flood.

    if node == "s0":
        # Within a window f is frozen, so only intra-flood edges are live.
        # s0 → sf  would end the flood; we skip it (f==F condition, not applicable).
        # s0 → RE / RX / TX  (the f<F branch, valid since f=0 < any F>=1)
        yield State("RE", f, c+1, r,   e  )
        yield State("RX", f, c+1, r,   e  )
        yield State("TX", f, c+1, r+1, e  )

    elif node == "RE":
        if c < H + R:
            yield State("RE", f, c+1, r,   e  )
            yield State("RX", f, c+1, r,   e  )
        if c == H + R:
            yield State("s0", f, 0,   r,   0  )

    elif node == "RX":
        if c < H + R:
            yield State("TX", f, c+1, r+1, e  )
        if c < H + R and e < E:
            yield State("RE", f, c+1, r,   e+1)
            yield State("RX", f, c+1, r,   e+1)
        if c == H + R:
            yield State("s0", f, 0,   0,   0  )

    elif node == "TX":
        if c < H + R and r < R:
            yield State("TX", f, c+1, r+1, e  )
        if r == R and c < H + R:
            yield State("ID", f, c+1, 0,   e  )
        if c == H + R:
            yield State("s0", f, 0,   0,   0  )

    elif node == "ID":
        if c < H + R:
            yield State("ID", f, c+1, r,   e  )
        if c == H + R:
            yield State("s0", f, 0,   r,   0  )

    # "sf" has no outgoing edges; "s0" handled above


# ---------------------------------------------------------------------------
# Enumerate every valid starting EFSM state  (f = 0)
# ---------------------------------------------------------------------------

def all_states(H: int, R: int, E: int) -> list[State]:
    """
    Return every structurally valid EFSM state with f=0.
    Validity rules (from the FSM semantics):
      c in 0 .. H+R
      r in 0 .. R
      e in 0 .. E
      node in {s0, RE, RX, TX, ID}   (sf excluded — no outgoing edges)
    """
    states = []
    for node in ("s0", "RE", "RX", "TX", "ID"):
        for c in range(H + R + 1):
            for r in range(R + 1):
                for e in range(E + 1):
                    states.append(State(node, 0, c, r, e))
    return states


# ---------------------------------------------------------------------------
# s0-closure: from a weighted state we may reach s0 and immediately re-enter
# a weighted state in the same "step count".  We model s0 as a transparent
# pass-through by pre-computing, for every state s, the set of weighted
# states reachable via a chain  s → (s0)* → weighted  without consuming
# an extra l-step.
# ---------------------------------------------------------------------------

def weighted_successors(s: State, H: int, R: int, E: int) -> list[State]:
    """
    All weighted states reachable from s in one or more FSM transitions,
    where s0 transitions are transparent (do not count as weighted steps).
    """
    result = []
    visited = set()
    queue = deque([s])
    while queue:
        cur = queue.popleft()
        for nxt in successors(cur, H, R, E):
            if nxt in visited:
                continue
            visited.add(nxt)
            if nxt.node in WEIGHTED_NODES:
                result.append(nxt)
            else:
                # nxt is s0 — keep expanding transparently
                queue.append(nxt)
    return result


# ---------------------------------------------------------------------------
# Main DP
# ---------------------------------------------------------------------------

def get_costmap(
    H: int,
    R: int,
    E: int,
    weights: dict[str, float],
    Lmax: int,
    weightmax: float,
) -> dict[int, dict]:
    """
    Returns
    -------
    results : dict { L : {"cost": float, "sequence": list[str]} }
        Populated for L = 1, 2, … until cost >= weightmax or L > Lmax.
        The entry for the first L that hits weightmax is NOT included.
    """
    NEG_INF = -math.inf

    states = all_states(H, R, E)
    state_index = {s: i for i, s in enumerate(states)}
    N = len(states)

    # dp[i] = best cost to arrive at states[i] with exactly l weighted steps
    dp      = [NEG_INF] * N   # current l
    pred    = {}               # (state_idx, l) -> (prev_state_idx, l-1)  for backtrack

    # Initialise l=0: every state is a valid start with cost 0
    for i in range(N):
        dp[i] = 0.0

    # Pre-compute weighted successor lists (transparent s0 pass-through)
    w_succ: list[list[State]] = [
        weighted_successors(states[i], H, R, E) for i in range(N)
    ]

    results: dict[int, dict] = {}

    for l in range(1, Lmax + 1):
        dp_next = [NEG_INF] * N

        for i, s in enumerate(states):
            if dp[i] is NEG_INF or dp[i] == NEG_INF:
                continue
            for nxt in w_succ[i]:
                if nxt not in state_index:
                    continue          # outside valid state space (shouldn't happen)
                j = state_index[nxt]
                candidate = dp[i] + weights[nxt.node]
                if candidate > dp_next[j]:
                    dp_next[j] = candidate
                    pred[(j, l)] = (i, l - 1)

        dp = dp_next

        # Best cost at this l
        best_idx = max(range(N), key=lambda i: dp[i])
        best_cost = dp[best_idx]

        if best_cost == NEG_INF:
            # No path of length l exists at all
            break

        if best_cost > weightmax:
            break   # exceeds the limit: do NOT record this L; stop (cost == limit still fits, paper C1)

        # Backtrack to recover sequence
        sequence = []
        cur_idx, cur_l = best_idx, l
        while cur_l > 0:
            sequence.append(states[cur_idx].node)
            cur_idx, cur_l = pred[(cur_idx, cur_l)]
        sequence.reverse()

        results[l] = {"cost": best_cost, "avgcost":best_cost/l,"sequence": sequence}

    return results



def get_max_single_traversal(
    H: int,
    R: int,
    E: int,
    weights: dict[str, float],
) -> dict:
    """
    Finds the maximum-weight path that starts at the true initial EFSM state
    (node="s0", f=c=r=e=0) and ends the first time it returns to s0
    (i.e. one full flood cycle, c running 0 .. H+R and then wrapping).
 
    Because every non-terminal transition increases c by exactly 1 (and the
    only transitions that don't are the terminal ones back to s0, which end
    the traversal), the reachable state graph between the two s0 visits is a
    DAG layered by c = 0, 1, ..., H+R. We DP layer-by-layer, which is exact
    (no need for the s0-transparency trick used in get_costmap, since s0
    only occurs at the very start and very end here).
 
    Returns
    -------
    {"L": int, "cost": float, "sequence": list[str]}
        L is the number of transitions taken (== number of weighted nodes
        visited + 1, for the final transition back into s0).
        sequence includes both the leading and trailing "s0".
    """
    NEG_INF = -math.inf
 
    start = State("s0", 0, 0, 0, 0)
 
    dp: dict[State, float] = {start: 0.0}
    parent: dict[State, State] = {}
 
    # Advance layer by layer: after this loop, dp holds every reachable
    # state with c == H+R (the last weighted layer before wrapping to s0).
    for _c_level in range(H + R):
        next_dp: dict[State, float] = {}
        for s, cost in dp.items():
            for nxt in successors(s, H, R, E):
                if nxt.node == "s0":
                    continue  # terminal transition — handled after the loop
                candidate = cost + weights[nxt.node]
                if candidate > next_dp.get(nxt, NEG_INF):
                    next_dp[nxt] = candidate
                    parent[nxt] = s
        dp = next_dp
 
    if not dp:
        raise ValueError("No traversal found — check H, R values.")
 
    # Pick the best final (weighted-state -> s0) transition.
    best_cost = NEG_INF
    best_state = None
    for s, cost in dp.items():
        for nxt in successors(s, H, R, E):
            if nxt.node == "s0" and cost > best_cost:
                best_cost = cost
                best_state = s
 
    if best_state is None:
        raise ValueError("No path back to s0 found — check H, R values.")
 
    # Backtrack the node sequence (leading s0 ... best_state).
    sequence = []
    cur = best_state
    while cur != start:
        sequence.append(cur.node)
        cur = parent[cur]
    sequence.append(start.node)
    sequence.reverse()
    sequence.append("s0")  # the closing transition back into s0
 
    sequence = sequence[1:-1] #remove the s0 states
    L = len(sequence)  # number of transitions taken
 
    return {"L": L, "cost": best_cost, "sequence": sequence}


@lru_cache(maxsize=256)
def _costmap_cached(H, R, E, weights_items, Lmax, max_weight):
    raw = get_costmap(H, R, E, dict(weights_items), Lmax, max_weight)
    return Costmap({L: Sequence(L, v["cost"], tuple(v["sequence"])) for L, v in raw.items()})


@lru_cache(maxsize=256)
def _syncflood_cached(H, R, E, weights_items):
    raw = get_max_single_traversal(H, R, E, dict(weights_items))
    return Sequence(raw["L"], raw["cost"], tuple(raw["sequence"]))


@register
@dataclass(frozen=True)
class Glossy(STXProtocol):
    H: int      # network diameter
    R: int      # retransmissions per node
    E: int = 0  # tolerated RX errors
    name = "glossy"

    @property
    def atom(self) -> int:
        return self.H + self.R

    def costmap(self, weights, Lmax, max_weight=float("inf")) -> Costmap:
        return _costmap_cached(self.H, self.R, self.E, tuple(sorted(weights.items())), Lmax, max_weight)

    def sync_flood(self, weights) -> Sequence:
        return _syncflood_cached(self.H, self.R, self.E, tuple(sorted(weights.items())))
