"""Live recording visualizer for the Cardputer Zero's RGB565 framebuffer."""

import array
import math
import os
import sys


WIDTH = 320
STRIDE = WIDTH * 2
BADGE_WIDTH = 34
BADGE_HEIGHT = 34
X = (WIDTH - BADGE_WIDTH) // 2
Y = 1
BUTTON = b"\x04\x21"
WHITE = b"\xff\xff"


def _rgb565(red: int, green: int, blue: int) -> bytes:
    value = ((red >> 3) << 11) | ((green >> 2) << 5) | (blue >> 3)
    return value.to_bytes(2, "little")


ZERO_RING = tuple(_rgb565(54 + 5 * level, 100 + 11 * level, 152 + 12 * level)
                  for level in range(9))
ZERO_GLOW = tuple(_rgb565(25 + 3 * level, 54 + 8 * level, 88 + 11 * level)
                  for level in range(9))
ZERO_CORE = tuple(_rgb565(105 + 9 * level, 160 + 9 * level, 204 + 6 * level)
                  for level in range(9))
FFT_SIZE = 512
SAMPLE_RATE = 16000
BAND_EDGES = (80, 160, 320, 640, 1280, 2560, 5000, 8000)
WINDOW = tuple(0.5 - 0.5 * math.cos(2 * math.pi * i / (FFT_SIZE - 1))
               for i in range(FFT_SIZE))
def audio_levels(pcm: bytes) -> tuple[int, ...]:
    """Return seven bar heights from loudness and frequency band energy."""
    if len(pcm) != FFT_SIZE * 2:
        return (0,) * 7
    samples = array.array("h")
    samples.frombytes(pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    rms = math.sqrt(sum(sample * sample for sample in samples) / FFT_SIZE) / 32768
    if rms < 0.0004:
        return (0,) * 7
    values = [complex(sample * window, 0) for sample, window in zip(samples, WINDOW)]
    j = 0
    for i in range(1, FFT_SIZE):
        bit = FFT_SIZE >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            values[i], values[j] = values[j], values[i]
    length = 2
    while length <= FFT_SIZE:
        step = complex(math.cos(-2 * math.pi / length), math.sin(-2 * math.pi / length))
        for start in range(0, FFT_SIZE, length):
            weight = 1 + 0j
            half = length // 2
            for index in range(start, start + half):
                even = values[index]
                odd = values[index + half] * weight
                values[index] = even + odd
                values[index + half] = even - odd
                weight *= step
        length *= 2
    energies = []
    for low, high in zip(BAND_EDGES, BAND_EDGES[1:]):
        first = max(1, math.ceil(low * FFT_SIZE / SAMPLE_RATE))
        last = min(FFT_SIZE // 2, math.ceil(high * FFT_SIZE / SAMPLE_RATE))
        energies.append(sum(abs(values[index]) ** 2 for index in range(first, last)) / max(1, last - first))
    strongest = max(energies)
    if strongest == 0:
        return (0,) * 7
    loudness = min(1.0, math.sqrt(rms / 0.008))
    return tuple(max(0, min(8, round(8 * loudness * math.sqrt(energy / strongest))))
                 for energy in energies)


def _circle_span(row: int) -> tuple[int, int]:
    center = (BADGE_WIDTH - 1) / 2
    half_width = math.sqrt((BADGE_WIDTH / 2) ** 2 - (row - center) ** 2)
    return math.ceil(center - half_width), math.floor(center + half_width) + 1


SPANS = tuple(_circle_span(row) for row in range(BADGE_HEIGHT))


def waveform_heights(levels: tuple[int, ...]) -> tuple[int, ...]:
    """Let loudness move every bar and frequency vary their relative heights."""
    groups = (max(levels[:2]), max(levels[2:4]), max(levels[4:6]), levels[6])
    bases = (4, 10, 8, 4)
    limits = (10, 18, 16, 10)
    overall = max(levels)
    return tuple(base + 2 * math.ceil((limit - base) / 2 * (0.75 * overall + 0.25 * group) / 8)
                 for base, limit, group in zip(bases, limits, groups))


def badge_rows(levels: tuple[int, ...]) -> tuple[bytes, ...]:
    """Draw a zero-shaped ring around four rounded, centered waveform bars."""
    heights = waveform_heights(levels)
    activity = max(levels)
    center = (BADGE_WIDTH - 1) / 2
    rows = []
    for row, (left, right) in enumerate(SPANS):
        pixels = []
        for column in range(left, right):
            distance = (column - center) ** 2 + (row - center) ** 2
            if distance >= 15.5 ** 2:
                color = ZERO_GLOW[activity]
            elif distance >= 13.5 ** 2:
                color = ZERO_RING[activity]
            elif distance >= 11.5 ** 2:
                color = ZERO_CORE[activity]
            else:
                color = BUTTON
            for bar, height in zip((9, 14, 19, 24), heights):
                top = (BADGE_HEIGHT - height) // 2
                bottom = top + height - 1
                if (bar <= column < bar + 3 and top < row < bottom) or (
                    column == bar + 1 and row in (top, bottom)
                ):
                    color = WHITE
                    break
            pixels.append(color)
        rows.append(b"".join(pixels))
    return tuple(rows)


class RecordingIndicator:
    def __init__(self, device: str = "/dev/fb_lcd") -> None:
        self.device = device
        self.fd: int | None = None
        self.saved: tuple[bytes, ...] = ()
        self.drawn = badge_rows((0,) * 7)

    def show(self) -> None:
        if self.fd is not None:
            return
        fd = os.open(self.device, os.O_RDWR | os.O_CLOEXEC)
        try:
            saved = tuple(os.pread(fd, (right - left) * 2, (Y + row) * STRIDE + (X + left) * 2)
                          for row, (left, right) in enumerate(SPANS))
            if any(len(pixels) != (right - left) * 2
                   for pixels, (left, right) in zip(saved, SPANS)):
                raise OSError("framebuffer is smaller than expected")
            self.fd = fd
            self.saved = saved
            self.drawn = badge_rows((0,) * 7)
            self.refresh()
        except BaseException:
            os.close(fd)
            self.fd = None
            self.saved = ()
            raise

    def refresh(self, pcm: bytes | None = None) -> None:
        if self.fd is None:
            return
        if pcm is not None:
            self.drawn = badge_rows(audio_levels(pcm))
        for row, (pixels, (left, _right)) in enumerate(zip(self.drawn, SPANS)):
            offset = (Y + row) * STRIDE + (X + left) * 2
            if os.pread(self.fd, len(pixels), offset) != pixels:
                if os.pwrite(self.fd, pixels, offset) != len(pixels):
                    raise OSError("short framebuffer write")

    def hide(self) -> None:
        if self.fd is None:
            return
        fd, self.fd = self.fd, None
        try:
            for row, (drawn, saved, (left, _right)) in enumerate(zip(self.drawn, self.saved, SPANS)):
                offset = (Y + row) * STRIDE + (X + left) * 2
                if os.pread(fd, len(drawn), offset) == drawn:
                    if os.pwrite(fd, saved, offset) != len(saved):
                        raise OSError("short framebuffer write")
        finally:
            self.saved = ()
            os.close(fd)
