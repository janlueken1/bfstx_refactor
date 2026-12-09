"""Radio hardware specs and the ``Radio`` (spec + PHY + payload) used by the model."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from . import slots as S


@dataclass(frozen=True)
class RadioSpec:
    """Electrical characteristics of a transceiver (currents in A, times in s, voltage in V)."""
    radiomodel: str
    voltage: float
    i_sleep: float = 0.0
    i_tx: float = 0.0
    i_guard: float = 0.0
    i_idle: float = 0.0
    i_rx: float = 0.0
    i_scan: float = 0.0
    i_wu: float = 0.0
    t_wu: float = 0.0


NRF52833_BLE = RadioSpec(
    radiomodel="nrf52833", voltage=3,
    i_sleep=1.5e-6,   # ION_RAMOFF_RTC
    i_tx=6e-3,        # IRADIO_TX1
    i_guard=6e-3,     # IRADIO_RX0
    i_idle=110e-6,    # ISTBY_X32M_X1
    i_rx=6e-3, i_scan=6e-3,
    i_wu=785e-6,      # ISTART_X32M_X1
    t_wu=200e-6,      # tPOWERUP_X32M_X1
)

NRF52833_IEEE = RadioSpec(
    radiomodel="nrf52833", voltage=3,
    i_sleep=2.6e-6,   # ION_RAMON_RTC
    i_tx=6e-3, i_guard=6.2e-3, i_idle=110e-6, i_rx=6.2e-3, i_scan=6.2e-3,
    i_wu=785e-6, t_wu=200e-6,
)

DW3000 = RadioSpec(
    radiomodel="dw3000", voltage=3,
    i_sleep=850e-9,
    i_wu=(1.5e-3 * 1e-3 + 8e-3 * 10e-6) / 1010e-6,  # avg over OSC startup + WR TX DATA
    t_wu=1010e-6,
)

#: default hardware for each PHY
PHY_SPECS: dict[str, RadioSpec] = {
    "BLE125K": NRF52833_BLE,
    "BLE500K": NRF52833_BLE,
    "BLE1M": NRF52833_BLE,
    "NARROWBAND": NRF52833_IEEE,
    "UWB": DW3000,
}

_SLOT_BUILDERS = {
    "BLE125K": S.slots_ble_narrowband,
    "BLE500K": S.slots_ble_narrowband,
    "BLE1M": S.slots_ble_narrowband,
    "NARROWBAND": S.slots_ble_narrowband,
    "UWB": S.slots_uwb,
}


@dataclass(frozen=True)
class Radio:
    """A transceiver operating with a given PHY and payload. Immutable and hashable."""
    phy: str
    payload_length: int = S.PAYLOAD_BLUEFLOOD
    spec: RadioSpec | None = None
    t_guard: float = S.T_GUARD

    def __post_init__(self):
        if self.phy not in PHY_SPECS:
            raise ValueError(f"Radio: '{self.phy}' is not a known PHY.")
        if self.spec is None:
            object.__setattr__(self, "spec", PHY_SPECS[self.phy])

    # convenience pass-through
    @property
    def voltage(self) -> float:
        return self.spec.voltage

    @property
    def i_sleep(self) -> float:
        return self.spec.i_sleep

    @property
    def t_wu(self) -> float:
        return self.spec.t_wu

    @cached_property
    def slots(self) -> dict[str, S.Slot]:
        return _SLOT_BUILDERS[self.phy](self, self.payload_length, self.t_guard)

    @property
    def t_slot(self) -> float:
        return self.slots["RX"].duration

    @property
    def e_wakeup(self) -> float:
        return self.spec.i_wu * self.spec.t_wu * self.spec.voltage

    @property
    def p_sleep(self) -> float:
        return self.spec.voltage * self.spec.i_sleep

    def e_slot(self, name: str) -> float:
        slot = self.slots[name]
        return slot.duration * slot.i_avg * self.spec.voltage

    def slot_weights(self, mode: str = "fsm") -> dict[str, float]:
        """Energy per slot type. ``naive`` assigns every slot the worst-case slot energy."""
        if mode == "fsm":
            return {name: self.e_slot(name) for name in self.slots}
        if mode == "naive":
            worst = max(self.slot_weights("fsm").values())
            return {name: worst for name in self.slots}
        raise ValueError(f"unexpected slot weight mode: {mode}")
