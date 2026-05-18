import json
import os
import uuid
from dataclasses import asdict
from datetime import datetime
from gridappsd import GridAPPSD
from entity_portal.core import RegistrationRequest, RegistrationResult,EntityInfo, NegotiationRequest, AccessLevel, Transaction

os.environ["GRIDAPPSD_ADDRESS"] = 'host.docker.internal'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'
gapps = GridAPPSD()

def send_registration_request():
    """
    Send a registration request to the portal queue.
    Returns the session_id from the response.
    """
    
    # Registration
    entity_info = EntityInfo(
        entity_id="DERA_External",
        type="DERA"
    )
    registration_request = RegistrationRequest(requesting_entity=entity_info)
        
    print(f"Sending registration request: {registration_request}")
    
    '''response = gapps.get_response(
        "goss.gridappsd.portal.register",
        json.dumps(asdict(registration_request))
    )
    session_id = response.get("session_id")
    
    print(f"Received registration response: {(response)}")
    return session_id'''


def send_negotiation_request(session_id):
    """
    Send a negotiation request to the portal queue using session_id from registration.
    """
    negotiation_request = NegotiationRequest(
        session_id=session_id,
        requested_read_access=[Transaction(object_class="LinearShuntCompensator", 
                                            fields=["mRID", "name", "bPerSection","sections"],
                                            measurements=["sections"] ),
                                Transaction(object_class="TapChanger", 
                                            fields=["mRID", "name", "step"],
                                            measurements=["step"] )],
        requested_write_access=[Transaction(object_class="TapChanger", 
                                            fields=[],
                                            measurements=["step"])],
        desired_access_level=AccessLevel.HIGH
    )

    print(json.dumps(asdict(negotiation_request)))
    print(f"Negotiation request sent with session_id: {session_id}")
    
    # Publish message
    response = gapps.get_response(
        topic="goss.gridappsd.portal.negotiate",
        message=json.dumps(asdict(negotiation_request)),
        timeout=120
    )

    
    print(f"Received negotiation response: {response}")
    return response

def send_query_request(request_topic):
    response = gapps.get_response(
        request_topic,
        json.dumps({"session_id": session_id}),
        timeout=120)
    
    print(f"Query request sent with session_id: {session_id}")
    print(f"Received query response: {response}")
    return response


if __name__ == "__main__":
    

    #send_negotiation_request("1234")


    # Send registration and get session_id
    session_id = send_registration_request()
    
    # Send negotiation with session_id
    if session_id:
        response = send_negotiation_request(session_id)
        if response["status"] == "APPROVED":
            # If approved, send a query request to endpoint
            address = response.get("endpoint", {}).get("address")
            port = response.get("endpoint", {}).get("port")
            endpoint_conn = GridAPPSD(stomp_address=address, stomp_port=port)
            request_topic = response["endpoint"]["connection_config"]["request_topic"]
            send_query_request(request_topic)
