"""Run the standalone push-to-talk service."""

import argparse
import logging
from pathlib import Path
import signal
import time

from .config import load_config
from .hardware import Keyboard, Recorder, inject_text
from .transcription import TranscriptionError, transcribe


LOG = logging.getLogger("wsprzero")
STOP = False


def request_stop(_signum: int, _frame: object) -> None:
    global STOP
    STOP = True


def main() -> None:
    parser = argparse.ArgumentParser(description="Cardputer Zero push-to-talk dictation")
    parser.add_argument("--config", type=Path, default=Path("~/.config/wsprzero/config.toml"))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = load_config(args.config.expanduser())
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    keyboard = Keyboard(config.keyboard_device)
    recorder: Recorder | None = None
    pressed_at = 0.0
    wait_for_release = False
    LOG.info("ready; push-to-talk key code %s", config.push_to_talk_code)
    try:
        while not STOP:
            event = keyboard.next_key(0.2)
            if recorder is not None and time.monotonic() - pressed_at >= config.max_record_seconds:
                recorder.close()
                recorder = None
                wait_for_release = True
                LOG.warning("maximum recording duration reached; session discarded")

            if event is None:
                continue
            code, value = event
            if code != config.push_to_talk_code:
                continue
            if value == 0:
                if wait_for_release:
                    wait_for_release = False
                    continue
                if recorder is None:
                    continue
                try:
                    audio = recorder.stop(config.gain)
                    transcript = transcribe(audio, config)
                    if STOP:
                        break
                    if transcript.strip():
                        if inject_text(config.keyboard_device, transcript):
                            LOG.info("dictation inserted")
                    else:
                        LOG.info("empty transcription; nothing inserted")
                except (OSError, ValueError, RuntimeError, TranscriptionError, TimeoutError) as error:
                    LOG.warning("dictation failed: %s", error)
                finally:
                    recorder.close()
                    recorder = None
                    keyboard.drain()
            elif value == 1 and recorder is None and not wait_for_release:
                try:
                    recorder = Recorder()
                    recorder.start()
                    pressed_at = time.monotonic()
                except OSError as error:
                    LOG.warning("microphone could not start: %s", error)
                    if recorder is not None:
                        recorder.close()
                    recorder = None
                    wait_for_release = True
    finally:
        if recorder is not None:
            recorder.close()
        keyboard.close()


if __name__ == "__main__":
    main()
