"""Radio hardware: airtime, slot types (RX/TX/RE/ID) and their energy.
Replaces old: air_time_computation.py, slots.py, radio.py."""
from .radio import DW3000, NRF52833_BLE, NRF52833_IEEE, PHY_SPECS, Radio, RadioSpec
from .slots import Slot

__all__ = ["Radio", "RadioSpec", "Slot", "PHY_SPECS", "NRF52833_BLE", "NRF52833_IEEE", "DW3000"]
