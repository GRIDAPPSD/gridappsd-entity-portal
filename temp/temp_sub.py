from gridappsd import GridAPPSD
import gridappsd.topics as topics
import os
import time
import logging

#os.environ["GRIDAPPSD_ADDRESS"] = 'host.docker.internal'
os.environ["GRIDAPPSD_ADDRESS"] = 'gridappsd'
os.environ["GRIDAPPSD_PORT"] = '61613'
os.environ["GRIDAPPSD_USER"] = 'system'
os.environ["GRIDAPPSD_PASSWORD"] = 'manager'

_log = logging.getLogger(__name__)

gapps = GridAPPSD()

def on_message(headers, message):
    print(f"Received message: {message}")

gapps.subscribe(topics.simulation_output_topic("131685307"), on_message)

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
        _log.info("Shutting down portal agent")
        gapps.disconnect()