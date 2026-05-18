from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Any, List, Optional

from .access_levels import AccessLevel
from .approval import EndpointDescriptor

@dataclass
class Transaction:
    object_class: str
    fields: List[str] = field(default_factory=list)
    measurements: List[str] = field(default_factory=list)


@dataclass
class NegotiationRequest:
    session_id: str
    # --- REQUESTED capabilities ---
    requested_read_access: List[Transaction] = field(default_factory=list)
    requested_write_access: List[Transaction] = field(default_factory=list)
    desired_access_level: Optional[AccessLevel] = None

    # --- OFFERED capabilities ---
    offered_read_access: List[Transaction] = field(default_factory=list)
    offered_write_access: List[Transaction] = field(default_factory=list)
    offered_access_level: Optional[AccessLevel] = None
   
@dataclass
class NegotiationStep:
    step_index: int
    negotiation_request: Optional[NegotiationRequest] = None
    negotiation_response: Optional[NegotiationResponse] = None
    note: Optional[str] = None


@dataclass
class NegotiationResponse:
    session_id: str
    status: Literal['NOTE_STARTED','REGISTERED', 'APPROVED', 'REJECTED', 'IN_PROGRESS'] = 'NOT_STARTED'
    negotiation_access_level: Optional[AccessLevel] = None
    negotiation_read_access: List[Transaction] = field(default_factory=list)
    negotiation_write_access: List[Transaction] = field(default_factory=list)
    reason: Optional[str] = None
    not_included: Optional[List[Transaction]] = field(default_factory=list)
    endpoint: Optional[EndpointDescriptor] = None