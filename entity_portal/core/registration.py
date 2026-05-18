from __future__ import annotations
from dataclasses import dataclass
from typing import Optional
from typing import Literal

from .entities import EntityInfo

@dataclass
class RegistrationRequest:
    requesting_entity: EntityInfo


@dataclass
class RegistrationResult:
    status: Literal['APPROVED', 'PENDING', 'REJECTED']
    session_id: str
    reason: Optional[str] = None
