from __future__ import annotations

import argparse
from pathlib import Path

from bgremover.core import default_output_path, remove_background

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Remove the background from a JPEG or PNG and write a transparent PNG."
    )
    parser.add_argument("input", type=Path, help="Path to the input JPG, JPEG, or PNG image")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Path to the output PNG file. Defaults to <input-stem>-nobg.png",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_path = args.output or default_output_path(args.input)
    written_path = remove_background(args.input, output_path)
    print(f"Saved background-removed image to {written_path}")


if __name__ == "__main__":
    main()
