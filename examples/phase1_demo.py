"""Run TAGAN Phase 1 Creative QA from the command line."""

from __future__ import annotations

import argparse
import json

from tagan import analyze_creative


def main() -> None:
    parser = argparse.ArgumentParser(description="TAGAN Phase 1 Creative QA demo")
    parser.add_argument("--image-path", required=True, help="Path to the image to analyze")
    parser.add_argument("--prompt", required=True, help="Original generation prompt")
    parser.add_argument(
        "--rules-path",
        default=None,
        help="Optional JSON file with approved_text, forbidden_text, required_text, disclaimers, and formatting rules",
    )
    args = parser.parse_args()

    report = analyze_creative(
        image_path=args.image_path,
        prompt=args.prompt,
        rules_path=args.rules_path,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
