"""Send one WAV file to an OpenAI-compatible transcription API.

This probe reads the API key from a file and never prints the key, audio, or
transcript. It reports only whether the response contains nonempty text.
"""

import argparse
import array
import io
import json
import mimetypes
from pathlib import Path
import re
import secrets
import urllib.error
import urllib.request
import wave


def audio_bytes(audio: Path, gain: float) -> bytes:
    if gain == 1:
        return audio.read_bytes()
    with wave.open(str(audio), "rb") as source:
        params = source.getparams()
        if source.getsampwidth() != 2:
            raise SystemExit("Gain test requires 16-bit PCM WAV")
        samples = array.array("h", source.readframes(source.getnframes()))
    for index, value in enumerate(samples):
        samples[index] = max(-32768, min(32767, round(value * gain)))
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams(params)
        target.writeframes(samples.tobytes())
    return output.getvalue()


def multipart_body(audio: Path, model: str, gain: float) -> tuple[bytes, str]:
    boundary = f"wsprzero-{secrets.token_hex(16)}"
    filename = audio.name.replace('"', "_")
    parts = [
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\n{model}\r\n".encode(),
        (
            f"--{boundary}\r\n"
            f"Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
            f"Content-Type: {mimetypes.guess_type(filename)[0] or 'audio/wav'}\r\n\r\n"
        ).encode(),
        audio_bytes(audio, gain),
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    return b"".join(parts), boundary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--expected", required=True)
    parser.add_argument("--gain", type=float, default=1.0)
    args = parser.parse_args()
    if not 0 < args.gain <= 40:
        raise SystemExit("Gain must be between 0 and 40")

    key = args.key_file.read_text().strip()
    if not key:
        raise SystemExit("API key file is empty")
    body, boundary = multipart_body(args.audio, args.model, args.gain)
    request = urllib.request.Request(
        args.endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Transcription HTTP status: {error.code}") from None
    except urllib.error.URLError as error:
        raise SystemExit(f"Transcription request failed: {error.reason}") from None

    transcript = result.get("text")
    if not isinstance(transcript, str):
        raise SystemExit("Transcription response did not contain a text field")
    expected_words = re.findall(r"[a-z0-9]+", args.expected.lower())
    actual_words = re.findall(r"[a-z0-9]+", transcript.lower())
    matched = sum(word in actual_words for word in expected_words)
    print(
        f"nonempty_transcript={bool(transcript.strip())} "
        f"expected_words_found={matched}/{len(expected_words)} gain={args.gain:g}"
    )


if __name__ == "__main__":
    main()
