"""Build a local, self-contained review page from the unchanged PNG outputs."""

import argparse
import base64
import html
import json
from pathlib import Path

ROOT = Path(".venv")
RESULTS = Path("evaluation")


def image(path, title, row):
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    caption = f"Score {row['score']}  ·  {row['status'].replace('_', ' ')}"
    if "pixels" in row:
        caption += f"  ·  {row['pixels']:,} pixels changed"
    return f"""<figure><h3>{title}</h3>
    <img loading="lazy" alt="{title}" src="data:image/png;base64,{data}">
    <figcaption>{caption}</figcaption>
    <p>OCR <bdi>{html.escape(row["read"]) or "∅"}</bdi></p></figure>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare", action="store_true")
    compare = parser.parse_args().compare
    scores = {r["id"]: r for r in json.loads((RESULTS / "baseline/scores.json").read_text())}
    repairs = json.loads((RESULTS / "baseline/repairs.json").read_text())
    report = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>TAGAN | Visual comparison</title>
    <style>
    *{box-sizing:border-box}body{background:#f4f6f7;color:#162b34;margin:3vw;font:16px/1.5 system-ui}
    h1{font-size:clamp(28px,4vw,56px);letter-spacing:-.045em;margin:0}
    h2{letter-spacing:-.02em;font-size:23px;margin:1.6em 0 .5em}
    h3,figcaption,p{margin:10px 14px}header p{margin-left:0;max-width:74ch}
    small,h3{font:700 13px/1.5 system-ui;letter-spacing:.06em;text-transform:uppercase;color:#006353}
    section{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
    figure{margin:0;background:white;border:1px solid #d3dcdf;border-radius:10px;overflow-wrap:anywhere}
    img{display:block;width:100%;height:auto;cursor:zoom-in}
    figcaption{color:#47626e;font-size:14px}
    bdi{font:14px monospace}dialog{padding:0;border:0;max-width:96vw}dialog::backdrop{background:#102433d9}
    dialog img{cursor:zoom-out;max-height:92vh;object-fit:contain}
    @media(max-width:860px){section{grid-template-columns:1fr}}
    </style><header><small>TAGAN / Stable Diffusion 3</small><h1>Visual repair review</h1>
    <p>First 16 images in archive order. Click any image for a larger view. Each heading gives the intended text.
    Scores come from TAGAN. Inspect the artwork and lettering even when a score improves.</p></header>
    <dialog><img alt="Selected image"></dialog>"""
    ]
    if compare:
        after = {r["id"]: r for r in json.loads((RESULTS / "after/repairs.json").read_text())}
        screen = json.loads((RESULTS / "after/screen.json").read_text())
        report.append("<h2>Accepted corrections from the full set</h2>")
        for record in screen:
            if record["decision"] != "accepted":
                continue
            key = record["id"]
            report.append(f"<h3>#{key} &nbsp; {html.escape(scores[key]['target'])}</h3><section>")
            report.append(image(ROOT / "sd3" / f"{key}.png", "Original", scores[key]))
            report.append(image(ROOT / "after/screen" / f"{key}.png", "Guarded repair", record))
            report.append("</section>")
        report.append("""<h2>Same 16 cases before and after safeguards</h2>
        <p>Switch modes to compare the original repair with the guarded result.</p>
        <label>Rendering mode <select onchange="document.body.dataset.mode=this.value">
        <option value="standard">Standard</option><option value="inpaint">Inpainting</option>
        </select></label><style>body:not([data-mode=inpaint]) .inpaint,body[data-mode=inpaint] .standard{display:none}
        select{font:inherit;padding:6px}</style>""")
    for row in repairs:
        key = row["id"]
        report.append(f"<h2><small>#{key}</small> &nbsp;{html.escape(row['target'])}</h2><section>")
        report.append(image(ROOT / "sd3" / f"{key}.png", "Original", scores[key]))
        for mode in ("standard", "inpaint"):
            if compare:
                result = after[key][mode]
                report.append(
                    f'<div class="{mode}">'
                    + image(ROOT / "repairs" / f"{key}-{mode}.png", "Previous repair", row[mode])
                    + "</div>"
                )
                report.append(
                    f'<div class="{mode}">'
                    + image(
                        ROOT / "after/repairs" / f"{key}-{mode}.png",
                        "Current / " + result["decision"],
                        result,
                    )
                    + "</div>"
                )
            else:
                report.append(image(ROOT / "repairs" / f"{key}-{mode}.png", mode, row[mode]))
        report.append("</section>")
    report.append("""<script>
    const modal=document.querySelector('dialog');
    document.querySelectorAll('figure img').forEach(im=>im.onclick=()=>{
      modal.firstElementChild.src=im.src;modal.showModal();
    });modal.onclick=()=>modal.close();
    </script></html>""")
    filename = "guarded-review.html" if compare else "visual-review.html"
    (ROOT / filename).write_text("\n".join(report), encoding="utf-8")


if __name__ == "__main__":
    main()
