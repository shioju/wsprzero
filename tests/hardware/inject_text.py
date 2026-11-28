"""One-shot Cardputer Zero keyboard injection probe.

Run only while a harmless input field in the stock terminal has focus.
This deliberately sends no Enter key event.
"""

import os
import struct
import time


DEVICE = "/dev/input/cardputer-zero-internal"
TEXT = "wsprzero test"
EV_SYN = 0
EV_KEY = 1
SYN_REPORT = 0
KEY_CODES = {
    " ": 57,
    "e": 18,
    "o": 24,
    "p": 25,
    "r": 19,
    "s": 31,
    "t": 20,
    "w": 17,
    "z": 44,
}
EVENT = struct.Struct("@llHHi")


def send_event(fd: int, event_type: int, code: int, value: int) -> None:
    payload = EVENT.pack(0, 0, event_type, code, value)
    if os.write(fd, payload) != len(payload):
        raise OSError("short input event write")


def send_key(fd: int, code: int) -> None:
    for value in (1, 0):
        send_event(fd, EV_KEY, code, value)
        send_event(fd, EV_SYN, SYN_REPORT, 0)
        time.sleep(0.02)


def main() -> None:
    fd = os.open(DEVICE, os.O_WRONLY | os.O_CLOEXEC)
    try:
        for character in TEXT:
            send_key(fd, KEY_CODES[character])
    finally:
        os.close(fd)
    print(f"Injected {len(TEXT)} characters without Enter")


if __name__ == "__main__":
    main()
