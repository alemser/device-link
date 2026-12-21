"""Masks for the restore guide's colour preview (docs/restore-guide/paint.js).

For each of the owner's photos in docs/restore-guide/paint/, writes mask-<photo>.png: red is how much of a
pixel is a paintable surface (cabinet, control knob cover, deck), green is the surface group times 80 (a
group has its own reference colour in paint.js: a face lit by a different light is its own group).

The surfaces are found by Segment Anything 2 from the points in paint_masks.json, never by colour tests:
  "pts": [[x, y, 1 or 0], ...]   points on the surface (1) and off it (0), in the photo's own pixels
  "poly": [[x, y], ...]          an outline drawn by hand, where the model cannot tell (a blurred face)
  "sub": true                    the part is taken out of what came before it (platter, keys, labels)
  "grow": n                      a taken-out part is widened by n pixels (default 2)
  "group": n                     the surface group (default 0)
Parts are applied in the order they are written.

Needs: pip install ultralytics pillow numpy (the model, sam2.1_l.pt, is downloaded on first use, 430 MB).

    python3 devices/sl3/tools/paint_masks.py [--preview DIR] [photo ...]

--preview writes pv-<photo>.jpg there: the photo in four colours, to be looked at before a mask is kept.
"""
import json
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
PAINT = HERE.parent / "docs" / "restore-guide" / "paint"
PREVIEW_COLOURS = ["#1f2f4f", "#b3202a", "#e8dfc8", "#111214"]


def lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def part_mask(model, path, size, part):
    """The pixels of one part, or None when the model found nothing."""
    width, height = size
    if "poly" in part:
        canvas = Image.new("L", size, 0)
        ImageDraw.Draw(canvas).polygon([tuple(q) for q in part["poly"]], fill=255)
        return np.asarray(canvas) > 0
    points = [[p[0], p[1]] for p in part["pts"]]
    labels = [p[2] for p in part["pts"]]
    result = model(str(path), points=[points], labels=[labels], verbose=False)[0]
    if result.masks is None or len(result.masks.data) == 0:
        return None
    mask = result.masks.data[0].cpu().numpy().astype(bool)
    if mask.shape != (height, width):
        mask = np.asarray(Image.fromarray(mask).resize(size))
    return mask


def photo_mask(model, name, parts):
    path = PAINT / f"{name}.jpg"
    image = Image.open(path).convert("RGB")
    size = image.size
    total = np.zeros(size[::-1], bool)
    group = np.zeros(size[::-1], np.uint8)
    for key, part in parts.items():
        mask = part_mask(model, path, size, part)
        if mask is None:
            print(f"  {name}/{key}: nothing found, left out")
            continue
        if part.get("sub"):
            grow = part.get("grow", 2)
            wide = Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * grow + 1))
            total &= ~(np.asarray(wide) > 0)
        else:
            total |= mask
            group[mask] = part.get("group", 0)
    alpha = Image.fromarray((total * 255).astype(np.uint8))
    alpha = alpha.filter(ImageFilter.MedianFilter(11)).filter(ImageFilter.GaussianBlur(1.2))
    return image, alpha, group


def preview(image, alpha, group, out):
    """What paint.js draws, in four colours, for a look before the mask is kept."""
    width, height = image.size
    pixels = lin(np.asarray(image) / 255.0)
    a = np.asarray(alpha) / 255.0
    lum = pixels @ np.array([0.2126, 0.7152, 0.0722])
    ref = np.ones((height, width, 3))
    for g in np.unique(group[a > 0.9]):
        inside = (a > 0.9) & (group == g)
        level = lum[inside]
        lit = (level >= np.percentile(level, 70)) & (level <= np.percentile(level, 95))
        ref[group == g] = pixels[inside][lit].mean(axis=0)
    sheet = Image.new("RGB", (width * 2, height * 2))
    for i, colour in enumerate(PREVIEW_COLOURS):
        target = lin(np.array([int(colour[j:j + 2], 16) for j in (1, 3, 5)]) / 255.0)
        light = pixels / ref
        painted = (target * np.minimum(light, 1.0) + 0.035 * np.minimum(light, 1.5)
                   + np.maximum(light - 1.0, 0) * 0.35 * ref.mean(-1, keepdims=True) * (0.4 + 0.6 * (1 - target)))
        mixed = pixels * (1 - a[..., None]) + painted * a[..., None]
        sheet.paste(Image.fromarray((srgb(mixed) * 255).astype(np.uint8)), ((i % 2) * width, (i // 2) * height))
    sheet.resize((1600, int(1600 * height / width))).save(out, quality=86)


def main(argv):
    preview_dir = None
    if "--preview" in argv:
        i = argv.index("--preview")
        preview_dir = pathlib.Path(argv[i + 1])
        preview_dir.mkdir(parents=True, exist_ok=True)
        argv = argv[:i] + argv[i + 2:]
    spec = json.loads((HERE / "paint_masks.json").read_text())
    names = argv or list(spec)
    from ultralytics import SAM  # here, so that --help and a bad photo name cost nothing
    model = SAM("sam2.1_l.pt")
    for name in names:
        image, alpha, group = photo_mask(model, name, spec[name])
        blank = Image.new("L", image.size, 0)
        Image.merge("RGB", [alpha, Image.fromarray(group * 80), blank]).save(PAINT / f"mask-{name}.png")
        print(f"{name}: {np.asarray(alpha).mean() / 255:.1%} of the photo is paintable")
        if preview_dir:
            preview(image, alpha, group, preview_dir / f"pv-{name}.jpg")


if __name__ == "__main__":
    main(sys.argv[1:])
