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
from pathlib import Path
from typing import Any

from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition

from entity_portal.portal.portal_interface import EntityPortalInterface
from entity_portal.core import RegistrationRequest, RegistrationResult
from .api import create_app
from .models import AggregationConfig
from .opa_client import OPAClient

_log = logging.getLogger(__name__)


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
        portal_address: str,
        portal_port: int,
        upstream_message_bus_def: MessageBusDefinition,
        downstream_message_bus_def: MessageBusDefinition,
        agent_config: dict[str, Any],
        feeder_dict: dict[str, Any] | None = None,
        simulation_id: str | None = None,
    ):
        super().__init__(
            portal_address,
            portal_port,
            upstream_message_bus_def,
            downstream_message_bus_def,
            agent_config,
            feeder_dict,
            simulation_id,
        )
        # feeder_area.graph is now populated with this feeder's CIM objects
        # Load CIM profile module for resolver
        
        cim_profile = os.environ.get("CIMG_CIM_PROFILE", "cimhub_ufls")
        self.cim = importlib.import_module(f"cimgraph.data_profile.{cim_profile}")

        
        # FastAPI app
        self.app = create_app(self)

        _log.info(
            "EntityPortalAgent initialized: entity=%s, feeder=%s, api_port=%d",
            self.entity_id,
            downstream_message_bus_def.id,
            self.portal_pot,
        )

    def start_portal(self):
        """Start the FastAPI server in a background daemon thread."""
        def _run():
            uvicorn.run(self.app, host=self.portal_address, port=self.portal_pot, log_level="info")

        thread = threading.Thread(target=_run, daemon=True, name="portal-api")
        thread.start()
        _log.info("FastAPI server started on port %d", self.portal_pot)
        return thread


    def register(self, req: RegistrationRequest) -> RegistrationResult:
        result = RegistrationResult

    def on_request(self, message_bus, headers: dict[str, Any], message):
        _log.debug("Request received: %s", headers.get("destination", ""))

    def on_measurement(self, headers: dict[str, Any], message) -> None:
        _log.debug("Measurement received: %s", headers.get("destination", ""))

    def on_upstream_message(self, headers: dict[str, Any], message) -> None:
        _log.debug("Upstream message: %s", headers.get("destination", ""))

    def on_downstream_message(self, headers: dict[str, Any], message) -> None:
        _log.debug("Downstream message: %s", headers.get("destination", ""))


