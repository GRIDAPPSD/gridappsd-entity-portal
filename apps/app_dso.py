import json
import os
import time
import logging
from gridappsd import GridAPPSD

os.environ["GRIDAPPSD_ADDRESS"] = 'localhost'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'
gapps = GridAPPSD()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
_log = logging.getLogger(__name__)


def send_to_external_entity(entity_id, message_type, message):
    """
    Send a message to the specified entity's portal queue.
    """
    queue_name = f"goss.gridappsd.portal.{entity_id}"
    print(f"Sending message to {queue_name}: {message_type} - {message}")
    gapps.send(queue_name, json.dumps({"type": message_type, "payload": message}))

def on_message_from_external_entity(headers, message):
    """
    Callback function to handle messages received from external entities.
    """
    print(f"Received message from at DSO from external entity: headers={headers}, message={message}")

if __name__ == "__main__":
                    
    gapps.subscribe("goss.gridappsd.app.DSO", on_message_from_external_entity)
    test_message = {"test": "This is a test message from DSO to AGG."}
    send_to_external_entity("AGG", "test_message", test_message)

    # Keep main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        _log.info("Shutting down portal agent")
        gapps.disconnect()
    

    
