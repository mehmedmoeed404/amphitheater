"""
Slice the 4-character warrior sheet into per-character animation strips.

Usage (from the project root):
    python tools/slice_sheet.py path/to/Pixel_Art_Warrior_Sprite_Sheet.png

What it does
  1. The sheet has a checkerboard "transparency" pattern BAKED INTO the pixels
     (it is an RGB image, there is no real alpha). We flood it out.
  2. Finds the 4 rows x 11 frames automatically (the frames are not on a
     perfect grid, so a fixed grid cut would clip limbs).
  3. Re-centres every frame on its body (x) and feet (y) inside one shared
     cell size, so animations never jitter and SPRITE_OFFSET can stay (0, 0).
  4. Writes assets/sprites/<character>/<animation>.png as horizontal strips.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

# ------------------------------------------------------------------ config
CHARACTERS = ["thorfin", "justinian", "belisarius", "constantine"]  # top -> bottom
FRAMES_PER_ROW = 11
SCALE = 0.7  # original figures are ~165px tall; 0.7 -> ~115px (fits a 100px hitbox)

# animation name -> column indices on the sheet (0-based).
# Repeating an index just holds that pose longer.
ANIMATIONS = {
    "idle":   [0, 1, 2, 1],
    "walk":   [2, 3, 4, 3],
    "jump":   [5],
    "attack": [6, 7, 7, 8, 8],   # wind-up, strike, strike, recover, recover
    "block":  [9],
    "hurt":   [10],
}
# The sheet has no death pose, so we topple the "hurt" pose backwards.
DEATH_SOURCE_COL = 10
DEATH_ANGLES = [0, 30, 60, 88]
# ------------------------------------------------------------------------


def remove_background(rgb):
    a = rgb.astype(int)
    mx, mn = a.max(2), a.min(2)
    bgish = ((mx - mn) < 14) & (mn > 190)          # light, colourless = checkerboard
    lab, n = ndi.label(bgish)
    border = set(np.unique(np.concatenate(
        [lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    sizes = ndi.sum(bgish, lab, range(n + 1))
    bg = np.zeros_like(bgish)
    for l in range(1, n + 1):
        if l in border or sizes[l] > 400:
            bg |= lab == l
    fg = ~bg
    fg = ndi.binary_opening(fg, iterations=1)
    fg = ndi.binary_closing(fg, iterations=2)

    # kill bright, colourless fringe pixels left on the sprite edges
    ring = fg & ~ndi.binary_erosion(fg, iterations=2)
    fringe = ring & ((mx - mn) < 22) & (mn > 185)
    return fg & ~fringe


def find_frames(fg):
    lab, n = ndi.label(fg)
    sizes = ndi.sum(fg, lab, range(n + 1))
    objs = [None] + ndi.find_objects(lab)   # objs[label] -> slices
    big = [i for i in range(1, n + 1) if sizes[i] >= 800]
    if len(big) != len(CHARACTERS) * FRAMES_PER_ROW:
        sys.exit(f"Expected {len(CHARACTERS) * FRAMES_PER_ROW} frames, found {len(big)}")

    # merge small fragments (slash effects, sparks) into the nearest big frame
    owner = {i: i for i in big}
    for i in range(1, n + 1):
        if i in owner or sizes[i] < 3:
            continue
        ys, xs = objs[i]
        cy, cx = (ys.start + ys.stop) / 2, (xs.start + xs.stop) / 2
        best, best_d = None, 1e9
        for b in big:
            by, bx = objs[b]
            dy = max(by.start - cy, 0, cy - by.stop)
            dx = max(bx.start - cx, 0, cx - bx.stop)
            d = (dx * dx + dy * dy) ** 0.5
            if d < best_d:
                best, best_d = b, d
        if best_d < 45:
            owner[i] = best

    groups = {b: np.isin(lab, [k for k, v in owner.items() if v == b]) for b in big}
    centers = {b: (objs[b][0].start + objs[b][0].stop) / 2 for b in big}
    order = sorted(big, key=lambda b: centers[b])
    rows = []
    for r in range(len(CHARACTERS)):
        row = order[r * FRAMES_PER_ROW:(r + 1) * FRAMES_PER_ROW]
        row.sort(key=lambda b: objs[b][1].start)
        rows.append([groups[b] for b in row])
    return rows


def crop_frame(rgb, mask):
    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([rgb, (mask * 255).astype(np.uint8)])[y0:y1, x0:x1]
    return Image.fromarray(rgba, "RGBA")


def anchor(img):
    """x = body centre of mass, y = lowest pixel (the feet)."""
    alpha = np.array(img.getchannel("A")) > 20
    ys, xs = np.where(alpha)
    return float(xs.mean()), int(ys.max()) + 1


def scaled(img):
    w, h = img.size
    return img.resize((max(1, round(w * SCALE)), max(1, round(h * SCALE))), Image.LANCZOS)


def main(sheet_path):
    rgb = np.array(Image.open(sheet_path).convert("RGB"))
    fg = remove_background(rgb)
    rows = find_frames(fg)

    # build every frame (idle..hurt + death) per character at final scale
    chars = {}
    for name, row in zip(CHARACTERS, rows):
        raw = [crop_frame(rgb, m) for m in row]
        anims = {k: [raw[i] for i in cols] for k, cols in ANIMATIONS.items()}
        src = raw[DEATH_SOURCE_COL]
        anims["death"] = [
            src.rotate(a, resample=Image.BICUBIC, expand=True) if a else src
            for a in DEATH_ANGLES
        ]
        chars[name] = {k: [scaled(f) for f in v] for k, v in anims.items()}

    # one shared cell size for everything
    half_w = cell_h = 0
    for anims in chars.values():
        for frames in anims.values():
            for f in frames:
                ax, ay = anchor(f)
                half_w = max(half_w, ax, f.width - ax)
                cell_h = max(cell_h, ay)
    half_w, cell_h = int(np.ceil(half_w)) + 2, int(cell_h) + 2
    cell_w = half_w * 2
    print(f"cell size: {cell_w} x {cell_h}")

    out_root = os.path.join("assets", "sprites")
    for name, anims in chars.items():
        folder = os.path.join(out_root, name)
        os.makedirs(folder, exist_ok=True)
        for anim, frames in anims.items():
            strip = Image.new("RGBA", (cell_w * len(frames), cell_h), (0, 0, 0, 0))
            for i, f in enumerate(frames):
                ax, ay = anchor(f)
                strip.paste(f, (i * cell_w + half_w - round(ax), cell_h - ay), f)
            strip.save(os.path.join(folder, f"{anim}.png"))
        print(f"  {name}: " + ", ".join(f"{k}({len(v)})" for k, v in anims.items()))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
