"""Slot definitions: each slot type (RX, TX, RE, ID) is a list of (duration, current) tasks.

Numerically identical port of the original ``slots.py``. Datasheet constants are kept as-is
(see KNOWN_ISSUES.md for suspicious ones).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import airtime as at

# -------------------------------- General --------------------------------
PAYLOAD_SMALL = 2            # arbitrary small payload size
PAYLOAD_UWB_DATASHEET = 12   # payload size used in UWB datasheet
PAYLOAD_BLUEFLOOD = 38       # payload size used in BlueFlood
PAYLOAD_LARGE = 127          # max payload size for IEEE narrowband

T_SLOT_BUFFER = 0.170e-3     # difference between airtime+guard and total slot duration (SW delays etc.)
T_GUARD = 32e-6              # default guard duration

# -------------------------------- DW3000 --------------------------------
# 3V, 6.8Mb/s (850kbps PHR), channel 5, preamble 64 symbols, PRF 64
DW_I_PLL = 18e-3
DW_I_PREAMBLE_TX = 48e-3
DW_I_PREAMBLE_RX = 78e-3
DW_I_PREAMBLE_HUNT = 70e-3
DW_I_PACKET_TX = 40e-3       # assumed constant over payload size
DW_I_PAYLOAD_RX = 70e-3

DW_T_PLL_LOCK = 20e-6
DW_T_PREAMBLE = 73.27e-6

# payload durations from the DW1000 calculator
PAYLOAD_DURATION_MAP_UWB = {
    PAYLOAD_SMALL: 30e-6,
    PAYLOAD_UWB_DATASHEET: 40e-6,
    PAYLOAD_BLUEFLOOD: 67e-6,
    PAYLOAD_LARGE: 176e-6,
}


def get_uwb_tpld(pld: float) -> float:
    return np.interp(pld, list(PAYLOAD_DURATION_MAP_UWB.keys()), list(PAYLOAD_DURATION_MAP_UWB.values()))


@dataclass(frozen=True)
class Slot:
    action: str
    duration: float
    i_avg: float

    @classmethod
    def from_tasks(cls, action: str, tasks: list[dict]) -> "Slot":
        duration = sum(task["t"] for task in tasks)
        i_sum = sum(task["i"] * task["t"] for task in tasks)
        t_sum = sum(task["t"] for task in tasks)
        return cls(action, duration, i_sum / t_sum)


#: The original code added the preamble to t_slot although ``get_airtime`` already includes it. Set True
#: only to reproduce the original numbers (golden tests).
LEGACY_DOUBLE_PREAMBLE = False


def slots_ble_narrowband(radio, payload_length: int, t_guard: float = T_GUARD) -> dict[str, Slot]:
    spec = radio.spec
    airtime = at.get_airtime(payload_length, radio.phy)   # includes the preamble
    preamble_duration = at.get_preamble_duration(radio.phy)
    t_slot = airtime + T_SLOT_BUFFER
    if LEGACY_DOUBLE_PREAMBLE:
        t_slot += preamble_duration

    rx = [
        {"t": t_guard, "i": spec.i_guard},
        {"t": airtime, "i": spec.i_rx},
        {"t": t_slot - (airtime + t_guard), "i": spec.i_idle},
    ]
    tx = [
        {"t": preamble_duration, "i": spec.i_tx},
        {"t": airtime - preamble_duration, "i": spec.i_tx},
        {"t": t_slot - airtime, "i": spec.i_idle},
    ]
    re = [
        {"t": t_guard, "i": spec.i_scan},
        {"t": preamble_duration / 2, "i": spec.i_scan},
        {"t": t_slot - (t_guard + preamble_duration / 2), "i": spec.i_idle},
    ]
    idle = [{"t": t_slot, "i": spec.i_idle}]
    return {
        "RX": Slot.from_tasks("RX", rx),
        "TX": Slot.from_tasks("TX", tx),
        "RE": Slot.from_tasks("RE", re),
        "ID": Slot.from_tasks("ID", idle),
    }


def slots_uwb(radio, payload_length: int, t_guard: float = T_GUARD) -> dict[str, Slot]:
    spec = radio.spec
    t_payload = get_uwb_tpld(payload_length)
    t_slot = DW_T_PLL_LOCK + DW_T_PREAMBLE + t_payload + T_SLOT_BUFFER
    t_idle_tx = t_slot - (DW_T_PLL_LOCK + DW_T_PREAMBLE + t_payload)
    t_idle_rx = t_slot - (DW_T_PLL_LOCK + t_guard + DW_T_PREAMBLE + t_payload)

    tx = [
        {"t": DW_T_PLL_LOCK, "i": DW_I_PLL},
        {"t": DW_T_PREAMBLE, "i": DW_I_PREAMBLE_TX},
        {"t": t_payload, "i": DW_I_PACKET_TX},
        {"t": t_idle_tx, "i": DW_I_PLL},
    ]
    rx = [
        {"t": DW_T_PLL_LOCK, "i": DW_I_PLL},
        {"t": t_guard, "i": DW_I_PREAMBLE_HUNT},
        {"t": DW_T_PREAMBLE, "i": DW_I_PREAMBLE_RX},
        {"t": t_payload, "i": DW_I_PAYLOAD_RX},
        {"t": t_idle_rx, "i": DW_I_PLL},
    ]
    re = [
        {"t": t_guard * 2, "i": DW_I_PREAMBLE_HUNT},
        {"t": t_slot - (t_guard * 2), "i": DW_I_PLL},
    ]
    idle = [{"t": t_slot, "i": spec.i_idle}]  # NOTE: i_idle is 0 for DW3000 (KNOWN_ISSUES)
    return {
        "RX": Slot.from_tasks("RX", rx),
        "TX": Slot.from_tasks("TX", tx),
        "RE": Slot.from_tasks("RE", re),
        "ID": Slot.from_tasks("ID", idle),
    }
