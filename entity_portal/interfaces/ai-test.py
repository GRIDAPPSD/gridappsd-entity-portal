from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, List, Optional, Protocol, Any
import uuid
import logging

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Core domain concepts
# ---------------------------------------------------------------------------

class AccessLevel(Enum):
    """Access levels discussed in the meetings."""
    READ_ONLY = auto()
    LOW = auto()
    HIGH = auto()
    PARTICIPANT = auto()   # participates directly in deconfliction


@dataclass
class EntityInfo:
    """Represents an external or internal entity."""
    entity_id: str
    name: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RegistrationRequest:
    requesting_entity: EntityInfo
    owning_entity: EntityInfo
    # e.g. 'aggregator', 'microgrid', etc.
    relationship_type: str
    # free-form data (contracts, certificates, etc.)
    credentials: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RegistrationResult:
    approved: bool
    reason: Optional[str] = None
    # handle for subsequent negotiation
    session_id: Optional[str] = None


@dataclass
class CapabilityRequest:
    """
    What the external entity wants to read / control.
    This is at the 'abstract' level: PCC, operating envelope, etc.
    """
    session_id: str
    requested_read_points: List[str]  # abstract points / datasets
    requested_write_points: List[str]
    desired_access_level: AccessLevel


@dataclass
class CapabilityOffer:
    """What the owning entity is willing to expose."""
    session_id: str
    allowed_read_points: List[str]
    allowed_write_points: List[str]
    max_access_level: AccessLevel
    # e.g. subset of CIM / topology the external entity can see
    model_subset_ref: Optional[str] = None


@dataclass
class NegotiationResult:
    approved: bool
    final_access_level: Optional[AccessLevel] = None
    agreed_read_points: List[str] = field(default_factory=list)
    agreed_write_points: List[str] = field(default_factory=list)
    reason: Optional[str] = None
    endpoint: Optional[EndpointDescriptor] = None


@dataclass
class EndpointDescriptor:
    """
    Technology‑neutral description of where to send / receive data.
    The concrete transport adapter interprets this.
    """
    endpoint_id: str
    read_topics: List[str]
    write_topics: List[str]
    transport_type: str             # e.g. 'kafka', 'mqtt', 'rest', 'internal-bus'
    transport_config: Dict[str, Any]


@dataclass
class ApprovalResult:
    approved: bool
    session_id: str
    endpoint: Optional[EndpointDescriptor] = None
    reason: Optional[str] = None


@dataclass
class SetpointCommand:
    """
    Command arriving from an external entity via the portal.
    May be abstract (e.g. PCC Q) or physical (device mRID, etc.).
    """
    session_id: str
    source_entity_id: str
    target_point_id: str      # abstract or physical
    value: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Measurement:
    point_id: str
    value: float
    timestamp: float
    metadata: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Pluggable interfaces (technology independent)
# ---------------------------------------------------------------------------

class AbstractSetpointMapper(ABC):
    """
    Maps between abstract setpoints (e.g. PCC Q) and physical control points.
    This corresponds to the 'Abstract Setpoint Mapping Resolver'.
    """
    @abstractmethod
    def to_physical(self, session_id: str, abstract_point_id: str) -> List[str]:
        """Return a list of physical point IDs that implement this abstract point."""
        raise NotImplementedError

    @abstractmethod
    def to_abstract(self, session_id: str, physical_point_id: str) -> List[str]:
        """Optional: reverse mapping from physical to abstract."""
        raise NotImplementedError


class DeconflictionService(ABC):
    """
    Deconflicts setpoint commands before they are sent to the field /
    distribution system message bus.
    """
    @abstractmethod
    def deconflict(self, commands: List[SetpointCommand]) -> List[SetpointCommand]:
        """
        Returns the subset / modified list of commands that are safe to apply.
        Implementations may call centralized or distributed agents.
        """
        raise NotImplementedError


class EndpointTransport(ABC):
    """
    Abstract transport adapter for the endpoint message bus.
    One implementation could be Kafka, another could be a local in‑process bus,
    another a REST push/poll model, etc.
    """
    @abstractmethod
    def publish_setpoints(self, endpoint: EndpointDescriptor,
                          commands: List[SetpointCommand]) -> None:
        raise NotImplementedError

    @abstractmethod
    def subscribe_measurements(self, endpoint: EndpointDescriptor,
                               callback: "MeasurementCallback") -> None:
        """
        Start streaming measurements from the bus to the callback.
        How this is implemented is up to the concrete transport.
        """
        raise NotImplementedError


class MeasurementCallback(Protocol):
    def __call__(self, m: Measurement) -> None: ...


# ---------------------------------------------------------------------------
# Entity Portal Coordinator
#  - Registration
#  - Negotiation
#  - Approval (creates endpoint)
# ---------------------------------------------------------------------------

class PortalCoordinator:
    """
    Implements the registration → negotiation → approval pipeline.
    Stateless/low‑state coordinator; persistent storage can be added behind it.
    """

    def __init__(self):
        # Very simple in‑memory state; replace with DB in real system.
        self._sessions: Dict[str, Dict[str, Any]] = {}

    # ---------------- Registration ----------------

    def register(self, req: RegistrationRequest) -> RegistrationResult:
        """
        Validate relationship and create a portal 'session'.
        Relationship/credential checks can be delegated to another service.
        """
        # In a real implementation these checks would be more complex.
        if not self._validate_relationship(req):
            return RegistrationResult(
                approved=False,
                reason="Relationship validation failed."
            )

        session_id = str(uuid.uuid4())
        self._sessions[session_id] = {
            "requesting": req.requesting_entity,
            "owning": req.owning_entity,
            "relationship_type": req.relationship_type,
            "registration": req,
            "negotiation": None,
            "approval": None,
        }

        log.info("Created session %s for %s → %s",
                 session_id, req.requesting_entity.entity_id,
                 req.owning_entity.entity_id)

        return RegistrationResult(
            approved=True,
            session_id=session_id
        )

    def _validate_relationship(self, req: RegistrationRequest) -> bool:
        """
        Placeholder for policy engine / contract check / certificate check.
        """
        # Example: require a pre‑approved flag in metadata
        approved = req.credentials.get("pre_approved", False)
        log.debug("Relationship validation for %s: %s",
                  req.requesting_entity.entity_id, approved)
        return bool(approved)

    # ---------------- Negotiation ----------------

    def negotiate(self,
                  capability_request: CapabilityRequest,
                  capability_offer: CapabilityOffer) -> NegotiationResult:
        """
        Implements the negotiation handshake:

        - The external entity describes what it wants.
        - The owning entity describes what it can offer.
        - Coordinator computes the intersection and effective access level.
        """
        session_id = capability_request.session_id
        if session_id not in self._sessions:
            return NegotiationResult(
                approved=False,
                reason="Unknown session_id"
            )

        # Compute intersection of capabilities
        allowed_read = sorted(
            set(capability_request.requested_read_points)
            & set(capability_offer.allowed_read_points)
        )
        allowed_write = sorted(
            set(capability_request.requested_write_points)
            & set(capability_offer.allowed_write_points)
        )

        if not allowed_read and not allowed_write:
            return NegotiationResult(
                approved=False,
                reason="No overlapping capabilities."
            )

        # Effective access level: min(requested, offered)
        effective_level = min(
            capability_request.desired_access_level,
            capability_offer.max_access_level,
            key=lambda l: l.value,
        )

        result = NegotiationResult(
            approved=True,
            final_access_level=effective_level,
            agreed_read_points=allowed_read,
            agreed_write_points=allowed_write,
        )
        self._sessions[session_id]["negotiation"] = result
        log.info("Negotiation for session %s approved with access %s",
                 session_id, effective_level.name)
        return result

    # ---------------- Approval ----------------

    def approve(self, session_id: str,
                transport_type: str,
                transport_config_factory: callable) -> ApprovalResult:
        """
        Final approval step: creates a technology‑neutral endpoint descriptor.

        `transport_config_factory` is a function that, given session state,
        returns a dict with transport‑specific configuration
        (topics, URLs, credentials, etc.).
        """
        session = self._sessions.get(session_id)
        if not session or not session.get("negotiation"):
            return ApprovalResult(
                approved=False,
                session_id=session_id,
                reason="Session not found or negotiation not completed."
            )

        negotiation: NegotiationResult = session["negotiation"]
        if not negotiation.approved:
            return ApprovalResult(
                approved=False,
                session_id=session_id,
                reason="Negotiation not approved."
            )

        cfg = transport_config_factory(session_id, negotiation)
        endpoint = EndpointDescriptor(
            endpoint_id=str(uuid.uuid4()),
            read_topics=cfg.get("read_topics", []),
            write_topics=cfg.get("write_topics", []),
            transport_type=transport_type,
            transport_config=cfg,
        )

        session["approval"] = endpoint
        log.info("Endpoint %s created for session %s", endpoint.endpoint_id, session_id)
        # Attach approval outcome to the negotiation result for convenience
        negotiation = session.get("negotiation")
        if negotiation:
            negotiation.approved = True
            negotiation.endpoint = endpoint
        return ApprovalResult(
            approved=True,
            session_id=session_id,
            endpoint=endpoint,
        )


# ---------------------------------------------------------------------------
# Entity Portal Agent
#  - Uses mapper, deconfliction service and transport
#  - Exposes a clean API to the external entity
# ---------------------------------------------------------------------------

class EntityPortalAgent:
    """
    Represents the per‑external‑entity portal agent that:

    - Receives abstract or physical setpoints from the external entity.
    - Uses AbstractSetpointMapper to map abstract → physical.
    - Forwards all candidate commands to the DeconflictionService.
    - Publishes the resulting physical commands to the endpoint message bus.
    - Subscribes to measurement topics and returns filtered state to the
      external entity (e.g., via a separate API or callback).
    """

    def __init__(self,
                 coordinator: PortalCoordinator,
                 mapper: AbstractSetpointMapper,
                 deconflicter: DeconflictionService,
                 transport: EndpointTransport):
        self._coord = coordinator
        self._mapper = mapper
        self._deconflicter = deconflicter
        self._transport = transport

    # ------- Endpoint access: sending setpoints --------

    def send_setpoint(self, cmd: SetpointCommand) -> None:
        """
        Entry point for an external entity's command.

        This method:
          1. Resolves abstract points to physical points where necessary.
          2. Calls the deconfliction service.
          3. Publishes resulting commands to the endpoint message bus.
        """
        session_state = self._coord._sessions.get(cmd.session_id)
        if not session_state or not session_state.get("approval"):
            raise RuntimeError("Session not approved or unknown.")

        endpoint: EndpointDescriptor = session_state["approval"]

        # Step 1: map abstract → physical if needed
        physical_cmds: List[SetpointCommand] = self._expand_to_physical(cmd)

        # Step 2: deconflict
        safe_cmds = self._deconflicter.deconflict(physical_cmds)

        # Step 3: publish to endpoint bus
        self._transport.publish_setpoints(endpoint, safe_cmds)

    def _expand_to_physical(self, cmd: SetpointCommand) -> List[SetpointCommand]:
        """
        Use AbstractSetpointMapper if the target point is abstract.
        Simplest heuristic here: if mapper returns something, treat as abstract.
        """
        physical_points = self._mapper.to_physical(cmd.session_id, cmd.target_point_id)

        if not physical_points:
            # Treat as already physical
            return [cmd]

        cmds: List[SetpointCommand] = []
        for p in physical_points:
            c = SetpointCommand(
                session_id=cmd.session_id,
                source_entity_id=cmd.source_entity_id,
                target_point_id=p,
                value=cmd.value,
                metadata=dict(cmd.metadata),
            )
            cmds.append(c)

        return cmds

    # ------- Endpoint access: receiving measurements --------

    def start_measurement_stream(self,
                                 session_id: str,
                                 callback: MeasurementCallback) -> None:
        """
        Subscribe to allowed measurement topics for this session.
        The external entity would receive these measurements via a separate
        API surface (REST, websocket, etc.) built on top of this callback.
        """
        session_state = self._coord._sessions.get(session_id)
        if not session_state or not session_state.get("approval"):
            raise RuntimeError("Session not approved or unknown.")

        endpoint: EndpointDescriptor = session_state["approval"]
        self._transport.subscribe_measurements(endpoint, callback)


# ---------------------------------------------------------------------------
# Example minimal implementations (placeholders)
# ---------------------------------------------------------------------------

class InMemorySetpointMapper(AbstractSetpointMapper):
    """
    Very simple implementation: mapping tables are stored per session.
    In a real system this would likely be generated from topology + CIM.
    """

    def __init__(self):
        # session_id -> abstract_id -> [physical_ids]
        self._mapping: Dict[str, Dict[str, List[str]]] = {}

    def add_mapping(self, session_id: str,
                    abstract_id: str, physical_ids: List[str]) -> None:
        self._mapping.setdefault(session_id, {})[abstract_id] = physical_ids

    def to_physical(self, session_id: str, abstract_point_id: str) -> List[str]:
        return self._mapping.get(session_id, {}).get(abstract_point_id, [])

    def to_abstract(self, session_id: str, physical_point_id: str) -> List[str]:
        # Simple reverse lookup
        res = []
        for abs_id, phys_list in self._mapping.get(session_id, {}).items():
            if physical_point_id in phys_list:
                res.append(abs_id)
        return res


class SimpleDeconflictionService(DeconflictionService):
    """
    Example deconfliction: keeps last command per point_id and drops duplicates.
    Real logic would use priorities, local vs centralized, etc.
    """

    def deconflict(self, commands: List[SetpointCommand]) -> List[SetpointCommand]:
        latest_by_point: Dict[str, SetpointCommand] = {}
        for c in commands:
            latest_by_point[c.target_point_id] = c
        return list(latest_by_point.values())


class LoggingTransport(EndpointTransport):
    """
    'Transport' implementation that just logs instead of sending to a real bus.
    Replace with Kafka/MQTT/etc. implementations.
    """

    def publish_setpoints(self, endpoint: EndpointDescriptor,
                          commands: List[SetpointCommand]) -> None:
        for c in commands:
            log.info(
                "[Endpoint %s] Publish setpoint: point=%s value=%s metadata=%s",
                endpoint.endpoint_id, c.target_point_id, c.value, c.metadata
            )

    def subscribe_measurements(self, endpoint: EndpointDescriptor,
                               callback: MeasurementCallback) -> None:
        log.info("[Endpoint %s] Subscribing to measurements on %s",
                 endpoint.endpoint_id, endpoint.read_topics)
        # In a real implementation, subscribe to bus and call callback(m)
        # when new measurements arrive.
        # Here we just log that subscription has been set up.


# ---------------------------------------------------------------------------
# Example assembly / usage
# ---------------------------------------------------------------------------

def example_usage():
    logging.basicConfig(level=logging.INFO)

    # Create core services
    coordinator = PortalCoordinator()
    mapper = InMemorySetpointMapper()
    deconflicter = SimpleDeconflictionService()
    transport = LoggingTransport()
    portal_agent = EntityPortalAgent(coordinator, mapper, deconflicter, transport)

    # Entities
    dso = EntityInfo(entity_id="DSO-1", name="Distribution System Operator")
    aggregator = EntityInfo(entity_id="AGG-1", name="DER Aggregator")

    # 1) Registration
    reg_req = RegistrationRequest(
        requesting_entity=aggregator,
        owning_entity=dso,
        relationship_type="aggregator-dso",
        credentials={"pre_approved": True},
    )
    reg_result = coordinator.register(reg_req)
    assert reg_result.approved
    session_id = reg_result.session_id

    # 2) Negotiation (capability request and offer)
    cap_req = CapabilityRequest(
        session_id=session_id,
        requested_read_points=["PCC_V", "PCC_Q"],
        requested_write_points=["PCC_Q"],
        desired_access_level=AccessLevel.LOW,
    )
    cap_offer = CapabilityOffer(
        session_id=session_id,
        allowed_read_points=["PCC_V", "PCC_Q"],
        allowed_write_points=["PCC_Q"],
        max_access_level=AccessLevel.PARTICIPANT,
    )
    neg_result = coordinator.negotiate(cap_req, cap_offer)
    assert neg_result.approved

    # Mapping PCC_Q (abstract) to physical control points
    mapper.add_mapping(session_id, "PCC_Q", ["CAP_BANK_1_Q", "CAP_BANK_2_Q"])

    # 3) Approval (create endpoint)
    def example_transport_cfg(session_id: str, neg: NegotiationResult) -> Dict[str, Any]:
        return {
            "read_topics": [f"{session_id}.measurements"],
            "write_topics": [f"{session_id}.setpoints"],
            "bootstrap_servers": "localhost:9092",  # for a Kafka implementation
        }

    approval = coordinator.approve(
        session_id=session_id,
        transport_type="logging",   # or 'kafka', 'mqtt', etc.
        transport_config_factory=example_transport_cfg,
    )
    assert approval.approved

    # 4) External entity sends a setpoint (abstract PCC_Q)
    cmd = SetpointCommand(
        session_id=session_id,
        source_entity_id=aggregator.entity_id,
        target_point_id="PCC_Q",  # abstract
        value=0.5,
    )
    portal_agent.send_setpoint(cmd)

    # 5) Subscribe to measurements (for illustration)
    portal_agent.start_measurement_stream(
        session_id=session_id,
        callback=lambda m: log.info("Received measurement: %s", m),
    )


if __name__ == "__main__":
    example_usage()