"""Record one short microphone sample and report levels.

By default the audio is deleted. --output retains it for a transcription test.
"""

import argparse
import array
import math
import signal
import subprocess
import tempfile
import time
import wave
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seconds", type=float, default=8)
    args = parser.parse_args()
    if not 0 < args.seconds <= 30:
        raise SystemExit("Duration must be between 0 and 30 seconds")
    if args.output and args.output.exists():
        raise SystemExit("Output file already exists")

    with tempfile.TemporaryDirectory(prefix="wsprzero-mic-") as directory:
        sample = Path(directory) / "sample.wav"
        recorder = subprocess.Popen(
            [
                "pw-cat",
                "--record",
                "--rate", "16000",
                "--channels", "1",
                "--format", "s16",
                str(sample),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            time.sleep(args.seconds)
            if recorder.poll() is None:
                recorder.send_signal(signal.SIGINT)
            _, errors = recorder.communicate(timeout=5)
        except BaseException:
            if recorder.poll() is None:
                recorder.kill()
                recorder.communicate()
            raise

        if not sample.exists():
            raise RuntimeError(f"recorder produced no sample: {errors.strip()}")
        with wave.open(str(sample), "rb") as wav:
            channels = wav.getnchannels()
            rate = wav.getframerate()
            width = wav.getsampwidth()
            frames = wav.getnframes()
            values = array.array("h", wav.readframes(frames))

        if not values:
            raise RuntimeError(f"recorder produced an empty sample: {errors.strip()}")
        peak = max(abs(value) for value in values) / 32768
        rms = math.sqrt(sum(value * value for value in values) / len(values)) / 32768
        print(
            f"channels={channels} rate={rate} width={width} "
            f"frames={frames} duration={frames / rate:.2f}s "
            f"peak={peak:.4f} rms={rms:.4f}"
        )
        if args.output:
            sample.rename(args.output)
            print("sample retained for transcription test")


if __name__ == "__main__":
    main()
