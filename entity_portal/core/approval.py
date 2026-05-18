from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Any, List, Optional


@dataclass
class EndpointDescriptor:
    area_id: str
    transport_type: str = "STOMP"
    connection_config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ApprovalResult:
    session_id: str
    endpoint: Optional[EndpointDescriptor] = None