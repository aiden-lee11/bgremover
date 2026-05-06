from __future__ import annotations

from pathlib import Path

from PIL import Image
from rembg import remove

SUPPORTED_INPUT_SUFFIXES = {".jpg", ".jpeg", ".png"}


def default_output_path(input_path: Path) -> Path:
    return input_path.with_name(f"{input_path.stem}-nobg.png")


def remove_background(input_path: Path, output_path: Path) -> Path:
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if input_path.suffix.lower() not in SUPPORTED_INPUT_SUFFIXES:
        raise ValueError("Input file must be a .jpg, .jpeg, or .png image")
    if output_path.suffix.lower() != ".png":
        raise ValueError("Output file must use a .png extension")

    input_bytes = input_path.read_bytes()
    output_bytes = remove(input_bytes)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(input_path) as source_image:
        save_kwargs = {}
        if "dpi" in source_image.info:
            save_kwargs["dpi"] = source_image.info["dpi"]

    output_path.write_bytes(output_bytes)
    with Image.open(output_path) as result_image:
        result_image.save(output_path, format="PNG", **save_kwargs)

    return output_path
