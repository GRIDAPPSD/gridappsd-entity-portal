from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Any, List, Optional

@dataclass
class AccessLevel(Enum):
    READ = auto()
    LOW = auto()
    HIGH = auto()
    PARTICIPANT = auto()
    NONE = auto()
