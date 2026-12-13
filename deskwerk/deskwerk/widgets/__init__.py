from .basic import REGISTRY
from .extra import DayWidget, MediaWidget
from .monitor import BatteryWidget, NetworkWidget

REGISTRY.update({"bigday": DayWidget, "media": MediaWidget, "network": NetworkWidget, "battery": BatteryWidget})

__all__ = ["REGISTRY"]
