# wsprzero

WsprZero is a push-to-talk dictation service for the M5Stack Cardputer Zero.

The project was inspired by [cardputer-zero-voice](https://github.com/malonestar/cardputer-zero-voice). WsprZero implements its dictation behavior independently.

See [Phase 1 discovery](docs/phase-1-discovery.md) for the device inventory and validation plan.

## Status

The stock terminal accepted end-to-end Alt dictation twice in a foreground run and once through the installed service, without executing the inserted text. The built-in microphone, Alt press/release events, and OpenAI file transcription were also tested independently. A correctly timed phrase matched all expected words without amplification. Insertion inside an SSH session and other applications still needs hardware confirmation.

## Develop and deploy

Run `python3 -B -m unittest discover -s tests -v` on the laptop, then `scripts/deploy.sh zero` to build and copy a zipapp and sample config to the device. The source repository stays on the laptop. Deployment alone does not start the service.

The default configuration is [config.example.toml](config.example.toml). `push_to_talk_code = 56` selects Left Alt. The endpoint, model, key file, gain, maximum recording duration, and request timeout are configurable. The key belongs in `~/.local/share/wsprzero/openai.key` with mode `0600`, outside Git.

After explicit approval for persistent installation, run `scripts/install.sh zero`. It installs a user-level systemd unit and starts it. Hold Alt to record, speak, and release Alt to transcribe and insert into the focused application. The service sends no Enter event, and it does not log audio or transcript text.

Run `scripts/uninstall.sh zero` to stop and remove the service and runtime. The config and key remain for safety. Use `scripts/uninstall.sh zero --purge` only when you also want those user files removed.

## Troubleshooting and limits

- `systemctl --user status wsprzero.service` shows whether the service is running. Its log reports status and errors without audio or transcript content.
- Check `id` for `input` and `audio` group membership if the keyboard or microphone cannot open. Check `wpctl status` for the microphone source.
- The injector supports ASCII letters and digits, the Cardputer's observed period key, transliteration of accented Latin letters, and common punctuation mappings. Other punctuation mappings have not yet been verified on this keyboard. It rejects unsupported characters before sending any text.
- Injection into the stock terminal is confirmed. SSH-session and other application behavior require separate observation on the device.
- The stock launcher and its service are untouched.
