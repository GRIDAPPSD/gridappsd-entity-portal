"""Entry point for the EntityPortalAgent.

Loads configuration from environment variables and bus_config.yml,
initializes the agent (which connects to the field bus and loads
the feeder topology), and starts the FastAPI server.
"""
import argparse
import json
import logging
import os
import time
from pathlib import Path

from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition
from entity_portal.portal.gridappsd_portal.portal import EntityPortalCoordAgent
from entity_portal.portal.gridappsd_portal.switch_area_portal import SwitchAreaPortalAgent
from gridappsd_field_bus.field_interface.context_managers.utils import get_message_bus_definition

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
_log = logging.getLogger(__name__)


#os.environ["GRIDAPPSD_ADDRESS"] = 'host.docker.internal'
os.environ["GRIDAPPSD_ADDRESS"] = 'localhost'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'
os.environ['CIMG_CIM_PROFILE'] = 'cimhub_2023'
#os.environ['CIMG_URL'] = 'http://host.docker.internal:8889/bigdata/namespace/kb/sparql'
#os.environ['CIMG_URL'] = 'http://blazegraph:8080/bigdata/namespace/kb/sparql'
os.environ['CIMG_URL'] = 'http://localhost:8889/bigdata/namespace/kb/sparql'
os.environ['CIMG_IEC61970_301'] = '8'
os.environ['TOPO_FILE'] = 'ieee123_topo.json'
os.environ["CIMG_HOST"] = 'gridappsd'


def main(simulation_id: str):


    
    # --- Configuration from environment ---
    entity_id = os.environ.get("ENTITY_ID", "AGG")
    feeder_mrid = "c1c3e687-6ffd-c753-582b-632a27e28507"

    # Optional: load topology dict from file for dev/testing
    topo_file = os.environ.get("TOPO_FILE", "")
    feeder_dict = None
    '''if topo_file and Path(topo_file).exists():
        _log.info("Loading topology from file: %s", topo_file)
        with open(topo_file) as f:
            topo = json.load(f)
        # Extract FeederArea dict from topology message format
        if "DistributionArea" in topo:
            substation_areas = topo["DistributionArea"].get("Substations", [])
            feeder_areas = substation_areas[0]["NormalEnergizedFeeder"]
            if feeder_areas:
                feeder_dict = feeder_areas[0]["FeederArea"]
                if not feeder_mrid:
                    feeder_mrid = substation_areas[0]["NormalEnergizedFeeder"][0].get("@id","dev-feeder").upper()
        elif "data" in topo:
            feeder_dict = topo["data"]
        else:
            feeder_dict = topo'''

    if not feeder_mrid:
        raise ValueError("FEEDER_MRID must be set (or loaded from TOPO_FILE)")

    print(f"Starting EntityPortalAgent with entity_id={entity_id}, feeder_mrid={feeder_mrid}")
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

    
    agent_config = {
        "app_id": f"portal_{entity_id}",
        "description": f"External entity coordinating portal agent",
        "entity_id": entity_id
    }

    _log.info("Starting EntityPortalAgent: entity=%s, feeder=%s", entity_id, feeder_mrid)

    # --- Initialize agent ---
    agent = EntityPortalCoordAgent(
        upstream_message_bus_def=bus_def,
        downstream_message_bus_def=bus_def,
        agent_config=agent_config,
        feeder_dict=feeder_dict,
        simulation_id=simulation_id
    )

    #print(agent.feeder_area.graph)

    '''for switch_area in agent.agent_area_dict["SwitchAreas"]:
        #print(str(switch_area["@id"]))
        switch_area_message_bus_def = get_message_bus_definition(str(switch_area["@id"]))
        print("Creating switch area portal agent " + str(switch_area["@id"]))
        
        agent_config["app_id"] = f"portal_{entity_id}_{switch_area['@id']}"
        agent_config["description"] = "External entity switch area portal agent"
        
        SwitchAreaPortalAgent(
            bus_def,
            switch_area_message_bus_def,
            agent_config,
            switch_area_dict=switch_area,
            simulation_id=simulation_id
        )'''

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _log.info("Shutting down portal agent")
        agent.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("simulation_id",
                        help="Simulation id to use for topics on the message bus.",
                        default=None)
    opts = parser.parse_args()
    main(opts.simulation_id)
