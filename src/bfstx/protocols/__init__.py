"""STX protocols behind a common interface (STXProtocol). Glossy implemented.
Replaces old: fsm.py and protocol.py."""
from .base import Costmap, Sequence, STXProtocol, available_protocols, make_protocol, register
from .glossy import Glossy

__all__ = ["Costmap", "Sequence", "STXProtocol", "Glossy", "make_protocol", "register", "available_protocols"]
