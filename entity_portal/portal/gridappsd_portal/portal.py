"""EntityPortalAgent — a DistributedAgent that exposes an ABAC-protected data portal.

Extends FeederAgent from gridappsd_field_bus to:
- Receive feeder topology from the field bus context manager
- Hold an in-memory cimgraph DistributedArea scoped to one feeder
- Expose a FastAPI HTTP endpoint for external GraphQL queries
- Authorize queries via an OPA sidecar
- Resolve data via direct getattr on cimgraph dataclasses
"""

import importlib
import json
import logging
import os
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Tuple


from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition
import gridappsd_field_bus.field_interface.agents.agents as agents_mod
from gridappsd import topics as t

from cimgraph import utils
from cimgraph.databases.blazegraph import BlazegraphConnection
from cimgraph.databases.gridappsd import GridappsdConnection
import cimgraph.data_profile.cimhub_2023 as cim
from cimgraph.models import FeederModel, DistributedArea
from uuid import UUID



from entity_portal.portal.portal_interface import EntityPortalInterface
from entity_portal.core import (RegistrationRequest, RegistrationResult, 
                                NegotiationResponse, NegotiationRequest, 
                                AccessLevel, Transaction, EndpointDescriptor, SessionContext,
                                NegotiationStep)
import entity_portal.core.topics as entity_topics
from gridappsd import GridAPPSD

import secrets

from .resolver import resolve_class, resolve_related



_log = logging.getLogger(__name__)


cim_profile = "cimhub_2023"
agents_mod.set_cim_profile(cim_profile=cim_profile, iec61970_301=8)
cim = agents_mod.cim

class EntityPortalCoordAgent(EntityPortalInterface):
    """
    A DistributedAgent that exposes an ABAC-protected data portal
    for a specific entity's view of a feeder area.

    After __init__, self.feeder_area contains the in-memory cimgraph
    DistributedArea built from the topology message received via the
    field bus context manager.
    """

    def __init__(
        self,
        upstream_message_bus_def: MessageBusDefinition,
        downstream_message_bus_def: MessageBusDefinition,
        agent_config: dict[str, Any],
        feeder_dict: dict[str, Any] | None = None,
        simulation_id: str | None = None,
    ):
        super().__init__(
            upstream_message_bus_def,
            downstream_message_bus_def,
            agent_config,
            feeder_dict,
            simulation_id,
        )

        self.session_info: dict[str, SessionContext] = {}
        cim_profile = os.environ.get("CIMG_CIM_PROFILE", "cimhub_2023")
        self.cim = importlib.import_module(f"cimgraph.data_profile.{cim_profile}")

        #TODO: User different ports for protal connection 
        self.gapps = GridAPPSD()
        self.subscribe_to_portal_requests()
        self.subscribe_to_portal_message()
        

        _log.info(
            "EntityPortalCoordAgent initialized: entity=%s, feeder=%s",
            self.entity_id,
            downstream_message_bus_def.id
            )

    def subscribe_to_portal_message(self):
        self.gapps.subscribe(f"goss.gridappsd.portal.{self.entity_id}", self.on_portal_message)

    def subscribe_to_portal_requests(self):
        self.gapps.subscribe("goss.gridappsd.portal.register", self.on_portal_request)
        self.gapps.subscribe("goss.gridappsd.portal.negotiate", self.on_portal_request)
        self.gapps.subscribe("goss.gridappsd.portal.query", self.on_portal_request)

    def on_portal_message(self, headers, message):
        #print("Received portal message: headers=%s, message=%s", headers, message)
        print(f"Sending message on topic goss.gridappsd.app.{self.entity_id}")
        destination = f"goss.gridappsd.app.{self.entity_id}"
        self.gapps.send(destination, message)

        
    def on_portal_request(self, headers, message):
        #TODO: validate entity relationship
        print("Received portal request: headers=%s, message=%s", headers, message)
        response = RegistrationResult(status='REJECTED', session_id=None)
        if headers.get("destination") == "/queue/goss.gridappsd.portal.register":
            response = self.register(message)
        if headers.get("destination") == "/queue/goss.gridappsd.portal.negotiate":
            response = self.negotiate(message)
        #TODO: Uncomment when each switch area agent are connected to different port
        #if headers.get("destination") == "/queue/goss.gridappsd.portal.query":
        #    response = self.query(message["session_id"])
        
        destination = headers["reply-to"]
        print("Sending portal response to %s: %s", destination, response)
        import dataclasses
        if dataclasses.is_dataclass(response):
            self.gapps.send(destination, json.dumps(asdict(response)))
        else:
            self.gapps.send(destination, json.dumps(response))

    def register(self, request: RegistrationRequest) -> RegistrationResult:
        _log.info("Registration request received: %s", request)
        # TODO: Validate requesting entity by checking if sharing_agreement exists 
        # between local and requesting entity.
        entity_id  = request["requesting_entity"]["entity_id"]
        session_id = secrets.token_hex(16) 

        agreement = self.get_sharing_agreement(entity_id)

        if agreement == None:
            result = RegistrationResult(status='REJECTED', session_id=session_id, reason = "Sharing Agreement Not Found!")
        else:  
            result = RegistrationResult(status='APPROVED', session_id=session_id)
        
        self.session_info[session_id] = SessionContext(
            session_id=session_id,
            entity_info=request["requesting_entity"]
        )
        return result

    def get_sharing_agreement(self, entity_id: str) -> dict[str, Any]:
        """
        Get sharing_agreement between local and external entity 
        """
        path = Path("entity_portal/data/sharing_agreement.json")
        with path.open("r", encoding="utf-8") as f:
            agreement = json.load(f)
            external_entity = agreement.get("sharing_agreement", {}).get("external_entity", {})
            if external_entity == entity_id:
                return agreement
            else:
                return None



    def check_transactions(
        self,
        requested_transactions: List[Transaction],
        allowed_transactions: List[Transaction],
    ) -> Tuple[List[Transaction], List[Transaction]]:
        """
        Returns (included, not_included).

        Rule:
        - Match by object_class.
        - If allowed.fields == [] then all requested fields are allowed (for that object_class).
        Otherwise requested.fields must be a subset of allowed.fields.
        - Same rule for measurements.
        """
        # Merge allowed entries by object_class
        allowed_by_class: Dict[str, Dict[str, set]] = {}
        
        for transaction in allowed_transactions:
            entry = allowed_by_class.setdefault(
                transaction.object_class, {"fields": set(), "measurements": set(), "fields_all": False, "meas_all": False}
            )
            if transaction.fields == []:
                entry["fields_all"] = True
            else:
                entry["fields"].update(transaction.fields)

            if transaction.measurements == []:
                entry["meas_all"] = True
            else:
                entry["measurements"].update(transaction.measurements)

        included: List[Transaction] = []
        not_included: List[Transaction] = []

        for r in requested_transactions:
            a = allowed_by_class.get(r.object_class)
            if not a:
                not_included.append(r)
                continue

            fields_ok = a["fields_all"] or set(r.fields).issubset(a["fields"])
            meas_ok = a["meas_all"] or set(r.measurements).issubset(a["measurements"])

            (included if (fields_ok and meas_ok) else not_included).append(r)

        return included, not_included


    def negotiate(self, request: NegotiationRequest) -> NegotiationResponse:
        _log.info("Negotiation request received: session_id=%s, request=%s", request["session_id"], request)

        session_id = request["session_id"]
        
        session_context = self.session_info[session_id]
        sa = self.get_sharing_agreement(session_context.entity_info["entity_id"])
        allowed = sa.get("sharing_agreement", {}).get("allowed_transactions", {})

        allowed_read_dict = (allowed.get("READ") or {}).get("transactions", [])
        allowed_read: List[Transaction] = [Transaction(**data) for data in allowed_read_dict]
        allowed_write_dict = (allowed.get("WRITE") or {}).get("transactions", [])
        allowed_write: List[Transaction] = [Transaction(**data) for data in allowed_write_dict]

        requested_read_access_dict = request["requested_read_access"]
        requested_read: List[Transaction] = [Transaction(**data) for data in requested_read_access_dict]
        requested_write_access_dict = request["requested_write_access"]
        requested_write: List[Transaction] = [Transaction(**data) for data in requested_write_access_dict]

        read_included, read_not_included = self.check_transactions(
            requested_read, allowed_read
        )
        write_included, write_not_included = self.check_transactions(
            requested_write, allowed_write
        )

        approved = (len(read_not_included) == 0) and (len(write_not_included) == 0)
        if approved:
            status = "APPROVED"
        elif read_included or  write_included:
            status = "IN_PROGRESS"
        else:
            status = "REJECTED"

        
        not_included = []
        if read_not_included:
            not_included.extend(read_not_included)
        if write_not_included:
            not_included.extend(write_not_included)

        response = NegotiationResponse(
            session_id=request["session_id"],
            status=status,
            negotiation_read_access = read_included,
            negotiation_write_access = write_included,
            not_included = not_included
        )

        if status == "APPROVED":
            response.endpoint = self.get_endpoint(request["session_id"])

        # Update session context with this negotiation step
        session: SessionContext = self.session_info[request["session_id"]]
        
        session.negotiation_history.append(
                NegotiationStep(
                step_index=len(session.negotiation_history) + 1,
                negotiation_request = request,
                negotiation_response = response))
        session.allowed_read_access = read_included
        session.allowed_write_access = write_included
        session.allowed_access_level = request["desired_access_level"] if approved else AccessLevel.NONE
        session.endpoint = response.endpoint if approved else None
        session.status = status if approved else None

        if status == "APPROVED":
            self.send_session_context_to_local_agent(session)

        return response

    def send_session_context_to_local_agent(self, session: SessionContext):
        local_agent_id = f"portal_{self.entity_id}_{session.endpoint.area_id}"
        topic = t.field_message_bus_agent_topic(self.downstream_message_bus.id, local_agent_id)
        print("Sending to session info to local agent at:"+ topic)
        self.downstream_message_bus.send(topic, json.dumps(asdict(session)))



    def get_endpoint(self, session_id: str) -> EndpointDescriptor:
        
        database = BlazegraphConnection()
        #database = GridappsdConnection()
        feeder = cim.Feeder(mRID=self.downstream_message_bus.id)
        network = FeederModel(connection=database, container=feeder, distributed=True)
        utils.get_all_data(network)

        session_context = self.session_info[session_id]
        entity_id = session_context.entity_info["entity_id"]
        sharing_agreement = self.get_sharing_agreement(entity_id)["sharing_agreement"]
        pcc = sharing_agreement["pcc"]

        downstream_message_bus_id = None

        for obj in pcc:
            pcc_object_class = obj.get("object_class")
            pcc_object_mRID = obj.get("mRID")
            if pcc_object_class == cim.ConnectivityNode.__name__:
                conn_node = network.graph[cim.ConnectivityNode][UUID(pcc_object_mRID)]
                for terminal in conn_node.Terminals:
                    sub_sch_area = terminal.ConductingEquipment.SubSchedulingArea
                    if isinstance(sub_sch_area, cim.SwitchArea):
                        downstream_message_bus_id = sub_sch_area.mRID
                        break
                    break
            break
        
        response = EndpointDescriptor(
                area_id = downstream_message_bus_id,
                transport_type="STOMP",
                connection_config={
                    "host": os.getenv("GRIDAPPSD_ADDRESS", "host.docker.internal"),
                    "port": os.getenv("GRIDAPPSD_PORT", "61613"),
                    "username": os.getenv("GRIDAPPSD_USER", "system"),
                    "password": os.getenv("GRIDAPPSD_PASSWORD", "manager"),
                    "measurement_topic": entity_topics.portal_endpoint_measurement_queue(downstream_message_bus_id,session_id),
                    "setpoint_topic": entity_topics.portal_endpoint_setpoint_queue(downstream_message_bus_id,session_id),
                    "request_topic": entity_topics.portal_endpoint_request_queue(downstream_message_bus_id,session_id)
                }
        )

        return response

    def query(self, session_id: str):
        response = []
        session = self.session_info[session_id]
        if session.status != "APPROVED":
            response.append(f"Session {session_id} is not approved for data access")
        for transaction in session.allowed_read_access:
            result = resolve_class(
                graph=self.feeder_area.graph,
                cim_module=self.cim,
                cim_class_name=transaction.object_class,
                fields=transaction.fields,
            )
            response.append(result)
        return response


    def get_session_info(self, session_id: str) -> SessionContext:
        return self.session_info[session_id]

    def on_request(self, message_bus, headers: dict[str, Any], message):
        _log.debug("Request received: %s", headers.get("destination", ""))

    def on_measurement(self, headers: dict[str, Any], message) -> None:
        _log.debug("Measurement received: %s", headers.get("destination", ""))

    def on_upstream_message(self, headers: dict[str, Any], message) -> None:
        _log.debug("Upstream message: %s", headers.get("destination", ""))

    def on_downstream_message(self, headers: dict[str, Any], message) -> None:
        _log.debug("Downstream message: %s", headers.get("destination", ""))


