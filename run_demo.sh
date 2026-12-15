#!/bin/bash
# EcoTwin live demo: MQTT broker + brain + Wokwi bridge + building simulator + dashboard.
# Usage: ./run_demo.sh [speed]    (speed = simulated minutes per second, default 10)
# Stop everything with Ctrl+C.
cd "$(dirname "$0")"
SPEED="${1:-10}"
PIDS=()
cleanup() { echo "Stopping EcoTwin..."; kill "${PIDS[@]}" 2>/dev/null; exit 0; }
trap cleanup INT TERM

/opt/homebrew/opt/mosquitto/sbin/mosquitto -c mosquitto/ecotwin.conf & PIDS+=($!)
sleep 1
OMP_NUM_THREADS=1 KMP_BLOCKTIME=0 .venv/bin/python -m backend.brain --reset & PIDS+=($!)
.venv/bin/python -m backend.wokwi_bridge & PIDS+=($!)
sleep 1
.venv/bin/python -m simulator.run_live --speed "$SPEED" --start "Mon 07:30" & PIDS+=($!)
.venv/bin/streamlit run dashboard/app.py --server.headless true --server.port 8501 \
    --browser.gatherUsageStats false & PIDS+=($!)
echo "Dashboard: http://localhost:8501"
wait
