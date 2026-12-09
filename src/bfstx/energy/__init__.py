"""Energy-harvesting circuit: capacitor budget and recharge time.
Replaces old: circuit.py and the circuit dicts in configs.py."""
from .circuit import PRESETS, Circuit, circuit_from_spec

__all__ = ["Circuit", "circuit_from_spec", "PRESETS"]
