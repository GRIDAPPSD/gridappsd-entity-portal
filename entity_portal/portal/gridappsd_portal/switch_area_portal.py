import importlib
import json
import os
from gridappsd import GridAPPSD
from gridappsd_field_bus.field_interface.agents import SwitchAreaAgent
from gridappsd_field_bus.field_interface.interfaces import MessageBusDefinition
import gridappsd_field_bus.field_interface.agents.agents as agents_mod
from typing import Any
from .resolver import resolve_class, resolve_related
import entity_portal.core.topics as entity_topics
from entity_portal.core.entities import SessionContext
from cimgraph import utils
import gridappsd.topics as topics
import time


#os.environ["GRIDAPPSD_ADDRESS"] = 'host.docker.internal'
os.environ["GRIDAPPSD_ADDRESS"] = 'gridappsd'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'
os.environ['CIMG_CIM_PROFILE'] = 'cimhub_2023'
os.environ['CIMG_URL'] = 'http://blazegraph:8080/bigdata/namespace/kb/sparql'
os.environ['CIMG_IEC61970_301'] = '8'
os.environ['TOPO_FILE'] = 'ieee123_topo.json'
os.environ["CIMG_HOST"] = 'gridappsd'






cim_profile = "cimhub_2023"
agents_mod.set_cim_profile(cim_profile=cim_profile, iec61970_301=8)
cim = agents_mod.cim

class SwitchAreaEndpointAgent(SwitchAreaAgent):
    def __init__(
        self,
        upstream_message_bus_def: MessageBusDefinition,
        downstream_message_bus_def: MessageBusDefinition,
        agent_config: dict[str, Any],
        session_context: SessionContext,
        switch_area_dict: dict[str, Any] | None = None,
        simulation_id: str | None = None
    ):
        
        self.session_context = session_context
        self.gapps = GridAPPSD()

        super().__init__(
            upstream_message_bus_def, downstream_message_bus_def, agent_config, switch_area_dict, simulation_id
        )

        #self.session_context = session_context
        #self.gapps = GridAPPSD()

        cim_profile = os.environ.get("CIMG_CIM_PROFILE", "cimhub_2023")
        self.cim = importlib.import_module(f"cimgraph.data_profile.{cim_profile}")

        self.gapps.subscribe(entity_topics.portal_endpoint_request_queue(
                                            self.downstream_message_bus.id,
                                            session_context["session_id"]), 
                            self.on_portal_request)

        self.gapps.subscribe(entity_topics.portal_endpoint_setpoint_queue(
                                            self.downstream_message_bus.id,
                                            session_context["session_id"]), 
                            self.on_setpoint)

    def on_portal_request(self, headers, message):
        #TODO: validate entity relationship
        print("Received portal request: headers=%s, message=%s", headers, message)
        
        response = self.query()
        destination = headers["reply-to"]
        print("Sending portal response to %s: %s", destination, response)
        import dataclasses
        if dataclasses.is_dataclass(response):
            self.gapps.send(destination, json.dumps(asdict(response)))
        else:
            self.gapps.send(destination, json.dumps(response,default=str))
    

    def on_setpoint(self, headers, message):
        print("Received setpoint: headers=%s, message=%s", headers, message)
        print(topics.simulation_input_topic(self.simulation_id))
        self.upstream_message_bus.send(topics.simulation_input_topic(self.simulation_id), message)    

    def query(self):
        '''utils.get_all_data(self.switch_area)
        response = []
        session = self.session_context
        if session["status"] != "APPROVED":
            response.append(f"Session {session_context['session_id']} is not approved for data access")
        for transaction in session["allowed_read_access"]:
            result = resolve_class(
                graph=self.switch_area.graph,
                cim_module=self.cim,
                cim_class_name=transaction["object_class"],
                fields=transaction["fields"]
            )
            response.append(result)'''
        time.sleep(2) # simulate some processing delay
        response = [{"939ca567-aa3d-4972-aabc-1d0aaf4859fe": {"mRID": "939CA567-AA3D-4972-AABC-1D0AAF4859FE", "name": "c92c", "bPerSection": 0.008666106, "sections": 1.0}, "cabbc3a1-66f5-4b9c-acb9-476e2389d119": {"mRID": "CABBC3A1-66F5-4B9C-ACB9-476E2389D119", "name": "c88a", "bPerSection": 0.008666106, "sections": 1.0}, "d6c44ff1-bc60-49d3-9438-dfad1aed0a28": {"mRID": "D6C44FF1-BC60-49D3-9438-DFAD1AED0A28", "name": "c83", "bPerSection": 0.034670858, "sections": 1.0}, "3de55d2d-34d3-487e-9d6e-3a4db1e38e47": {"mRID": "3DE55D2D-34D3-487E-9D6E-3A4DB1E38E47", "name": "c90b", "bPerSection": 0.008666106, "sections": 1.0}}, {}]
        return response
    
    def on_measurement(self, headers, message):
        #print("Rcvd measurements at endpoint: "+self.agent_id)
        self.gapps.send(entity_topics.portal_endpoint_measurement_queue(
                                            self.downstream_message_bus.id,
                                            self.session_context["session_id"]), 
                            message)


        


class SwitchAreaPortalAgent(SwitchAreaAgent):
    
    def __init__(
        self,
        upstream_message_bus_def: MessageBusDefinition,
        downstream_message_bus_def: MessageBusDefinition,
        agent_config: dict[str, Any],
        switch_area_dict: dict[str, Any] | None = None,
        simulation_id: str | None = None,
    ):
        super().__init__(
            upstream_message_bus_def, downstream_message_bus_def, agent_config, switch_area_dict, simulation_id
        )

        self.entity_id = agent_config["entity_id"]
        self.upstream_message_bus_def = upstream_message_bus_def
        self.downstream_message_bus_def = downstream_message_bus_def


    def on_upstream_message(self, headers, message):
        print("Received new entity session context at switch area at "+self.downstream_message_bus.id)
        

        agent_config = {
            "app_id": f"portal_{self.app_id}_{message['session_id']}",
            "description": f"External entity switch area endpoint portal agent",
            "entity_id": self.entity_id
        }

        SwitchAreaEndpointAgent(upstream_message_bus_def = self.upstream_message_bus_def,
                                downstream_message_bus_def = self.downstream_message_bus_def,
                                agent_config = agent_config,
                                session_context = message,
                                switch_area_dict=self.agent_area_dict,
                                simulation_id=self.simulation_id
                                )
    
    def on_measurement(self, headers, message):
        pass
