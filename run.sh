#!/bin/bash

# Simulation id is not needed for current multi-entity test but set it to a random value for now
export SIMULATION_ID="1234567890"

# Array to store all background process IDs
PIDS=()

# Cleanup function to kill all started processes when stopping the script
cleanup() {
    echo "Stopping all portals and apps..."
    kill "${PIDS[@]}" 2>/dev/null
    wait "${PIDS[@]}" 2>/dev/null
    exit 0
}

# Trigger cleanup on Ctrl+C (INT), kill (TERM), or script exit (EXIT)
trap cleanup INT TERM EXIT

# Start DSO portal
ENTITY_ID="DSO" python3 main.py "$SIMULATION_ID" &
PIDS+=($!)

# Start AGG portal
ENTITY_ID="AGG" python3 main.py "$SIMULATION_ID" &
PIDS+=($!)

# Give time for portals to start before starting the apps
sleep 5

# Start DSO app
python3 apps/app_dso.py &
PIDS+=($!)

# Start AGG app
python3 apps/app_agg.py &
PIDS+=($!)

# Keep script running until all processes finish or you press Ctrl+C
wait
