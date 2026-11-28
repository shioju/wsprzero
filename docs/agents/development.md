# Development and device testing

Keep the Git repository and editable source on the laptop. Build a Python zipapp on the laptop and use SSH plus rsync to copy runtime artifacts to the Cardputer Zero. The target SSH alias is `zero` for this development setup; the scripts accept another target as their first argument.

## Change and test

1. Edit code and tests on the laptop.
2. Run `python3 -B -m unittest discover -s tests -v` and `python3 -B scripts/build.py`. The zipapp must run with the device's Python 3.13 standard library.
3. Run `scripts/deploy.sh zero` to copy the zipapp and sample config into the target user's private app directory. This does not start a service.
4. Run hardware probes one integration at a time. Ask the user for the required physical action and record the observed result; an SSH command exiting successfully is not proof that text reached the focused app. See `docs/phase-1-discovery.md` for tested paths and remaining gaps.
5. For an end-to-end foreground test, use `python3 ~/.local/share/wsprzero/wsprzero.pyz --config ~/.local/share/wsprzero/config.example.toml` over SSH. The device needs a mode `0600` API key at the path in the config. Stop the foreground process after the test.

Keep credentials outside Git. The deployment script does not copy a key. The installer copies the laptop's key only if the device has none; review the target and key path before running it. Neither the app nor the probes should print audio, transcripts, or credentials.

## Persistent installation

`scripts/install.sh zero` deploys the runtime and sample config, creates a user config if absent, copies a missing API key, and enables a `systemd --user` service. Ask the user before running it or changing system-level configuration. The stock `APPLaunch.service` is not part of this workflow.

`scripts/uninstall.sh zero` disables the service and removes the installed runtime and unit. It leaves the user's config and key. `scripts/uninstall.sh zero --purge` also removes those two user files; run purge only when the user explicitly requests it.
