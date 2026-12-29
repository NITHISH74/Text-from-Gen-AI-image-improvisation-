"""Check the real model replies against the TAGAN adapter and report contract."""

import argparse
import json
from pathlib import Path

from tagan.core.ocr import OCRResult, extract_text
from tagan.vlm.base_vlm import BaseVLM
from tagan.vlm.vlm_manager import (
    VLMManager,
    _extract_json_object,
    _understanding_from_model_text,
)


class RecordedResponse(BaseVLM):
    """Parse the original response verbatim using TAGAN's production decoder."""

    model_name = "recorded"

    def load_model(self):
        pass

    def analyze_image(self, image_path, prompt=""):
        return _understanding_from_model_text(image_path, prompt, self.output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--after", action="store_true")
    args = parser.parse_args()
    folder = Path("evaluation") / ("after" if args.after else "baseline")
    evidence = {}
    rows = []
    for name in ("florence", "qwen"):
        outputs = json.loads((folder / f"{name}.json").read_text())
        for response in outputs:
            key = response["id"]
            source = Path(".venv/sd3") / f"{key}.png"
            assert source.is_file()
            manager = VLMManager(default_adapter="recorded")
            manager.register_adapter("recorded", RecordedResponse)
            manager.get_adapter().output = response["output"]
            report = manager.analyze(str(source), "")
            empty = OCRResult([], "easyocr", 0.0, True, True)
            if args.after and key not in evidence:
                evidence[key] = extract_text(str(source), small_text=True)
                if evidence[key].error:
                    raise RuntimeError(evidence[key].error)
            merged = manager.merge_ocr_with_vlm(empty, report, verification=evidence.get(key))
            parsed = _extract_json_object(response["output"])
            rows.append(
                dict(
                    model=name,
                    id=key,
                    json_parsed=bool(parsed),
                    merged_text=[x["text"] for x in merged.extracted_text],
                    layout=report["layout"],
                    caption=report["caption"],
                )
            )
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
