"""Run from the project root with python -m rust.bench."""
import json
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image
from tagan.policy import color_validator as policy


def run():
    if "--native" in sys.argv:
        from tagan_palette import enable
        enable()
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "sample.png"
        Image.frombytes("RGB", (640, 480), random.Random(42).randbytes(640*480*3)).save(path)
        timings = []
        for _ in range(21):
            start = time.perf_counter()
            result = policy._analyze_palette(
                image_path=str(path), allowed_colors=((0,0,0), (255,0,0), (0,255,0), (0,0,255)),
                tolerance=40.0, neutral_colors_allowed=True,
            )
            timings.append((time.perf_counter()-start)*1000)
        print(json.dumps(result, sort_keys=True))
        if "--time" in sys.argv:
            import psutil
            print("Median ms", statistics.median(timings[1:]))
            print("Peak bytes", getattr(psutil.Process().memory_info(), "peak_wset", None))


if __name__ == "__main__":
    run()
