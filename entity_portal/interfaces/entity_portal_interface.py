from typing import Protocol, runtime_checkable


@runtime_checkable
class EntityPortalInterface(Protocol):
    """Interface for entity portal implementations.

    Implementers should provide concrete behavior for connection lifecycle
    and entity negotiation/approval handlers.
    """

    def connect(self) -> None:
        """Establish a connection. Implement in concrete classes."""
        ...

    def on_register(self) -> None:
        """Handle registration logic."""
        ...

    def on_negotiate(self) -> None:
        """Handle negotiation logic."""
        ...

    def approve(self) -> None:
        """Handle approval logic."""
        ...


from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum, auto
from typing import Dict, List, Optional, Any


# ---------------------------------------------------------------------------
# Shared domain objects
# ---------------------------------------------------------------------------

class AccessLevel(Enum):
    READ = auto()
    LOW = auto()
    HIGH = auto()
    PARTICIPANT = auto()


@dataclass
class EntityInfo:
    entity_id: str
    name: str
    metadata: Dict[str, Any]


@dataclass
class RegistrationRequest:
    requesting_entity: EntityInfo
    owning_entity: EntityInfo
    relationship_type: str
    credentials: Dict[str, Any]


@dataclass
class RegistrationResult:
    approved: bool
    session_id: Optional[str] = None
    reason: Optional[str] = None


@dataclass
class CapabilityRequest:
    """
    Capability proposal FROM one entity TO the other.
    Either side can issue a new proposal during negotiation.
    """
    session_id: str
    from_entity_id: str       # who is sending this proposal
    to_entity_id: str         # who should respond
    requested_read_points: List[str]
    requested_write_points: List[str]
    desired_access_level: AccessLevel
    # free‑form: pricing terms, justification, envelopes, etc.
    terms: Dict[str, Any] = None


@dataclass
class CapabilityOffer:
    """
    Counter‑proposal or response FROM the other entity.
    It can tighten or expand what is being offered.
    """
    session_id: str
    from_entity_id: str
    to_entity_id: str
    allowed_read_points: List[str]
    allowed_write_points: List[str]
    max_access_level: AccessLevel
    terms: Dict[str, Any] = None
    model_subset_ref: Optional[str] = None


class NegotiationState(Enum):
    """
    Lifecycle of negotiation; allows multiple back‑and‑forth rounds.
    """
    NOT_STARTED = auto()
    IN_PROGRESS = auto()
    AGREED = auto()
    REJECTED = auto()


@dataclass
class NegotiationStep:
    """
    One step in the back‑and‑forth process.
    Either a request or an offer; implementations may store a sequence of these.
    """
    step_index: int
    request: Optional[CapabilityRequest] = None
    offer: Optional[CapabilityOffer] = None
    # optional free‑form notes (e.g., "counter‑offer, price too high")
    note: Optional[str] = None


@dataclass
class NegotiationResult:
    """
    Snapshot of the current negotiation status after processing a step.
    """
    session_id: str
    state: NegotiationState
    steps: List[NegotiationStep]

    # Only populated once state == AGREED
    final_access_level: Optional[AccessLevel] = None
    agreed_read_points: List[str] = None
    agreed_write_points: List[str] = None

    # Only populated once state == REJECTED
    reason: Optional[str] = None


@dataclass
class EndpointDescriptor:
    endpoint_id: str
    read_topics: List[str]
    write_topics: List[str]
    transport_type: str
    transport_config: Dict[str, Any]


@dataclass
class ApprovalResult:
    approved: bool
    session_id: str
    endpoint: Optional[EndpointDescriptor] = None
    reason: Optional[str] = None


# ---------------------------------------------------------------------------
# PortalCoordinator interface
# ---------------------------------------------------------------------------

class PortalCoordinator(ABC):
    """
    Technology‑neutral interface for the Entity Portal Coordinator.
    """

    # --- Registration ---

    @abstractmethod
    def register(self, req: RegistrationRequest) -> RegistrationResult:
        raise NotImplementedError

    # --- Negotiation (multi‑step) ---

    @abstractmethod
    def negotiate(
        self,
        session_id: str,
        request: Optional[CapabilityRequest] = None,
        offer: Optional[CapabilityOffer] = None,
    ) -> NegotiationResult:
        """
        Process ONE negotiation step for the given session and return
        the updated negotiation status.

        Rules / intent:

          * Either `request` OR `offer` must be provided (not both).
          * Each call represents a single move in the negotiation
            (e.g., "I want all voltage‑control devices", or
            "I'll give you only this subset at low priority").
          * The coordinator:
              - appends this step to the negotiation history,
              - updates the NegotiationState:
                    - NOT_STARTED → IN_PROGRESS on first step
                    - stays IN_PROGRESS while the parties are still
                      exchanging proposals
                    - moves to AGREED when both parties indicate agreement
                      (implementation‑specific logic)
                    - moves to REJECTED if either party explicitly rejects.
              - if AGREED, computes the final agreed access level
                and point lists.

        Because negotiation is iterative, clients can call `negotiate`
        multiple times until the returned `NegotiationResult.state` is
        either AGREED or REJECTED.
        """
        raise NotImplementedError

    @abstractmethod
    def get_negotiation_state(self, session_id: str) -> NegotiationResult:
        """
        Return the current negotiation status and full history of steps
        for the given session. This allows either entity to poll progress
        or recover state after a restart.
        """
        raise NotImplementedError

    # --- Approval & endpoint provisioning ---

    @abstractmethod
    def approve(
        self,
        session_id: str,
        transport_type: str,
        transport_config_factory: callable,
    ) -> ApprovalResult:
        raise NotImplementedError

    # --- Optional lifecycle helpers ---

    @abstractmethod
    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def close_session(self, session_id: str) -> None:
        raise NotImplementedError