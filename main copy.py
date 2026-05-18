"""Entry point for the EntityPortalAgent.

Loads configuration from environment variables and bus_config.yml,
initializes the agent (which connects to the field bus and loads
the feeder topology), and starts the FastAPI server.
"""

import json
import logging
import os
import time
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
_log = logging.getLogger(__name__)


def main():
    from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition

    from entity_portal.portal.gridappsd_fastapi_portal.portal import EntityPortalCoordAgent

    # --- Configuration from environment ---
    entity_id = os.environ.get("ENTITY_ID", "tso_a")
    api_port = int(os.environ.get("API_PORT", "8000"))
    opa_url = os.environ.get("OPA_URL", "http://localhost:8181")
    feeder_mrid = os.environ.get("FEEDER_MRID", "")
    schema_path = os.environ.get(
        "OPA_SCHEMA_PATH",
        str(Path(__file__).parent / "entity_portal" / "opa" / "schemas" / "cim.graphql"),
    )

    # Optional: load topology dict from file for dev/testing
    topo_file = os.environ.get("TOPO_FILE", "")
    feeder_dict = None
    if topo_file and Path(topo_file).exists():
        _log.info("Loading topology from file: %s", topo_file)
        with open(topo_file) as f:
            topo = json.load(f)
        # Extract FeederArea dict from topology message format
        if "DistributionArea" in topo:
            substation_areas = topo["DistributionArea"].get("Substations", [])
            feeder_areas = substation_areas[0]["NormalEnergizedFeeder"]
            if feeder_areas:
                feeder_dict = feeder_areas[0]
                if not feeder_mrid:
                    feeder_mrid = feeder_dict.get("mRID", "dev-feeder")
        elif "data" in topo:
            feeder_dict = topo["data"]
        else:
            feeder_dict = topo

    if not feeder_mrid:
        raise ValueError("FEEDER_MRID must be set (or loaded from TOPO_FILE)")

    # --- Message bus definitions ---
    # For Phase 1, upstream and downstream point to the same broker.
    # In production, upstream would be the OT bus, downstream the edge bus.
    bus_address = os.environ.get("GRIDAPPSD_ADDRESS", "localhost")
    bus_port = os.environ.get("GRIDAPPSD_PORT", "61613")
    bus_user = os.environ.get("GRIDAPPSD_USER", "system")
    bus_password = os.environ.get("GRIDAPPSD_PASSWORD", "manager")

    bus_def = MessageBusDefinition(
        id=feeder_mrid,
        connection_type="gridappsd_field_bus.field_interface.gridappsd_field_bus.GridAPPSDMessageBus",
        connection_args={
            "GRIDAPPSD_USER": bus_user,
            "GRIDAPPSD_PASSWORD": bus_password,
            "GRIDAPPSD_ADDRESS": bus_address,
            "GRIDAPPSD_USE_TOKEN_AUTH": True,
        },
    )

    os.environ["GRIDAPPSD_ADDRESS"] = bus_address
    os.environ["GRIDAPPSD_PORT"] = str(bus_port)
    os.environ["GRIDAPPSD_USER"] = bus_user
    os.environ["GRIDAPPSD_PASSWORD"] = bus_password
    os.environ['CIMG_CIM_PROFILE'] = 'cimhub_2023'
    os.environ['CIMG_URL'] = 'http://host.docker.internal:8889/bigdata/namespace/kb/sparql'
    os.environ['CIMG_IEC61970_301'] = '8'

    agent_config = {
        "app_id": f"portal_{entity_id}",
        "description": f"ABAC data portal for entity {entity_id}",
        "entity_id": entity_id,
        "api_port": api_port,
        "opa_url": opa_url,
        "schema_path": schema_path,
    }

    _log.info("Starting EntityPortalAgent: entity=%s, feeder=%s", entity_id, feeder_mrid)

    # --- Initialize agent ---
    agent = EntityPortalCoordAgent(
        portal_address="0.0.0.0",
        portal_port=api_port,
        upstream_message_bus_def=bus_def,
        downstream_message_bus_def=bus_def,
        agent_config=agent_config,
        feeder_dict=feeder_dict
    )

    ## --- Start FastAPI in background thread ---
    #api_thread = agent.start_portal()

    _log.info("Portal running. API at http://0.0.0.0:%d", api_port)

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _log.info("Shutting down portal agent")
        agent.opa_client.close()
        agent.disconnect()


if __name__ == "__main__":
    main()
