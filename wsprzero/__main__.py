"""Run the standalone push-to-talk service."""

import argparse
from dataclasses import replace
import logging
from pathlib import Path
import signal
import tempfile
import time
import wave

from .config import Config, load_config
from .hardware import Keyboard, Recorder, inject_text
from .indicator import RecordingIndicator
from .transcription import AuthenticationError, TranscriptionError, transcribe


LOG = logging.getLogger("wsprzero")
STOP = False


def request_stop(_signum: int, _frame: object) -> None:
    global STOP
    STOP = True


def check_key(config: Config) -> None:
    """Exercise the configured transcription endpoint without activating the microphone."""
    with tempfile.TemporaryDirectory(prefix="wsprzero-key-check-") as directory:
        sample = Path(directory) / "silence.wav"
        with wave.open(str(sample), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(bytes(32000))
        transcribe(sample, config)


def main() -> None:
    parser = argparse.ArgumentParser(description="Cardputer Zero push-to-talk dictation")
    parser.add_argument("--config", type=Path, default=Path("~/.config/wsprzero/config.toml"))
    parser.add_argument("--check-key", action="store_true", help="test the configured transcription endpoint and API key")
    parser.add_argument("--key-file", type=Path, help="key file to test; used with --check-key")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = load_config(args.config.expanduser())
    if args.check_key:
        if args.key_file is not None:
            config = replace(config, api_key_file=args.key_file.expanduser())
        try:
            check_key(config)
        except AuthenticationError as error:
            parser.exit(3, f"Credential check failed: {error}\n")
        except (OSError, ValueError, TranscriptionError, TimeoutError) as error:
            parser.exit(1, f"Credential check failed: {error}\n")
        print("API key accepted by the transcription endpoint.")
        return
    if args.key_file is not None:
        parser.error("--key-file requires --check-key")
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    keyboard = Keyboard(config.keyboard_device)
    indicator = RecordingIndicator()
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
                try:
                    indicator.hide()
                except OSError as error:
                    LOG.warning("recording indicator could not clear: %s", error)
                wait_for_release = True
                LOG.warning("maximum recording duration reached; session discarded")

            if recorder is not None:
                try:
                    indicator.refresh(recorder.recent_audio())
                except OSError as error:
                    LOG.warning("recording indicator could not refresh: %s", error)
                    try:
                        indicator.hide()
                    except OSError:
                        pass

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
                    indicator.hide()
                except OSError as error:
                    LOG.warning("recording indicator could not clear: %s", error)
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
                    try:
                        indicator.show()
                    except OSError as error:
                        LOG.warning("recording indicator unavailable: %s", error)
                except OSError as error:
                    LOG.warning("microphone could not start: %s", error)
                    if recorder is not None:
                        recorder.close()
                    recorder = None
                    wait_for_release = True
    finally:
        try:
            indicator.hide()
        except OSError as error:
            LOG.warning("recording indicator could not clear: %s", error)
        if recorder is not None:
            recorder.close()
        keyboard.close()


if __name__ == "__main__":
    main()
