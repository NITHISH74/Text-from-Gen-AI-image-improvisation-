"""Compare identical workloads in separate processes on the same runner."""

import json
import statistics
import subprocess
import sys


def measure(native):
    args = [sys.executable, "-m", "rust.bench", "--time"]
    if native:
        args.append("--native")
    data, timing, _ = subprocess.check_output(args, text=True).splitlines()
    return json.loads(data), float(timing.split()[-1])


def main():
    times = {False: [], True: []}
    expected = None
    for native in (False, True, True, False, False, True):
        result, elapsed = measure(native)
        if expected is None:
            expected = result
        if result != expected:
            raise SystemExit("Palette output changed")
        times[native].append(elapsed)
    python_ms, rust_ms = (statistics.median(times[key]) for key in (False, True))
    print(f"Python {python_ms:.2f} ms, native {rust_ms:.2f} ms, speedup {python_ms / rust_ms:.2f}x")
    if rust_ms > python_ms * 0.8:
        raise SystemExit("Native palette analysis must reduce median time by at least 20%")


if __name__ == "__main__":
    main()
