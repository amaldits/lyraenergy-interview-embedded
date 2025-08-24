from __future__ import annotations
from typing import Iterable, Optional, Tuple
import cantools
import logging
import subprocess
import os
import sys

KPH_TO_MPH = 0.621371
LOG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs", "ecu.log")
LOG_PATH = os.path.normpath(LOG_PATH)

# Logging setup
def setup_logger():
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(LOG_PATH),
            logging.StreamHandler(sys.stdout),
        ],
    )
    logging.info("Logger initialized at %s", LOG_PATH)

def ensure_vcan_up(interface: str):
    try:
        subprocess.run(["ip", "link", "show", interface], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        # try to set up (no harm if already up)
        subprocess.run(["ip", "link", "set", "up", interface], check=False)
    except Exception:
        # Try to create it
        logging.warning("Creating %s as vcan...", interface)
        subprocess.run(["modprobe", "vcan"], check=False)
        subprocess.run(["ip", "link", "add", "dev", interface, "type", "vcan"], check=False)
        subprocess.run(["ip", "link", "set", "up", interface], check=False)

# DBC helpers
def load_dbc(dbc_path: str):
    db = cantools.database.load_file(dbc_path)
    msg = db.get_message_by_frame_id(256)
    return db, msg

# Manual decoding (no cantools needed)
def decode_speed_kph_from_bytes(data: Iterable[int]) -> float:
    b = bytes(data)
    if len(b) < 2:
        raise ValueError("Data must be at least 2 bytes")
    raw = b[0] | (b[1] << 8)  # little endian 16-bit
    return raw * 0.01

def decode_speed_counter(payload: bytes) -> Tuple[float, int]:
    if len(payload) != 8:
        raise ValueError(f"payload must be 8 bytes, got {len(payload)}")
    raw_speed = payload[0] | (payload[1] << 8)  # little-endian
    kph = raw_speed * 0.01
    counter = payload[2] & 0x0F
    return (kph, counter)

def encode_speed_counter(kph: float, counter: int) -> bytes:
    if counter < 0 or counter > 0xF:
        raise ValueError("counter must be 0..15")
    raw_speed = int(round(kph / 0.01))
    if raw_speed < 0 or raw_speed > 0xFFFF:
        raise ValueError("kph out of range for 16-bit with 0.01 scale")
    b0 = raw_speed & 0xFF
    b1 = (raw_speed >> 8) & 0xFF
    b2 = counter & 0x0F  # low nibble
    payload = bytes([b0, b1, b2, 0, 0, 0, 0, 0])
    return payload

def kph_to_mph(kph: float) -> float:
    return kph * KPH_TO_MPH

def mph_to_kph(mph: float) -> float:
    return mph / KPH_TO_MPH

def inc_4bit(n: int) -> int:
    return (n + 1) & 0xF

def payload_to_dict(payload: bytes) -> dict:
    kph, counter = decode_speed_counter(payload)
    return {"VehicleSpeedKph": kph, "Counter": counter}

def next_counter(prev: Optional[int]) -> int:
    if prev is None:
        return 0
    return (int(prev) + 1) & 0xF