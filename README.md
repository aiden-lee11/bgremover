# bgremover

Remove the background from a JPEG or PNG and save the result as a transparent PNG while preserving the rest of the image.

## Setup

```bash
uv sync
```

## Usage

```bash
uv run bgremover input.jpg
uv run bgremover input.jpeg -o output.png
uv run bgremover input.png -o output.png
uv run bgremover-gui
```

The default output file is `<input-stem>-nobg.png`.

## GUI

Run `uv run bgremover-gui`, then drag a `.jpg`, `.jpeg`, or `.png` into the window or use the file picker. By default the app saves the transparent PNG next to the source image using the same base name, or you can pick a different output folder first.
The GUI uses Qt now, so drag-and-drop works natively instead of depending on `tkdnd`.

## Notes

- The first run may download the segmentation model used by `rembg`.
- Input must be a `.jpg`, `.jpeg`, or `.png`.
- Output must be a `.png`.
