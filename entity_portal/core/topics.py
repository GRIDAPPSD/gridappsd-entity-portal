

BASE_PORTAL_QUEUE = "goss.gridappsd.portal"

def portal_agent_queue(downstream_message_bus_id: str):
    """Utility method for getting the message topic for a portal agent

    :param message_bus_id:
    :return:
    """
    assert message_bus_id, "message_bus_id cannot be empty"
    return "{}.{}".format(BASE_PORTAL_QUEUE, downstream_message_bus_id)

def portal_endpoint_request_queue(downstream_message_bus_id: str, session_id: str):
    """Utility method for getting the request topic for a portal agent

    :param message_bus_id:
    :return:
    """
    assert downstream_message_bus_id, "downstream_message_bus_id cannot be empty"
    assert session_id, "session_id cannot be empty"
    return "{}.{}.{}.request".format(BASE_PORTAL_QUEUE, downstream_message_bus_id, session_id)

def portal_endpoint_measurement_queue(downstream_message_bus_id: str, session_id: str):
    """Utility method for getting the request topic for a portal agent

    :param message_bus_id:
    :return:
    """
    assert downstream_message_bus_id, "downstream_message_bus_id cannot be empty"
    assert session_id, "session_id cannot be empty"
    return "{}.{}.{}.measurement".format(BASE_PORTAL_QUEUE, downstream_message_bus_id, session_id)

def portal_endpoint_setpoint_queue(downstream_message_bus_id: str, session_id):
    """Utility method for getting the request topic for a portal agent

    :param message_bus_id:
    :return:
    """
    assert downstream_message_bus_id, "downstream_message_bus_id cannot be empty"
    assert session_id, "session_id cannot be empty"
    return "{}.{}.{}.setpoint".format(BASE_PORTAL_QUEUE, downstream_message_bus_id, session_id)
