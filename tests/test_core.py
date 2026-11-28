"""Safety checks for the local dictation components."""

from pathlib import Path
import io
import math
import struct
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

from wsprzero.config import Config, load_config
from wsprzero.hardware import KEY_CODES, prepare_text
from wsprzero.indicator import BADGE_HEIGHT, BUTTON, FFT_SIZE, SPANS, STRIDE, WHITE, X, Y, ZERO_CORE, ZERO_GLOW, ZERO_RING, RecordingIndicator, audio_levels, badge_rows, waveform_heights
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


class RecordingIndicatorTests(unittest.TestCase):
    @staticmethod
    def tone(frequency: int, amplitude: int) -> bytes:
        samples = [round(amplitude * math.sin(2 * math.pi * frequency * i / 16000))
                   for i in range(FFT_SIZE)]
        return struct.pack(f"<{FFT_SIZE}h", *samples)

    def test_bars_reflect_frequency_and_amplitude(self) -> None:
        low = audio_levels(self.tone(200, 1000))
        high = audio_levels(self.tone(2200, 1000))
        quiet = audio_levels(self.tone(200, 200))
        self.assertIn(low.index(max(low)), (1, 2))
        self.assertEqual(high.index(max(high)), 4)
        self.assertGreater(max(low), max(quiet))
        self.assertEqual(audio_levels(bytes(FFT_SIZE * 2)), (0,) * 7)

    def test_low_voice_energy_moves_every_waveform_bar(self) -> None:
        idle = waveform_heights((0,) * 7)
        speaking = waveform_heights((5, 0, 0, 0, 0, 0, 0))
        self.assertTrue(all(active > base for active, base in zip(speaking, idle)))
        self.assertGreater(waveform_heights((8, 0, 0, 0, 0, 0, 0))[1], speaking[1])

    def test_waveform_is_centered_in_circular_button(self) -> None:
        rows = badge_rows((8, 0, 0, 0, 0, 0, 0))

        def pixel(row: int, column: int) -> bytes:
            left, _right = SPANS[row]
            return rows[row][(column - left) * 2:(column - left + 1) * 2]

        for row in range(12, 22):
            self.assertEqual(pixel(row, 10), WHITE)
        self.assertEqual(pixel(11, 10), BUTTON)
        self.assertEqual(pixel(22, 10), BUTTON)
        self.assertLess(len(rows[0]), len(rows[BADGE_HEIGHT // 2]))

    def test_zero_ring_surrounds_waveform_and_brightens_with_voice(self) -> None:
        idle = badge_rows((0,) * 7)
        active = badge_rows((5, 0, 0, 0, 0, 0, 0))
        row = 16
        left, _right = SPANS[row]
        for column, palette in ((1, ZERO_GLOW), (3, ZERO_RING), (5, ZERO_CORE)):
            offset = (column - left) * 2
            self.assertEqual(idle[row][offset:offset + 2], palette[0])
            self.assertEqual(active[row][offset:offset + 2], palette[5])
        center_pixel = (12 - left) * 2
        self.assertEqual(active[row][center_pixel:center_pixel + 2], BUTTON)

    def test_badge_restores_screen_after_recording(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            framebuffer = Path(directory) / "fb"
            framebuffer.write_bytes(b"\x34\x12" * (STRIDE // 2 * 170))
            indicator = RecordingIndicator(str(framebuffer))
            indicator.show()
            offset = Y * STRIDE + (X + SPANS[0][0]) * 2
            with framebuffer.open("rb") as screen:
                screen.seek(offset)
                self.assertEqual(screen.read(len(indicator.drawn[0])), indicator.drawn[0])
            indicator.hide()
            with framebuffer.open("rb") as screen:
                screen.seek(offset)
                self.assertEqual(screen.read(len(indicator.drawn[0])), b"\x34\x12" * (len(indicator.drawn[0]) // 2))

    def test_refresh_repaints_and_hide_preserves_new_screen_content(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            framebuffer = Path(directory) / "fb"
            framebuffer.write_bytes(bytes(STRIDE * 170))
            indicator = RecordingIndicator(str(framebuffer))
            indicator.show()
            offset = Y * STRIDE + (X + SPANS[0][0]) * 2
            with framebuffer.open("r+b") as screen:
                screen.seek(offset)
                screen.write(b"\xaa" * len(indicator.drawn[0]))
            indicator.refresh(self.tone(200, 1000))
            with framebuffer.open("rb") as screen:
                screen.seek(offset)
                self.assertEqual(screen.read(len(indicator.drawn[0])), indicator.drawn[0])
            with framebuffer.open("r+b") as screen:
                screen.seek(offset)
                screen.write(b"\xbb" * len(indicator.drawn[0]))
            indicator.hide()
            with framebuffer.open("rb") as screen:
                screen.seek(offset)
                self.assertEqual(screen.read(len(indicator.drawn[0])), b"\xbb" * len(indicator.drawn[0]))
            self.assertEqual(len(indicator.drawn), BADGE_HEIGHT)


if __name__ == "__main__":
    unittest.main()
