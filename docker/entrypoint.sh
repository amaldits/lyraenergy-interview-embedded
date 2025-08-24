#!/bin/bash
set -e

MODE="$1"

case "$MODE" in
  normal)
    echo "Answering Requriments..."
    modprobe vcan || true
    ip link add dev vcan0 type vcan || true
    ip link set up vcan0
    python -m src.app --channel vcan0 --tx-rate-hz 10
    ;;
  python)
    echo "Answering PYTHON questions..."
    echo "Testing decode ..."
    python -m src.app --decode 39300a0000000000
    echo "Testing single frame 50.00 kph, counter 7 ..."
    python -m src.app --send-once --kph 50.0 --counter 7
    ;;
  cpp)
    echo "Answering CPP questions..."
    ./cpp/demo_cpp
    ;;
  *)
    echo "Unknown mode: $MODE"
    exit 1
    ;;
esac
