# ECU Simulator
refer to this README.md: [https://github.com/lyraenergy/interview-embedded/blob/main/README.md](https://github.com/lyraenergy/interview-embedded/blob/main/README.md)

This repo contains:
- A Python ECU simulator using `socketcan`, `python-can`, and `cantools` that encodes/decodes the DBC below.
- A small C++ example that encodes/decodes the same message.
- A Dockerfile that sets up `vcan0` and runs the simulator.
- Answers to the Python/C++ questions at the end of this file.

## Quick Start (local)

### 1) Python venv
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 2) Create a virtual CAN interface
```bash
sudo modprobe vcan
sudo ip link add dev vcan0 type vcan
sudo ip link set up vcan0
```

### 3) Run the simulator
```bash
python -m src.app --channel vcan0 --tx-rate-hz 10
```
- The simulator transmits `VehicleSpeedKph` (ID 0x100 / 256) and increments a 4‑bit rolling counter (0..15).
- It also subscribes and monitors the same message to demonstrate timeout (>200 ms) and counter checks.
- Logs are written to `logs/ecu.log`.

### 4) Inspect traffic
```bash
candump vcan0
```

---

## Quick Start (Docker)

> Requires Docker with network admin capability on Linux.

```bash
docker build -t ecu-sim -f /lyra-test/docker/Docker /lyra-test
```
The container will:
- Install dependencies
- Create & bring up `vcan0`

There are 3 modes that you can run from this image

- Run the simulator at 10 Hz
```bash
docker run --rm -it --cap-add NET_ADMIN --network host ecu-sim
```

- Run the simulator to answer python question
```bash
docker run --rm -it --cap-add NET_ADMIN --network host ecu-sim python
```

- Run the simulator to answer cpp question
```bash
docker run --rm -it --cap-add NET_ADMIN --network host ecu-sim cpp
```

- Open another terminal to inspect traffic by
```bash
candump vcan0
```
---

## Python/CAN Answers

### Decode `b'\x39\x30\x0a\x00\x00\x00\x00\x00'`
- Bytes 0–1 little-endian raw = `0x3039` = 12345 ⇒ `kph = 12345 * 0.01 = 123.45`
- Byte 2 low nibble = `0xA` (10) ⇒ `Counter = 10`

**Decoded dict**:
```json
{"VehicleSpeedKph": 123.45, "Counter": 10}
```

### Convert km/h ↔ mph
- `mph = kph * 0.621371`
- `kph = mph / 0.621371`

### Payload for `VehicleSpeedKph=50.00, Counter=7`
- Raw = `50.00 / 0.01 = 5000 = 0x1388` → little‑endian bytes `[0x88, 0x13]`
- Counter in low nibble of byte2: `0x07`
- Remaining bytes = 0

**Payload (hex)**: `88 13 07 00 00 00 00 00`

### What happens when Counter reaches `0xF`?
- It rolls over to `0x0` on the next frame (modulo‑16).
- A receiver detects lost frames by checking if each new counter is `(prev + 1) & 0xF`. Any other jump (except the wrap 15→0) indicates one or more missed frames; repeats indicate duplicates/out‑of‑order.

### Python tuple decoder
See `src/utils.py` → `decode_speed_counter(payload: bytes) -> tuple[float, int]`.

---

## C++ Answers (snippets in `cpp/`)

- `vehicle_speed.hpp` contains:
  - `decode(const std::array<uint8_t,8>&) -> std::pair<float,uint8_t>`
  - `encode(float kph, uint8_t counter) -> std::array<uint8_t,8>`
  - `inc_nibble(uint8_t)` for the 4‑bit counter
  - `struct VehicleSpeedMsg { float kph; uint8_t counter; }` with encode/decode helpers
- `example.cpp` demonstrates usage.

---

## Extra Credit

- Timeout monitor: if no `VehicleSpeedKph` seen for >200 ms, logs error and sets a fallback speed to 0.
- BUSOFF/driver reset detection: checks bus state (when available) and retries by toggling the interface; also retries on send/recv exceptions.
- Bad frame simulation: with `--bad-frame-rate` it periodically publishes malformed payloads; the receiver detects length/parse errors and logs.
- Counter monitor: warns when counter jumps or repeats unexpectedly.
- Optional derived message: `VehicleSpeedMph` (ID 0x101) published from converted `kph`.

---

## Tests (manual quick checks)

```bash
# Decode a raw payload from the CLI
python -m src.ecu_sim --decode 39300a0000000000

# Send a single frame 50.00 kph, counter 7
python -m src.ecu_sim --send-once --kph 50.0 --counter 7
```

## License
MIT
