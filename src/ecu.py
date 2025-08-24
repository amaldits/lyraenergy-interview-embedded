import can
import cantools
import logging
import threading
import time
from typing import Optional, Tuple, Iterable
from src.utils import *
class ECUSim:
    def __init__(self, interface: str, dbc_path: str, tx_rate_hz: float, mph_id: Optional[int]=None, bad_frame_rate: float=0.0):
        self.interface = interface

        # Load DBC database
        self.db = cantools.database.load_file(dbc_path)
        self.bus = can.Bus(interface="socketcan", channel=interface, receive_own_messages=True)        

        self.tx_period = 1.0 / tx_rate_hz if tx_rate_hz > 0 else 0.1
        self.mph_id = mph_id
        self.bad_frame_rate = bad_frame_rate
        self.msg_id = 0x100  # 256
        
        self.notifier = None
        self.running = threading.Event()
        self.running.set()
        self.counter = 0
        self.last_rx_monotonic = time.monotonic()
        self.prev_counter = None

    def start(self):
        listeners = [self._on_message]
        self.notifier = can.Notifier(self.bus, listeners, 0.01)
        self.tx_thread = threading.Thread(target=self._tx_loop, daemon=True)
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.tx_thread.start()
        self.monitor_thread.start()
        logging.info("ECU simulator running on %s", self.interface)

    def stop(self):
        self.running.clear()
        if self.notifier:
            self.notifier.stop()
        try:
            self.bus.shutdown()
        except Exception:
            pass

    def _tx_loop(self):
        kph = 0.0
        try:
            while self.running.is_set():
                # Simple demo: ramp speed 0..120 kph
                kph = (kph + 1.5) % 121.0
                payload = encode_speed_counter(kph, self.counter)
                msg = can.Message(arbitration_id=self.msg_id, is_extended_id=False, data=payload)
                try:
                    self.bus.send(msg, timeout=0.05)
                except can.CanError as e:
                    logging.error("Send failure: %s", e)
                    self._attempt_recover()
                else:
                    logging.debug("TX %03X %s", self.msg_id, payload.hex())
                self.counter = inc_4bit(self.counter)

                # Optional: derived mph message for extra credit
                if self.mph_id is not None:
                    mph = kph_to_mph(kph)
                    raw = int(round(mph / 0.01))
                    b0 = raw & 0xFF
                    b1 = (raw >> 8) & 0xFF
                    payload_mph = bytes([b0, b1, 0, 0, 0, 0, 0, 0])
                    msg2 = can.Message(arbitration_id=self.mph_id, is_extended_id=False, data=payload_mph)
                    try:
                        self.bus.send(msg2, timeout=0.05)
                    except can.CanError as e:
                        logging.error("Send failure (mph): %s", e)

                # Occasionally publish a malformed frame (bad length) if requested
                if self.bad_frame_rate > 0.0 and (time.time() % int(1/self.bad_frame_rate) == 0):
                    bad = bytes([0xFF, 0x00])  # too short
                    bad_msg = can.Message(arbitration_id=self.msg_id, is_extended_id=False, data=bad)
                    try:
                        self.bus.send(bad_msg, timeout=0.01)
                    except Exception:
                        pass

                time.sleep(self.tx_period)
        except Exception as e:
            logging.exception("TX loop crashed: %s", e)

    def _monitor_loop(self):
        try:
            while self.running.is_set():
                # Timeout check (>200 ms)
                if time.monotonic() - self.last_rx_monotonic > 0.200:
                    logging.error("No VehicleSpeedKph received for >200 ms; entering fallback (speed=0).")
                    self.last_rx_monotonic = time.monotonic()
                # Check bus state if available
                try:
                    state = getattr(self.bus, "state", None)
                    if state is not None and str(state).upper().endswith("BUS_OFF"):
                        logging.error("BUSOFF detected; attempting recovery...")
                        self._attempt_recover()
                except Exception:
                    pass

                time.sleep(0.05)
        except Exception as e:
            logging.exception("Monitor loop crashed: %s", e)

    def _attempt_recover(self):
        # Best-effort: re-open the socketcan interface
        try:
            self.bus.shutdown()
        except Exception:
            pass
        try:
            ensure_vcan_up(self.interface)
            self.bus = can.Bus(interface="socketcan", channel=self.interface, receive_own_messages=True)
            if self.notifier:
                self.notifier.stop()
                self.notifier = can.Notifier(self.bus, [self._on_message], 0.01)
            logging.info("Recovery: re-opened bus on %s", self.interface)
        except Exception as e:
            logging.exception("Recovery failed: %s", e)

    def _on_message(self, msg: can.Message):
        try:
            if msg.arbitration_id != self.msg_id:
                return
            if len(msg.data) != 8:
                logging.error("Bad frame length: expected 8, got %d (data=%s)", len(msg.data), msg.data.hex())
                return
            # print("without db",decode_speed_counter(bytes(msg.data)))
            kph, counter = self.db.decode_message(self.msg_id, msg.data).values()
            now = time.monotonic()
            self.last_rx_monotonic = now

            # Counter monitor
            if self.prev_counter is not None:
                expected = (self.prev_counter + 1) & 0xF
                if counter != expected:
                    logging.warning("Counter jump: prev=%d expected=%d got=%d", self.prev_counter, expected, counter)
            self.prev_counter = counter

            logging.info("RX VehicleSpeedKph: %.2f km/h, Counter=%d", kph, counter)
        except Exception as e:
            logging.error("Decode error: %s (data=%s)", e, msg.data.hex())
