# wsprzero

WsprZero is a push-to-talk dictation service for the M5Stack Cardputer Zero.

The project was inspired by [cardputer-zero-voice](https://github.com/malonestar/cardputer-zero-voice). WsprZero implements its dictation behavior independently.

See [Phase 1 discovery](docs/phase-1-discovery.md) for the device inventory and validation plan.

## Status

The stock terminal accepted end-to-end Alt dictation twice in a foreground run and once through the installed service, without executing the inserted text. The built-in microphone, Alt press/release events, and OpenAI file transcription were also tested independently. A correctly timed phrase matched all expected words without amplification. Insertion inside an SSH session and other applications still needs hardware confirmation.

## Develop and deploy

Run `python3 -B -m unittest discover -s tests -v` on the laptop, then `scripts/deploy.sh zero` to build and copy a zipapp and sample config to the device. The source repository stays on the laptop. Deployment alone does not start the service.

The default configuration is [config.example.toml](config.example.toml). `push_to_talk_code = 56` selects Left Alt. While recording, a blue zero-shaped ring with a soft halo appears around a waveform at the top center of the Cardputer screen. The ring brightens and all four rounded bars move with loudness, while frequency content shapes their relative heights; the indicator clears when Alt is released. The endpoint, model, key file, gain, maximum recording duration, and request timeout are configurable. The device key belongs in `~/.local/share/wsprzero/openai.key` with mode `0600`, outside Git.

### Install from the Cardputer Zero terminal

After a versioned release has been published, run this as the regular device user (without `sudo`):

```sh
curl -fsSL https://github.com/shioju/wsprzero/releases/latest/download/install.sh | bash
```

This downloads the release bundle, verifies its SHA-256 checksum, installs the user service and the `wsprzero` command in `~/.local/bin`, and prompts for an API key if the device has none. The key is read privately from the terminal even though the script is piped to Bash. Before starting the service, the installer verifies the key with a short generated silent-audio request to the configured transcription endpoint. A rejected key can be retried up to three times. The key is stored at `~/.local/share/wsprzero/openai.key` with mode `0600`; the user config is `~/.config/wsprzero/config.toml` with mode `0600`. Existing keys and configs are retained unless an existing key is rejected and you replace it at the prompt. The device needs `curl`, `tar`, `sha256sum`, Python 3, systemd user services, and access to GitHub. The shell must include `~/.local/bin` in `PATH` for the short command; the stock terminal on the development Cardputer does.

To inspect the installer before running it, download a specific release's `install.sh` asset first. Each published installer fetches the bundle from its own release. The one-line form executes code fetched from GitHub immediately; use the inspect-first form if you want to review it.

### Install from the laptop

Run `scripts/install.sh zero`. On a fresh device, it prompts privately for the API key if it cannot find an existing device key or the optional laptop key file at `~/.local/share/wsprzero/openai.key`. The key is sent over SSH directly to the device's mode `0600` file. A rejected key prompts for a replacement when the laptop installer is interactive. For unattended installation, set `WSPRZERO_KEY_FILE` to an existing key file. Both installation paths use the same device-side setup script and enable a user-level systemd service. Hold Alt to record, speak, and release Alt to transcribe and insert into the focused application. The service sends no Enter event, and it does not log audio or transcript text.

On the device, run `wsprzero status` to check the service, `wsprzero check-key` to test credentials, or `wsprzero uninstall` to stop and remove it. The uninstall command removes the CLI as well as the service and runtime. The config and key remain for safety. Run `wsprzero uninstall --purge` only when you also want those user files removed. If `~/.local/bin` is not in `PATH`, use `~/.local/bin/wsprzero`. From the laptop, use `scripts/uninstall.sh zero` with optional `--purge`.

To create release assets on the laptop, run `bash scripts/package-release.sh vX.Y.Z`. Pushing a `vX.Y.Z` tag runs the release workflow, which tests and publishes `install.sh`, `wsprzero-bundle.tar.gz`, and `SHA256SUMS`. The one-line command becomes usable once that release is published.

## Troubleshooting and limits

- `wsprzero status` shows whether the service is running and recent errors. If dictation produces no text, run `wsprzero check-key`; HTTP 401 or 403 means the endpoint rejected the key or its permissions. The check sends a short generated silent-audio request and prints no transcript or key. To replace a rejected key, rerun the installer in the device terminal.
- Check `id` for `input` and `audio` group membership if the keyboard or microphone cannot open. Check `wpctl status` for the microphone source.
- The injector supports ASCII letters and digits, transliteration of accented Latin letters, and punctuation from the stock Cardputer keymap. Comma, apostrophe, period, and question mark have been confirmed in the stock terminal. It rejects unsupported characters before sending any text.
- Injection into the stock terminal is confirmed. SSH-session and other application behavior require separate observation on the device.
- The stock launcher and its service are untouched.
