"""OpenAI-compatible file transcription with no content logging."""

import json
from pathlib import Path
import secrets
import urllib.error
import urllib.request

from .config import Config


class TranscriptionError(Exception):
    pass


class AuthenticationError(TranscriptionError):
    pass


def transcribe(audio: Path, config: Config) -> str:
    key = config.api_key_file.read_text().strip()
    if not key:
        raise TranscriptionError("API key file is empty")
    boundary = f"wsprzero-{secrets.token_hex(16)}"
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\n{config.model}\r\n'.encode(),
        (
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
            f'filename="speech.wav"\r\nContent-Type: audio/wav\r\n\r\n'
        ).encode(),
        audio.read_bytes(),
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    request = urllib.request.Request(
        config.endpoint,
        data=b"".join(parts),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=config.request_timeout_seconds) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        if error.code in (401, 403):
            raise AuthenticationError(f"API key rejected or lacks permission (HTTP {error.code})") from None
        raise TranscriptionError(f"transcription API returned HTTP {error.code}") from None
    except urllib.error.URLError:
        raise TranscriptionError("transcription API connection failed") from None
    except TimeoutError:
        raise TranscriptionError("transcription API timed out") from None
    except (ValueError, UnicodeDecodeError):
        raise TranscriptionError("transcription API returned invalid JSON") from None
    if not isinstance(result, dict) or not isinstance(result.get("text"), str):
        raise TranscriptionError("transcription API response has no text field")
    return result["text"]
