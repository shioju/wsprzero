"""Exercise the release bootstrap without network or a real systemd user manager."""

import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InstallerTest(unittest.TestCase):
    def test_laptop_installer_prompts_again_after_rejected_device_key(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            home.mkdir()
            bin_dir = Path(temp) / "bin"
            bin_dir.mkdir()
            attempts = Path(temp) / "attempts"
            device_key = Path(temp) / "device-key"
            ssh = bin_dir / "ssh"
            ssh.write_text(
                '#!/bin/sh\n'
                'for argument do command=$argument; done\n'
                'case "$command" in\n'
                '  *"test -s"*) exit 0;;\n'
                '  *"device-install.sh"*)\n'
                '    count=0; test ! -f "$TEST_ATTEMPTS" || count=$(cat "$TEST_ATTEMPTS")\n'
                '    count=$((count + 1)); echo "$count" > "$TEST_ATTEMPTS"\n'
                '    if [ "$count" -eq 1 ]; then echo "API key rejected (HTTP 401)" >&2; exit 3; fi\n'
                '    exit 0;;\n'
                '  *"cat >"*) cat > "$TEST_DEVICE_KEY"; exit 0;;\n'
                '  *) exit 0;;\n'
                'esac\n'
            )
            ssh.chmod(0o755)
            rsync = bin_dir / "rsync"
            rsync.write_text('#!/bin/sh\nexit 0\n')
            rsync.chmod(0o755)
            env = os.environ | {
                "HOME": str(home),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
                "WSPRZERO_SSH_CONFIG": str(Path(temp) / "ssh-config"),
                "TEST_ATTEMPTS": str(attempts),
                "TEST_DEVICE_KEY": str(device_key),
            }
            pid, fd = pty.fork()
            if pid == 0:
                os.chdir(ROOT)
                os.execve("/usr/bin/bash", ["bash", "scripts/install.sh", "test-device"], env)
            output = b""
            answered = False
            deadline = time.monotonic() + 10
            status = None
            while time.monotonic() < deadline:
                ready, _, _ = select.select([fd], [], [], 0.1)
                if ready:
                    try:
                        output += os.read(fd, 4096)
                    except OSError:
                        pass
                if not answered and b"Paste API key" in output:
                    os.write(fd, b"replacement-test-key\n")
                    answered = True
                done, status = os.waitpid(pid, os.WNOHANG)
                if done:
                    break
            else:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
                self.fail("laptop installer did not finish: " + output.decode(errors="replace"))
            os.close(fd)
            self.assertTrue(os.WIFEXITED(status), output.decode(errors="replace"))
            self.assertEqual(os.WEXITSTATUS(status), 0, output.decode(errors="replace"))
            self.assertTrue(answered)
            self.assertEqual(attempts.read_text().strip(), "2")
            self.assertEqual(device_key.read_text(), "replacement-test-key")
            self.assertNotIn(b"replacement-test-key", output)

    def test_installer_rejects_existing_invalid_key_before_starting_service(self):
        subprocess.run(["bash", "scripts/package-release.sh", "v1.2.3"], cwd=ROOT, check=True, capture_output=True)
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            app = home / ".local/share/wsprzero"
            app.mkdir(parents=True)
            (app / "openai.key").write_text("wrong-test-key")
            subprocess.run(["tar", "-xzf", str(ROOT / "dist/release/wsprzero-bundle.tar.gz"), "-C", str(app)], check=True)
            bin_dir = Path(temp) / "bin"
            bin_dir.mkdir()
            systemctl_log = Path(temp) / "systemctl.log"
            systemctl = bin_dir / "systemctl"
            systemctl.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$SYSTEMCTL_LOG"\n')
            systemctl.chmod(0o755)
            python = bin_dir / "python3"
            python.write_text('#!/bin/sh\necho "API key rejected (HTTP 401)" >&2\nexit 3\n')
            python.chmod(0o755)
            env = os.environ | {
                "HOME": str(home),
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
                "SYSTEMCTL_LOG": str(systemctl_log),
            }
            result = subprocess.run(["bash", str(app / "device-install.sh"), str(app)], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 3)
            self.assertIn("401", result.stderr)
            self.assertFalse(systemctl_log.exists())
            self.assertEqual((app / "openai.key").read_text(), "wrong-test-key")

    def test_bootstrap_installs_and_uninstalls_from_release_bundle(self):
        subprocess.run(["bash", "scripts/package-release.sh", "v1.2.3"], cwd=ROOT, check=True, capture_output=True)
        release = ROOT / "dist/release"
        self.assertIn("default_version=v1.2.3", (release / "install.sh").read_text())
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp) / "home"
            app = home / ".local/share/wsprzero"
            app.mkdir(parents=True)
            key = app / "openai.key"
            key.write_text("dummy-test-key")
            key.chmod(0o600)

            bin_dir = Path(temp) / "bin"
            bin_dir.mkdir()
            systemctl_log = Path(temp) / "systemctl.log"
            systemctl = bin_dir / "systemctl"
            systemctl.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$SYSTEMCTL_LOG"\n')
            systemctl.chmod(0o755)
            python = bin_dir / "python3"
            python.write_text(
                '#!/bin/sh\n'
                'if [ "$2" = --check-key ]; then\n'
                '  candidate=$HOME/.local/share/wsprzero/openai.key\n'
                '  previous=\n'
                '  for argument do\n'
                '    if [ "$previous" = --key-file ]; then candidate=$argument; fi\n'
                '    previous=$argument\n'
                '  done\n'
                '  if grep -q wrong-test-key "$candidate"; then echo "API key rejected (HTTP 401)" >&2; exit 3; fi\n'
                '  echo "API key accepted by test endpoint."; exit 0\n'
                'fi\n'
                'exec /usr/bin/python3 "$@"\n'
            )
            python.chmod(0o755)
            curl = bin_dir / "curl"
            curl.write_text(
                '#!/bin/sh\n'
                'while [ "$#" -gt 0 ]; do\n'
                '  case "$1" in\n'
                '    -o) output=$2; shift 2;;\n'
                '    *) url=$1; shift;;\n'
                '  esac\n'
                'done\n'
                'cp "$TEST_RELEASE_DIR/${url##*/}" "$output"\n'
            )
            curl.chmod(0o755)
            env = os.environ | {
                "HOME": str(home),
                "PATH": f"{bin_dir}:{home / '.local/bin'}:{os.environ['PATH']}",
                "SYSTEMCTL_LOG": str(systemctl_log),
                "TEST_RELEASE_DIR": str(release),
            }

            subprocess.run(["bash", str(release / "install.sh")], cwd=ROOT, env=env, check=True, capture_output=True)
            self.assertTrue((app / "wsprzero.pyz").is_file())
            self.assertEqual((home / ".config/wsprzero/config.toml").stat().st_mode & 0o777, 0o600)
            self.assertEqual(key.read_text(), "dummy-test-key")
            self.assertIn("enable wsprzero.service", systemctl_log.read_text())
            self.assertIn("restart wsprzero.service", systemctl_log.read_text())
            self.assertIn("uninstall --purge", subprocess.run(["wsprzero", "help"], env=env, check=True, capture_output=True, text=True).stdout)
            subprocess.run(["wsprzero", "status"], env=env, check=True, capture_output=True)
            self.assertIn("status wsprzero.service", systemctl_log.read_text())
            self.assertIn("accepted", subprocess.run(["wsprzero", "check-key"], env=env, check=True, capture_output=True, text=True).stdout)

            subprocess.run(["wsprzero", "uninstall"], env=env, check=True, capture_output=True)
            self.assertFalse((app / "wsprzero.pyz").exists())
            self.assertFalse((home / ".local/bin/wsprzero").exists())
            self.assertTrue(key.exists())
            self.assertTrue((home / ".config/wsprzero/config.toml").exists())
            self.assertIn("disable --now wsprzero.service", systemctl_log.read_text())

            # The laptop path stages source files directly in the app directory.
            app.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tar", "-xzf", str(release / "wsprzero-bundle.tar.gz"), "-C", str(app)], check=True)
            subprocess.run(["bash", str(app / "device-install.sh"), str(app)], env=env, check=True, capture_output=True)
            self.assertTrue((app / "wsprzero.pyz").is_file())

            # A piped installer must take its hidden key prompt from the terminal.
            key.unlink()
            pid, fd = pty.fork()
            if pid == 0:
                os.chdir(ROOT)
                os.execve("/usr/bin/bash", ["bash", "-c", "cat dist/release/install.sh | bash"], env)
            output = b""
            prompts_answered = 0
            deadline = time.monotonic() + 10
            status = None
            while time.monotonic() < deadline:
                ready, _, _ = select.select([fd], [], [], 0.1)
                if ready:
                    try:
                        output += os.read(fd, 4096)
                    except OSError:
                        pass
                if output.count(b"Paste API key") > prompts_answered:
                    os.write(fd, b"wrong-test-key\n" if prompts_answered == 0 else b"prompt-test-key\n")
                    prompts_answered += 1
                done, status = os.waitpid(pid, os.WNOHANG)
                if done:
                    break
            else:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
                self.fail("piped installer did not finish: " + output.decode(errors="replace"))
            os.close(fd)
            self.assertTrue(os.WIFEXITED(status), output.decode(errors="replace"))
            self.assertEqual(os.WEXITSTATUS(status), 0, output.decode(errors="replace"))
            self.assertEqual(prompts_answered, 2)
            self.assertEqual(key.read_text(), "prompt-test-key")
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(b"prompt-test-key", output)
            self.assertNotIn(b"wrong-test-key", output)

            subprocess.run(["wsprzero", "uninstall", "--purge"], env=env, check=True, capture_output=True)
            self.assertFalse(key.exists())
            self.assertFalse((home / ".config/wsprzero/config.toml").exists())


if __name__ == "__main__":
    unittest.main()
