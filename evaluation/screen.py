"""Screen all 240 fresh source reports and run full QA for every proposed edit."""

import json
from pathlib import Path

from evaluation.generated import ROOT, SRC, compare, observe
from tagan.auto_fix.engine import AutoFixEngine


def main():
    import torch

    torch.set_num_threads(3)
    engine = AutoFixEngine()
    records = []
    output = ROOT / "after" / "screen"
    output.mkdir(parents=True, exist_ok=True)
    for row in json.loads(Path("evaluation/after/scores.json").read_text()):
        key = row["id"]
        image = SRC / f"{key}.png"
        report = json.loads((ROOT / "after/scores" / f"{key}.report").read_text())
        assert Path(report["image_path"]) == image.resolve()
        _, _, _, proposed, skipped = engine.propose(image, ".png", report, None, None, False)
        entry = dict(id=key, decision="unchanged", skipped=skipped)
        if proposed:
            dest = output / image.name
            result = engine.fix(
                image=str(image),
                prompt=report["prompt"],
                output_path=str(dest),
                enable_vlm_fallback=False,
                overwrite=True,
            )
            validation = result["report"]["final_validation"]
            details = result["report"]["phase_4_report"]
            entry.update(observe(validation, row["target"]))
            entry.update(compare(image, result))
            entry.update(decision=details["decision"], rejected=details["rejection_reasons"])
            print(entry, flush=True)
        records.append(entry)
    Path("evaluation/after/screen.json").write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
