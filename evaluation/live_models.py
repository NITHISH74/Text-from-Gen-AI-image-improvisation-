"""Offline, fail-closed smoke tests of both VLMs on the same unprompted creatives."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(".venv")
IDS = ("5265", "5266", "8775")
INSTRUCTION = (
    "Analyze this creative image for TAGAN Phase 3. Return concise JSON with keys: "
    "caption, objects, scene, text_regions, layout. text_regions must contain content, "
    "position, and confidence. layout must contain title_position, text_density, "
    "visual_balance, disclaimer_placement, and logo_placement."
)


def florence():
    import torch

    from tagan.vlm.vlm_manager import FlorenceAdapter

    torch.set_num_threads(3)
    adapter = FlorenceAdapter(
        model_name=str((ROOT / "weights/florence").resolve()),
        real_vlm_enabled=True,
        local_files_only=True,
    )
    adapter.load_model()
    if adapter.load_error:
        raise RuntimeError(adapter.load_error)

    def run(path):
        with torch.inference_mode():
            result = adapter.analyze_image(str(path), "")
        if adapter.load_error:
            raise RuntimeError(adapter.load_error)
        return result["caption"]

    return run


def qwen(path):
    folder = ROOT / "weights/qwen"
    model = next(folder.glob("*Q4_K_M.gguf"))
    projection = next(folder.glob("mmproj*Q8_0.gguf"))
    command = [
        str(ROOT / "llama/llama-mtmd-cli.exe"),
        "-m",
        str(model),
        "--mmproj",
        str(projection),
        "--image",
        str(path),
        "--no-warmup",
        "-c",
        "2048",
        "-n",
        "384",
        "--temp",
        "0",
        "-t",
        "4",
        "-ngl",
        "0",
        "-p",
        INSTRUCTION,
    ]
    result = subprocess.run(
        command, capture_output=True, encoding="utf-8", errors="replace", timeout=900
    )
    (ROOT / f"qwen-{path.stem}.log").write_text(result.stderr, encoding="utf-8")
    result.check_returncode()
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=["qwen", "florence"])
    parser.add_argument("--after", action="store_true")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HOME"] = str((ROOT / "hf").resolve())
    run = florence() if args.model == "florence" else qwen
    out = Path("evaluation") / ("after" if args.after else "local") / (args.model + ".json")
    out.parent.mkdir(exist_ok=True)
    rows = []
    for key in IDS:
        start = time.perf_counter()
        response = run(ROOT / "sd3" / (key + ".png"))
        if not response:
            raise RuntimeError("Empty response")
        rows.append(dict(id=key, output=response, seconds=round(time.perf_counter() - start, 2)))
        print(key, response[:120], flush=True)
        out.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
