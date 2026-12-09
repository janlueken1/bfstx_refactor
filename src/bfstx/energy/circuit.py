"""Energy-harvesting circuit: harvester -> converter -> capacitor -> converter -> load."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Circuit:
    efficiency_in: float
    efficiency_out: float
    capacitance: float      # F
    v_on: float             # V
    v_off: float            # V
    v_harv: float           # V
    i_harv: float           # A (already scaled by lux * amount)

    def __post_init__(self):
        if not self.v_on > self.v_off:
            raise ValueError(f"Circuit: v_on ({self.v_on} V) must be greater than v_off ({self.v_off} V)")
        if self.capacitance <= 0:
            raise ValueError(f"Circuit: capacitance must be positive, got {self.capacitance}")

    @classmethod
    def from_config(cls, config: dict) -> "Circuit":
        """Build from either the flat form (field names, optional ``power``/``lux``/``amount``)
        or the legacy nested form ``{"converter":…, "capacitor":…, "energy_harv":…}``."""
        if "capacitor" in config:  # legacy nested
            cap, harv, conv = config["capacitor"], config["energy_harv"], config["converter"]
            flat = dict(efficiency_in=conv["efficiency_in"], efficiency_out=conv["efficiency_out"],
                        capacitance=cap["capacitance"], v_on=cap["v_on"], v_off=cap["v_off"],
                        v_harv=harv["v_harv"], i_harv=harv["i_harv"],
                        lux=harv.get("lux", 1), amount=harv.get("amount", 1))
        else:
            flat = dict(config)
        lux, amount = flat.pop("lux", 1), flat.pop("amount", 1)
        power = flat.pop("power", None)
        if power is not None:
            flat["i_harv"] = power / flat["v_harv"]
        flat["i_harv"] = flat["i_harv"] * lux * amount
        return cls(**flat)

    @property
    def power_harv(self) -> float:
        return self.v_harv * self.i_harv

    @property
    def power_in(self) -> float:
        """Net input power after converter efficiency."""
        return self.power_harv * self.efficiency_in

    @property
    def energy_budget(self) -> float:
        """Usable energy between v_on and v_off."""
        return (self.capacitance / 2) * (self.v_on**2 - self.v_off**2) * self.efficiency_out

    def capacitance_for_budget(self, budget: float) -> float:
        return (2 * budget) / (self.efficiency_out * (self.v_on**2 - self.v_off**2))

    def voltage_after(self, power_load: float, duration: float) -> float:
        power_net = self.power_in - (power_load / self.efficiency_out)
        if power_net >= 0:
            return self.v_on
        root = self.v_on**2 + (2 / self.capacitance) * power_net * duration
        if root < 0:
            raise ValueError(
                f"Capacitor voltage would become imaginary (root={root:.4f}). "
                f"power_load={power_load}, duration={duration} imply more energy is consumed "
                f"than can be stored in a single capacitor charge. Likely lambda > lambda_max")
        return math.sqrt(root)

    def t_charge(self, e_active: float, t_active: float, p_sleep: float) -> float:
        """Time to recharge to v_on after spending ``e_active`` J over ``t_active`` s;
        the load draws ``p_sleep`` W while recharging."""
        v_low = self.voltage_after(e_active / t_active, t_active)
        if v_low == self.v_on:
            return 0.0
        power_net_sleep = self.power_in - (p_sleep / self.efficiency_out)
        return (self.capacitance * (self.v_on**2 - v_low**2)) / (2 * power_net_sleep)


#: presets (legacy-equivalent values)
POWER_DEFAULT = 0.5e-3       # ~1 Riotee/Camaroptera solar panel at overcast sky in W
HARVESTER_VOLTAGE_DEFAULT = 3

PRESETS: dict[str, dict] = {
    "default": dict(efficiency_in=1, efficiency_out=1, capacitance=33e-3, v_on=3, v_off=2.2,
                    v_harv=HARVESTER_VOLTAGE_DEFAULT, i_harv=POWER_DEFAULT / HARVESTER_VOLTAGE_DEFAULT),
    "camaroptera": dict(efficiency_in=1, efficiency_out=0.85, capacitance=33e-3, v_on=3, v_off=2.2,
                        v_harv=HARVESTER_VOLTAGE_DEFAULT, i_harv=POWER_DEFAULT / HARVESTER_VOLTAGE_DEFAULT),
    "riotee": dict(efficiency_in=1, efficiency_out=0.85, capacitance=220e-6, v_on=3, v_off=2.2,
                   v_harv=4.46, i_harv=1.233183857e-3, lux=1 / 10, amount=1),
}


def circuit_from_spec(spec: dict | str) -> Circuit:
    """``"riotee"`` or ``{"preset": "default", "capacitance": 1e-3, "power": 1e-3}``."""
    if isinstance(spec, str):
        spec = {"preset": spec}
    spec = dict(spec)
    base = dict(PRESETS[spec.pop("preset", "default")])
    if "power" in spec:  # power is the total harvested power: overrides the preset's current and scaling
        for k in ("i_harv", "lux", "amount"):
            base.pop(k, None)
    base.update(spec)
    return Circuit.from_config(base)
