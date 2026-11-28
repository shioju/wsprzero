"""Safety checks for the local dictation components."""

from pathlib import Path
import io
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

from wsprzero.config import Config, load_config
from wsprzero.hardware import KEY_CODES, prepare_text
from wsprzero.transcription import TranscriptionError, transcribe


class TextInsertionTests(unittest.TestCase):
    def test_line_breaks_and_controls_cannot_insert_enter(self) -> None:
        keys = prepare_text("Hello\nworld!\x1b")
        self.assertEqual(len(keys), len("Hello world!"))
        self.assertNotIn(28, [code for code, _shifted in keys])
        self.assertEqual(keys[5], (KEY_CODES[" "], False))

    def test_unsupported_character_rejects_entire_transcript(self) -> None:
        with self.assertRaises(ValueError):
            prepare_text("hello 中")

    def test_cardputer_period_uses_observed_key_code(self) -> None:
        self.assertEqual(prepare_text("a.")[-1], (91, False))

    def test_cardputer_comma_and_apostrophe_use_observed_key_codes(self) -> None:
        self.assertEqual(prepare_text(",'"), [(90, False), (81, False)])

    def test_cardputer_punctuation_uses_stock_keymap(self) -> None:
        symbols = "!@#$%^&*()~`_-+=[]{};:'\"<>\\|,./?"
        codes = (26, 27, 39, 40, 41, 43, 51, 52, 53, 94,
                 55, 69, 70, 71, 72, 73, 74, 75, 76, 77,
                 79, 80, 81, 82, 83, 85, 86, 89, 90, 91, 92, 93)
        self.assertEqual(prepare_text(symbols), [(code, False) for code in codes])

    def test_sample_config_loads(self) -> None:
        config = load_config(Path("config.example.toml"))
        self.assertEqual(config.push_to_talk_code, 56)
        self.assertEqual(config.model, "gpt-transcribe")
        self.assertEqual(config.gain, 1.0)

    def test_transcription_upload_uses_key_file_and_parses_text(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = root / "key"
            key.write_text("private-test-key")
            audio = root / "speech.wav"
            audio.write_bytes(b"test-audio")
            config = Config(
                keyboard_device="/dev/null",
                push_to_talk_code=56,
                endpoint="https://example.test/v1/audio/transcriptions",
                model="gpt-transcribe",
                api_key_file=key,
                gain=1,
                max_record_seconds=60,
                request_timeout_seconds=45,
            )
            with patch("wsprzero.transcription.urllib.request.urlopen") as open_url:
                open_url.return_value.__enter__.return_value = io.BytesIO(b'{"text":"heard"}')
                self.assertEqual(transcribe(audio, config), "heard")
                request = open_url.call_args.args[0]
                self.assertEqual(request.get_header("Authorization"), "Bearer private-test-key")
                self.assertIn(b"test-audio", request.data)

    def test_invalid_api_key_is_identified_without_leaking_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key = root / "key"
            key.write_text("private-test-key")
            audio = root / "speech.wav"
            audio.write_bytes(b"test-audio")
            config = Config(
                keyboard_device="/dev/null",
                push_to_talk_code=56,
                endpoint="https://example.test/v1/audio/transcriptions",
                model="gpt-transcribe",
                api_key_file=key,
                gain=1,
                max_record_seconds=60,
                request_timeout_seconds=45,
            )
            with patch("wsprzero.transcription.urllib.request.urlopen") as open_url:
                open_url.side_effect = urllib.error.HTTPError(config.endpoint, 401, "Unauthorized", None, None)
                with self.assertRaises(TranscriptionError) as raised:
                    transcribe(audio, config)
            self.assertIn("API key rejected", str(raised.exception))
            self.assertNotIn("private-test-key", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
