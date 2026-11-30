from abc import ABC

from .bus import Bus


################################################################################
class Module(ABC):
    # Each subclass defines its register map as a nested `class Registers(IntEnum)`.
    # It is intentionally not declared here: a declaration in the base class
    # makes type checkers reject or widen the subclasses' own enums.

    def __init__(self, bus: Bus):
        self.bus = bus
