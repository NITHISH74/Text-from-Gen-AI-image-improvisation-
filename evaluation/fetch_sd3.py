"""Download only the fixed public inputs needed by evaluation.decode_sd3."""

import hashlib
from pathlib import Path
from urllib.request import Request, urlopen

BASE = (
    "https://huggingface.co/datasets/leffff/"
    "Diffusion-Reward-Modeling-for-Text-Rendering-Dataset/resolve/"
    "0ec4bce48b13570f95609a32fe72c38c40b39c33/"
)


def fetch(filename, local, sha, limit):
    path = Path(".venv") / local
    if path.exists():
        data = path.read_bytes()
    else:
        request = Request(BASE + filename, headers={"Range": f"bytes=0-{limit - 1}"})
        with urlopen(request, timeout=120) as response:
            data = response.read(limit)
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"Unexpected input content for {filename}")
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


if __name__ == "__main__":
    fetch(
        "data_with_ocr_reward.csv",
        "cases.csv",
        "68313a53efd907ee13cbfd2256f1fdae6c29b3dd286410017ddf8e2591b53e6d",
        3867720,
    )
    fetch(
        "480p_v1.zip",
        "partial.bin",
        "7ec85457709f3a59b4a4c453686d079fd05afbf444cbfa5af10e9524def4a71f",
        45000000,
    )
