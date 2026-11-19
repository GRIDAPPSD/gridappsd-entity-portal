# ---------------------------------------------------------------------------
# PortalCoordinator interface
# ---------------------------------------------------------------------------
from __future__ import annotations
from abc import abstractmethod
from typing import Dict, Any, Optional

import importlib
import os

from gridappsd_field_bus.field_interface.agents import FeederAgent
from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition

from entity_portal.core import (
    NegotiationRequest, NegotiationResponse,
    ApprovalResult, RegistrationRequest, RegistrationResult)

    

class EntityPortalInterface(FeederAgent):
    """
    Technology‑neutral interface for the Entity Portal Coordinator.
    """

    def __init__(
        self,
        upstream_message_bus_def: MessageBusDefinition,
        downstream_message_bus_def: MessageBusDefinition,
        agent_config: dict[str, Any],
        feeder_dict: dict[str, Any] | None = None,
        simulation_id: str | None = None
    ):
        '''super().__init__(
            upstream_message_bus_def,
            downstream_message_bus_def,
            agent_config,
            feeder_dict,
            simulation_id
        )'''
        self.entity_id: str = agent_config["entity_id"]
        

    
    # --- Registration ---

    @abstractmethod
    def register(self, req: RegistrationRequest) -> RegistrationResult:
        raise NotImplementedError

    # --- Negotiation (multi‑step) ---

    @abstractmethod
    def negotiate(
        self,
        request: Negotiation = None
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

    # --- Optional lifecycle helpers ---

    @abstractmethod
    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        raise NotImplementedError

    @abstractmethod
    def close_session(self, session_id: str) -> None:
        raise NotImplementedError