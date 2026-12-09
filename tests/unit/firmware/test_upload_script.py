"""scripts/esp32_upload.sh without a board (008 US3, FR-011)."""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SCRIPT = os.path.join(ROOT, "scripts", "esp32_upload.sh")


def run(*args, env=None):
    return subprocess.run(["bash", SCRIPT] + list(args), capture_output=True, text=True, env=env,
                          timeout=30)


def test_dry_run_lists_the_core_and_the_firmware_only():
    done = run("--dry-run")
    assert done.returncode == 0
    targets = [line.split(" -> ")[1] for line in done.stdout.splitlines()]
    core = sorted(":elevator_core/" + f for f in os.listdir(os.path.join(ROOT, "src", "elevator_core"))
                  if f.endswith(".py"))
    assert sorted(t for t in targets if t.startswith(":elevator_core/")) == core
    assert [t for t in targets if not t.startswith(":elevator_core/")] == [
        ":settings.py", ":server.py", ":board.py", ":main.py"]


def test_bad_option_exits_with_2():
    assert run("--nope").returncode == 2


def test_missing_mpremote_is_a_clear_message():
    done = run(env={"PATH": "/usr/bin:/bin"})
    assert done.returncode == 1
    assert "mpremote not found" in done.stderr
