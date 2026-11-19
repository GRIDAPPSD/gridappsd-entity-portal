from __future__ import annotations
from enum import Enum, auto

class AccessLevel(Enum):
    READ = auto()
    LOW = auto()
    HIGH = auto()
    PARTICIPANT = auto()
    NONE = auto()
