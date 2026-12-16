"""Time-bounded local regression run. No live mail or production DB."""

import json, os, subprocess, sys, tempfile, time
from datetime import datetime, timezone


def run(duration):
    end = time.monotonic() + duration
    count = fail = 0
    while time.monotonic() < end:
        count += 1
        seed = str(time.time_ns())
        with tempfile.TemporaryDirectory() as root:
            env = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("BMS_")
            }
            env.update(BMS_DATA=root, BMS_SEED=seed, PYTHONUTF8="1")
            try:
                result = subprocess.run(
                    [sys.executable, "manage.py", "test", "--noinput"],
                    env=env,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=180,
                )
                ok = result.returncode == 0
                # Keep failed test names and counts, never rendered forms or tokens.
                output = "\n".join(
                    line for line in result.stdout.splitlines()
                    if line.startswith(("FAIL: ", "ERROR: ", "Ran ", "FAILED ("))
                ) or f"exit {result.returncode}"
            except subprocess.TimeoutExpired:
                ok = False
                output = "timeout"
        fail += int(not ok)
        print(
            json.dumps(
                dict(
                    at=datetime.now(timezone.utc).isoformat(),
                    seed=seed,
                    round=count,
                    ok=ok,
                    failed=fail,
                    detail="" if ok else output,
                )
            ),
            flush=True,
        )
        if fail >= 3:
            break
        time.sleep(min(120, max(0, end - time.monotonic())))
    return int(fail > 0)


if __name__ == "__main__":
    sys.exit(run(min(43200, int(sys.argv[1]))))
