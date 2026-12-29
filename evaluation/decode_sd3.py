"""Decode SD3 benchmark tensors using only raw bfloat storage, never pickle."""

import csv
import io
import struct
import zipfile
import zlib
from pathlib import Path

import torch
from diffusers import AutoencoderTiny
from PIL import Image

ROOT = Path(".venv")
OUT = ROOT / "sd3"


def tensors(blob):
    pos = 0
    while blob[pos : pos + 4] == b"PK\x03\x04":
        crc, size, _, n, extra = struct.unpack_from("<IIIHH", blob, pos + 14)
        name = blob[pos + 30 : pos + 30 + n].decode()
        start = pos + 30 + n + extra
        pos = start + size
        if pos > len(blob):
            break
        if not name.endswith(".pt"):
            continue
        idx = int(Path(name).stem)
        raw = zlib.decompress(blob[start:pos], -15)
        assert zlib.crc32(raw) == crc
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            storage = bytearray(archive.read(f"{idx}/data/0"))
            assert archive.read(f"{idx}/byteorder") == b"little"
        yield idx, torch.frombuffer(storage, dtype=torch.bfloat16).reshape(1, 16, 60, 104).float()


@torch.inference_mode()
def main():
    torch.set_num_threads(3)
    OUT.mkdir(exist_ok=True)
    model = AutoencoderTiny.from_pretrained(str(ROOT / "weights/tiny"), local_files_only=True).eval()
    with (ROOT / "cases.csv").open(encoding="utf-8") as stream:
        labels = {int(row["id"]): row for row in csv.DictReader(stream)}
    ids = []
    for idx, latent in tensors((ROOT / "partial.bin").read_bytes()):
        if idx not in labels or not labels[idx]["text"].strip():
            continue
        path = OUT / f"{idx}.png"
        if not path.exists():
            array = model.decode(latent).sample[0].permute(1, 2, 0)
            Image.fromarray(((array + 1) * 127.5).clamp(0, 255).round().byte().numpy()).save(path)
        ids.append(idx)
        if len(ids) % 20 == 0:
            print(len(ids), flush=True)
        if len(ids) == 240:
            break
    (OUT / "ids.txt").write_text("\n".join(map(str, ids)))


if __name__ == "__main__":
    main()
