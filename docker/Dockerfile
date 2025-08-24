# docker/Dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2 iputils-ping can-utils \
    g++ make \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY src /app/src
COPY README.md /app/README.md

COPY cpp /app/cpp
RUN g++ -o /app/cpp/demo_cpp /app/cpp/demo_cpp.cpp

# Prepare logs directory
RUN mkdir -p /app/logs

# Entry point: bring up vcan0 then run the sim at 10 Hz
# CMD bash -lc 'modprobe vcan || true; ip link add dev vcan0 type vcan || true; ip link set up vcan0; python -m src.app --channel vcan0 --tx-rate-hz 10'

# Entry point pakai script
COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD ["normal"]   # default mode

