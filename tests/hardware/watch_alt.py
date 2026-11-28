"""Observe Alt press and release events without logging other keys."""

import os
import select
import struct
import time


DEVICE = "/dev/input/cardputer-zero-internal"
EVENT = struct.Struct("@llHHi")
EV_KEY = 1
ALT_CODES = {56: "LEFTALT", 100: "RIGHTALT"}
SECONDS = 10


def main() -> None:
    events = []
    fd = os.open(DEVICE, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        deadline = time.monotonic() + SECONDS
        pending = b""
        while (remaining := deadline - time.monotonic()) > 0:
            if not select.select([fd], [], [], remaining)[0]:
                continue
            pending += os.read(fd, EVENT.size * 64)
            while len(pending) >= EVENT.size:
                raw, pending = pending[: EVENT.size], pending[EVENT.size :]
                _, _, event_type, code, value = EVENT.unpack(raw)
                if event_type == EV_KEY and code in ALT_CODES:
                    events.append((ALT_CODES[code], value))
    finally:
        os.close(fd)
    print(f"Alt events (1=press, 0=release, 2=repeat): {events}")


if __name__ == "__main__":
    main()
