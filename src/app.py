from __future__ import annotations
import argparse
import binascii
import can
import os
import time
from src.ecu import ECUSim
from src.utils import *

def main():
    parser = argparse.ArgumentParser(description="VCU CAN Demo")
    parser.add_argument("--channel", default="vcan0", help="socketcan channel (default: vcan0)")
    parser.add_argument("--dbc", default=os.path.join(os.path.dirname(__file__), "dbc", "VCU.dbc"), help="DBC path")
    parser.add_argument("--tx-rate-hz", type=float, default=10.0, help="Transmit rate in Hz")
    parser.add_argument("--mph-id", type=lambda x:int(x,0), default=None, help="Optional CAN ID to publish VehicleSpeedMph")
    parser.add_argument("--bad-frame-rate", type=float, default=0.0, help="Hz of bad frames to inject (0=off)")
    parser.add_argument("--send-once", action="store_true", help="Send one frame and exit")
    parser.add_argument("--kph", type=float, default=50.0, help="Speed for --send-once")
    parser.add_argument("--counter", type=int, default=7, help="Counter for --send-once (0..15)")
    parser.add_argument("--decode", help="Hex payload to decode (e.g., 39300a0000000000)")
    args = parser.parse_args()

    setup_logger()
    ensure_vcan_up(args.channel)

    if args.decode:
        raw = binascii.unhexlify(args.decode.strip())
        d = payload_to_dict(raw)
        print(d)
        return
    
    if args.send_once:
        bus = can.Bus(interface="socketcan", channel=args.channel, receive_own_messages=True)
        payload = encode_speed_counter(args.kph, args.counter & 0xF)
        msg = can.Message(arbitration_id=0x100, is_extended_id=False, data=payload)
        bus.send(msg, timeout=0.05)
        logging.info("Sent once: %s", payload.hex())
        return

    sim = ECUSim(args.channel, args.dbc, args.tx_rate_hz, args.mph_id, args.bad_frame_rate)
    sim.start()
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        sim.stop()

if __name__ == "__main__":
    main()