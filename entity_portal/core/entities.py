from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Any
from entity_portal.core.access_levels import AccessLevel
from entity_portal.core.approval import EndpointDescriptor


class EntityType(Enum):
    DERA = auto()
    DSO = auto()
    DERO = auto()
    TSO = auto()
    ISO = auto()
    RTO = auto()


@dataclass
class EntityInfo:
    entity_id: str
    type: EntityType
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class SessionContext:
    session_id: str
    entity_info: EntityInfo
    negotiation_history: list[NegotiationStep] = field(default_factory=list)
    allowed_read_access: list[Transaction] = field(default_factory=list)
    allowed_write_access: list[Transaction] = field(default_factory=list)
    allowed_setpoints: list[Transaction] = field(default_factory=list)      
    allowed_access_level: Optional[AccessLevel] = AccessLevel.NONE
    endpoint: Optional[EndpointDescriptor] = None
    status: Literal['NOT_STARTED','REGISTERED', 'APPROVED', 'REJECTED', 'IN_PROGRESS'] = 'NOTE_STARTED'
