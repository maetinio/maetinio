from .basic import REGISTRY
from .extra import DayWidget, MediaWidget

REGISTRY.update({"bigday": DayWidget, "media": MediaWidget})

__all__ = ["REGISTRY"]
