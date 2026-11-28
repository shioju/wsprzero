# Phase 1 discovery

Observed on 2026-11-28. No files or services were changed on the Cardputer Zero.

## Reference implementation

Inspected [`malonestar/cardputer-zero-voice` at `7361790b4cfc4ea0d664d5c108af9d6f946f0624`](https://github.com/malonestar/cardputer-zero-voice/tree/7361790b4cfc4ea0d664d5c108af9d6f946f0624).

- [`device/voice.py`](https://github.com/malonestar/cardputer-zero-voice/blob/7361790b4cfc4ea0d664d5c108af9d6f946f0624/device/voice.py) reads keyboard events, records with `pw-cat`, encodes WAV, and posts audio to a transcription API. Its recorder runs continuously and it logs transcript text.
- [`device/cz_tools.py`](https://github.com/malonestar/cardputer-zero-voice/blob/7361790b4cfc4ea0d664d5c108af9d6f946f0624/device/cz_tools.py) injects Linux input events through the internal keyboard device. The dictation path reaches this code through MCP.
- The reference's launcher integration and [`appwatch.py`](https://github.com/malonestar/cardputer-zero-voice/blob/7361790b4cfc4ea0d664d5c108af9d6f946f0624/device/appwatch.py) do not demonstrate dictation in arbitrary stock applications.
- The reference is [MIT licensed](https://github.com/malonestar/cardputer-zero-voice/blob/7361790b4cfc4ea0d664d5c108af9d6f946f0624/LICENSE). WsprZero will study its behavior but independently write the implementation, without copying its code.

## Laptop and target

The source repository remains on the laptop. The laptop has Python 3.14, `ssh`, and `rsync`.

The `zero` SSH alias reaches the Cardputer Zero as the regular `shioju` user. Read-only inspection found:

- Debian 13, aarch64, Python 3.13.5, and systemd 257.
- The stock `APPLaunch.service` user unit is enabled and running. User lingering is enabled.
- The Cardputer keyboard is `tca8418c` at `/dev/input/cardputer-zero-internal`, linked to `event3` during inspection. The node is `root:input` mode `0660`; the login user belongs to `input` and can read and write the node.
- The built-in microphone appears as ALSA capture card 1 and PipeWire source `alsa_input.platform-sound.stereo-fallback`. The login user belongs to `audio`; `pw-cat` and `arecord` are installed. The PipeWire source was suspended while idle.
- `requests` is installed; `evdev` is not. Python's standard library may be sufficient for input events and multipart upload.
- `/dev/uinput` is root-only. Direct keyboard event injection is the first candidate and must be demonstrated in the stock terminal before relying on it.

Device access and installed tools establish feasibility only. No recording, key event, text injection, or API call has been tested yet.

## Proposed validation order

1. Build a laptop-authored, disposable text injection probe and deploy it with `rsync`. With the stock terminal focused, inject harmless text without Enter. Confirm visually that it appears but does not execute. Then repeat inside an SSH session in that terminal.
2. Independently record a short sample from the built-in microphone only during the test, inspect format and level, and delete the temporary sample.
3. Independently observe press and release events for candidate push-to-talk keys. Choose a default only after checking conflicts with the stock launcher and terminal.
4. Independently send a test recording to the configured OpenAI-compatible transcription endpoint, checking authentication, response shape, timeout, and empty output. Keep credentials off the device until needed, and never commit them.
5. Combine only proven components into a small user service. Normalize transcripts to printable, single-line insertion text; never inject Enter. Document deployment, boot startup, and clean uninstall before requesting permission for persistent installation.

The first device-changing step is the disposable injection probe. The stock launcher unit and files remain untouched throughout the plan.

## Hardware proof: stock terminal text injection

On 2026-11-28, `tests/hardware/inject_text.py` was copied from the laptop to `/tmp/wsprzero-inject-probe.py` on the device and run once while the stock terminal had focus. The probe wrote Linux key and sync events for the fixed text `wsprzero test`; it sent no Enter event. The SSH command exited successfully. The user visually confirmed that the text appeared at the terminal prompt and did not execute.

This validates direct injection into the stock terminal with the stock launcher running. Injection inside an SSH session and other applications remains untested. The temporary probe is not installed as a service.

The user had no suitable external SSH host for the next insertion check. The device also could not authenticate to `localhost` with its current keys, so SSH-session insertion remains untested. No SSH configuration was changed.

## Hardware proof: microphone capture

On 2026-11-28, `tests/hardware/record_mic.py` ran once from `/tmp` on the device. It started `pw-cat` only for the test and captured 7.78 seconds of 16 kHz, mono, 16-bit WAV. The sample had peak level 0.0150 and RMS level 0.0015 relative to full scale. The script deleted the temporary sample after calculating these metrics. A follow-up check showed the PipeWire microphone source suspended again and no temporary audio directory remained.

The user confirmed speaking during the capture. This confirms microphone capture and idle suspension, though the voice signal is quiet and intelligibility has not been established. A later transcription test should determine whether gain is needed.

## Hardware proof: Alt key events

On 2026-11-28, `tests/hardware/watch_alt.py` read only Alt events from the internal keyboard for ten seconds. With two physical presses and releases, it observed `LEFTALT` values `1, 0, 1, 0` in order. It did not log other keys. The user observed no visible launcher or terminal interference, making Alt a viable first push-to-talk candidate.

All three disposable hardware scripts were removed from the device's `/tmp` after these tests. Their source files remain on the laptop.

## Pending transcription proof

The selected default is OpenAI's `https://api.openai.com/v1/audio/transcriptions` endpoint with [`gpt-transcribe`](https://developers.openai.com/api/docs/guides/speech-to-text), the current recommended model for completed recordings. `tests/hardware/transcribe.py` is a laptop-side probe that reads a key from a file outside the repository and reports only whether the API returned nonempty text and how many prompted words appeared.

On 2026-11-28, the user set up a mode `0600` key file on the laptop. A second eight-second device recording of the prompted phrase was transferred to the laptop and sent to the OpenAI endpoint with `gpt-transcribe`. The API returned nonempty text, and 3 of 5 expected words appeared. Repeating the request with 10× digital gain also found 3 of 5 words. The probe printed neither the transcript nor the key. Both temporary WAV copies and the device-side recorder script were removed after the test.

This established API authentication, upload, and response parsing. The first recording's accuracy was inconclusive; the spoken phrase may have started before recording began because the cue and recorder launch happened over SSH.

A separate unauthenticated HTTPS check from the device reached the OpenAI endpoint and received HTTP 401, confirming network and TLS reachability without placing the key on the device.

The better timed repeat captured 11.82 seconds of speech at 16 kHz mono. Peak level was 0.0344 and RMS level 0.0032. Without amplification, `gpt-transcribe` returned nonempty text containing all 5 expected words. The probe did not print the transcript. The temporary WAV was removed from both device and laptop, and the recorder script was removed from the device. This validates basic speech recognition in a quiet test; gain remains configurable but is not needed by default on this evidence.

## Foreground end-to-end proof

On 2026-11-28, the laptop-built WsprZero zipapp was deployed to the device user directory and run in the foreground over SSH with the sample config. A mode `0600` API key was copied into the device user's mode `0700` app directory. The user focused the stock terminal, held Alt, spoke, and released Alt. The service reported successful insertion; the user confirmed that the sentence appeared without executing. The user deliberately completed a second dictation session, and the service reported a second insertion.

The foreground process exited after a bounded test. PipeWire returned the microphone source to `SUSPENDED`, the stock `APPLaunch.service` remained active and enabled, and `wsprzero.service` was still absent. End-to-end insertion inside an SSH session and other applications remains untested.

## Installed service proof

After explicit user approval on 2026-11-28, `scripts/install.sh zero` installed and enabled the WsprZero systemd user service. The service started successfully. The stock `APPLaunch.service` remained active and enabled, and user lingering was enabled for boot startup. With the installed service, the user held Alt, spoke “installed dictation works,” released Alt, and confirmed the sentence appeared in the stock terminal without executing. The journal reported only service readiness and successful insertion; it did not record transcript text. PipeWire returned the microphone source to `SUSPENDED` afterward. The API key remained mode `0600`.

The unit is configured to start with the user's default target at boot. No reboot was performed to test that behavior. The uninstall script has been syntax checked but has not been run against the device.

## Period-key correction

After installation, the user reported an extra `*` at the end of dictated sentences. A fixed `wsprzero test` injection had no extra character, while fixed `a.` rendered as `a*`. Physical typing of `.` with the Cardputer's Sym key produced key code `91`, and injecting code `91` alone rendered `.`. The original implementation used Linux `KEY_DOT` code `52`, which the stock terminal renders as `*` on this device. WsprZero now maps `.` to code `91`.

A regression test failed with code `52` and passed with code `91`. After redeployment, the same fixed injection rendered `a.`, and the installed service rendered the user's “blue sky” dictation as `Blue sky.`. Both WsprZero and the stock launcher remained active, and the microphone returned to `SUSPENDED`. No transcript text was logged.

The later punctuation investigation found the stock keymap at `/usr/share/keymaps/tca8418_keypad_m5stack_keymap.map`. Standard Linux key names do not match the Cardputer's symbol layer: code `51` renders `&`, while comma is code `90`; code `40` renders `$`, while apostrophe is code `81`. The user physically typed Sym+B and Sym+D, yielding codes `90` and `81`, and confirmed that injecting those codes rendered `,'`. A fixed `a,b'c?` probe from the revised injector rendered exactly that text without Enter. WsprZero now maps the complete ASCII punctuation set from the stock keymap; only the punctuation in that fixed probe and the earlier period probe has been visually confirmed.

## Live recording indicator

The Cardputer exposes a 320×170 RGB565 framebuffer at `/dev/fb_lcd`, writable by the service user's `video` group. A brief display probe completed successfully. During a separate microphone probe, the recording WAV grew from 9,544 to 41,630 bytes over one second, confirming that the service can inspect recent samples while recording. The installed service initially drew a centered `REC` label and seven bars driven by microphone loudness and frequency bands. The user confirmed that the bars moved with their voice and that the time and battery remained visible. The indicator disappeared after release. Active audio analysis took about 10 ms per frame on the device at a 200 ms update interval. No audio samples were logged or retained by the probe. The visualizer was later narrowed to seven bars centered vertically around a middle line, without the `REC` label. After feedback on that look, it became a circular waveform button with four rounded bars. A physical check found that only the leftmost bar visibly moved with speech, so overall loudness now drives every bar while frequency shapes their relative heights. The user then confirmed that all four bars moved with their voice. The circle was later emphasized as a zero-shaped ring that brightens with loudness. Blue was chosen over red, then layered with a soft outer halo and pale inner edge after the user requested more glow.
