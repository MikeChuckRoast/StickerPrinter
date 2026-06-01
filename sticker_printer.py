#!/usr/bin/env python3
"""
sticker_printer.py — Generate a PDF sheet of numbered stickers from a YAML config.

Usage:
    python sticker_printer.py config.yaml
    python sticker_printer.py config.yaml --output custom_name.pdf
"""

import sys
import csv
import argparse
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Missing dependency: install with  pip install -r requirements.txt")

try:
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError:
    sys.exit("Missing dependency: install with  pip install -r requirements.txt")


# ── Config loading ─────────────────────────────────────────────────────────────

def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    _apply_defaults(cfg)
    return cfg


def _apply_defaults(cfg: dict) -> None:
    cfg.setdefault("output", "stickers.pdf")

    cfg.setdefault("paper", {})
    cfg["paper"].setdefault("width_in", 8.5)
    cfg["paper"].setdefault("height_in", 11.0)

    cfg.setdefault("margins", {})
    cfg["margins"].setdefault("top_in", 0.5)
    cfg["margins"].setdefault("bottom_in", 0.5)
    cfg["margins"].setdefault("left_in", 0.75)
    cfg["margins"].setdefault("right_in", 0.75)

    cfg.setdefault("gutters", {})
    cfg["gutters"].setdefault("horizontal_in", 0.0)
    cfg["gutters"].setdefault("vertical_in", 0.0)

    cfg.setdefault("numbers", {})
    cfg["numbers"].setdefault("csv_file", None)
    cfg["numbers"].setdefault("start", 1)
    cfg["numbers"].setdefault("end", 10)
    cfg["numbers"].setdefault("copies", 1)
    cfg["numbers"].setdefault("grouping", "consecutive")

    cfg.setdefault("label", {})
    cfg["label"].setdefault("text", "")
    cfg["label"].setdefault("position", "none")

    cfg.setdefault("border", True)

    cfg.setdefault("font", {})
    cfg["font"].setdefault("name", "Helvetica-Bold")
    cfg["font"].setdefault("file", None)
    cfg["font"].setdefault("number_size", 96)
    cfg["font"].setdefault("label_size", 16)
    cfg["font"].setdefault("number_max_width_pct", 90)


# ── Validation ─────────────────────────────────────────────────────────────────

def validate_config(cfg: dict) -> None:
    """Validate values and warn if the sticker grid overflows the paper."""
    nums = cfg["numbers"]
    if nums["csv_file"] is None:
        if nums["start"] > nums["end"]:
            sys.exit(f"ERROR: numbers.start ({nums['start']}) is greater than numbers.end ({nums['end']})")
    else:
        csv_path = Path(nums["csv_file"])
        if not csv_path.exists():
            sys.exit(f"ERROR: CSV file not found: {nums['csv_file']}")
    if nums["copies"] < 1:
        sys.exit("ERROR: numbers.copies must be at least 1")
    grouping = nums["grouping"]
    if grouping not in ("consecutive", "spread"):
        sys.exit(f"ERROR: numbers.grouping must be 'consecutive' or 'spread', got {grouping!r}")

    label_pos = cfg["label"]["position"]
    if label_pos not in ("top", "bottom", "left", "right", "none"):
        sys.exit(f"ERROR: label.position must be 'top', 'bottom', 'left', 'right', or 'none', got {label_pos!r}")

    _check_grid_fit(cfg)


def _check_grid_fit(cfg: dict) -> None:
    paper_w = cfg["paper"]["width_in"]
    paper_h = cfg["paper"]["height_in"]
    sticker_w = cfg["stickers"]["width_in"]
    sticker_h = cfg["stickers"]["height_in"]
    cols = cfg["stickers"]["columns"]
    rows = cfg["stickers"]["rows"]
    ml = cfg["margins"]["left_in"]
    mr = cfg["margins"]["right_in"]
    mt = cfg["margins"]["top_in"]
    mb = cfg["margins"]["bottom_in"]
    gx = cfg["gutters"]["horizontal_in"]
    gy = cfg["gutters"]["vertical_in"]

    needed_w = ml + mr + cols * sticker_w + (cols - 1) * gx
    needed_h = mt + mb + rows * sticker_h + (rows - 1) * gy

    if needed_w > paper_w + 1e-6:
        print(
            f"WARNING: Grid width {needed_w:.3f}\" exceeds paper width {paper_w}\". "
            "Stickers will be clipped."
        )
    if needed_h > paper_h + 1e-6:
        print(
            f"WARNING: Grid height {needed_h:.3f}\" exceeds paper height {paper_h}\". "
            "Stickers will be clipped."
        )


# ── Font registration ────────────────────────────────────────────────────────

def _register_font(cfg: dict) -> None:
    """Register a TTF/OTF font file if font.file is set; no-op for built-in fonts."""
    font_file = cfg["font"].get("file")
    if not font_file:
        return
    font_path = Path(font_file)
    if not font_path.exists():
        sys.exit(f"ERROR: Font file not found: {font_file}")
    font_name = cfg["font"]["name"]
    try:
        pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
    except Exception as e:
        sys.exit(f"ERROR: Could not register font '{font_file}': {e}")


# ── Number sequence ────────────────────────────────────────────────────────────

def _apply_copies(pairs: list, copies: int, grouping: str) -> list:
    """Expand a list of (number, label) pairs by copies according to grouping."""
    if grouping == "consecutive":
        return [pair for pair in pairs for _ in range(copies)]
    else:  # spread
        return pairs * copies


def build_sequence(cfg: dict) -> list:
    """Return a list of (number_str, label_str) tuples."""
    nums = cfg["numbers"]
    copies, grouping = nums["copies"], nums["grouping"]

    if nums["csv_file"]:
        pairs = _load_csv_pairs(nums["csv_file"])
    else:
        label_text = cfg["label"]["text"]
        pairs = [(str(n), label_text) for n in range(nums["start"], nums["end"] + 1)]

    return _apply_copies(pairs, copies, grouping)


def _load_csv_pairs(csv_file: str) -> list:
    """Read (number, label) pairs from a CSV file (no header, col0=number, col1=label)."""
    pairs = []
    with open(csv_file, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row:
                continue
            number = row[0].strip()
            label = row[1].strip() if len(row) > 1 else ""
            pairs.append((number, label))
    return pairs


# ── Drawing ────────────────────────────────────────────────────────────────────

def _draw_sticker(c, x_pt, y_pt, w_pt, h_pt, number: str, label_text: str, cfg: dict) -> None:
    """
    Draw one sticker at position (x_pt, y_pt) — bottom-left corner in points.
    ReportLab uses y=0 at the bottom of the page.
    """
    font_name = cfg["font"]["name"]
    number_size = cfg["font"]["number_size"]
    label_size = cfg["font"]["label_size"]
    label_position = cfg["label"]["position"]

    # Light border around sticker cell
    if cfg.get("border", True):
        c.setStrokeColorRGB(0.75, 0.75, 0.75)
        c.setLineWidth(0.5)
        c.rect(x_pt, y_pt, w_pt, h_pt)

    cx = x_pt + w_pt / 2  # horizontal center

    # Number is always centered in the full sticker cell, regardless of label.
    # Digits sit from baseline up to ~cap height (ascent); they have no descenders,
    # so the visual center is baseline + ascent/2. Ignoring descent avoids pulling
    # the baseline too high and making digits appear top-heavy.
    ascent, descent = pdfmetrics.getAscentDescent(font_name, number_size)
    num_baseline = y_pt + h_pt / 2 - ascent / 2
    c.setFont(font_name, number_size)
    c.setFillColorRGB(0, 0, 0)

    # Auto horizontal scaling: shrink wide numbers to fit within the threshold.
    max_width_pct = cfg["font"]["number_max_width_pct"]
    max_num_width = w_pt * max_width_pct / 100.0
    rendered_width = pdfmetrics.stringWidth(str(number), font_name, number_size)
    if rendered_width > max_num_width:
        horiz_scale = (max_num_width / rendered_width) * 100.0
    else:
        horiz_scale = 100.0
    # setHorizScale lives on the text object, not the canvas.
    # Center manually: place x so that scaled_width is centered in the cell.
    scaled_width = rendered_width * horiz_scale / 100.0
    adjusted_cx = x_pt + (w_pt - scaled_width) / 2
    t = c.beginText(adjusted_cx, num_baseline)
    t.setFont(font_name, number_size)
    t.setFillColor(c._fillColorObj)
    t.setHorizScale(horiz_scale)
    t.textOut(str(number))
    c.drawText(t)

    # Label floats at the edge without affecting the number's position
    has_label = bool(label_text) and label_position in ("top", "bottom", "left", "right")
    if has_label:
        c.setFont(font_name, label_size)
        c.setFillColorRGB(0.3, 0.3, 0.3)
        if label_position == "top":
            c.drawCentredString(cx, y_pt + h_pt - label_size * 1.8, label_text)
        elif label_position == "bottom":
            c.drawCentredString(cx, y_pt + label_size * 0.7, label_text)
        elif label_position == "left":
            c.saveState()
            c.translate(x_pt + label_size * 1.2, y_pt + h_pt / 2)
            c.rotate(90)
            c.drawCentredString(0, 0, label_text)
            c.restoreState()
        elif label_position == "right":
            c.saveState()
            c.translate(x_pt + w_pt - label_size * 1.2, y_pt + h_pt / 2)
            c.rotate(-90)
            c.drawCentredString(0, 0, label_text)
            c.restoreState()


def generate_pdf(cfg: dict, output_override: str = None) -> None:
    output = output_override or cfg["output"]

    paper_w_pt = cfg["paper"]["width_in"] * inch
    paper_h_pt = cfg["paper"]["height_in"] * inch
    sticker_w_pt = cfg["stickers"]["width_in"] * inch
    sticker_h_pt = cfg["stickers"]["height_in"] * inch
    cols = cfg["stickers"]["columns"]
    rows = cfg["stickers"]["rows"]
    ml = cfg["margins"]["left_in"] * inch
    mt = cfg["margins"]["top_in"] * inch
    gx = cfg["gutters"]["horizontal_in"] * inch
    gy = cfg["gutters"]["vertical_in"] * inch

    _register_font(cfg)
    sequence = build_sequence(cfg)  # list of (number_str, label_str)
    per_page = cols * rows

    c = canvas.Canvas(output, pagesize=(paper_w_pt, paper_h_pt))

    for page_start in range(0, len(sequence), per_page):
        page_items = sequence[page_start : page_start + per_page]

        for cell_idx, (number, label_text) in enumerate(page_items):
            col = cell_idx % cols
            row = cell_idx // cols  # 0 = topmost row

            x_pt = ml + col * (sticker_w_pt + gx)
            # ReportLab y origin is bottom-left; row 0 is visually at top
            y_pt = paper_h_pt - mt - (row + 1) * sticker_h_pt - row * gy

            _draw_sticker(c, x_pt, y_pt, sticker_w_pt, sticker_h_pt, number, label_text, cfg)

        c.showPage()

    c.save()

    total = len(sequence)
    pages = (total + per_page - 1) // per_page
    print(f"Wrote '{output}': {total} stickers, {pages} page(s).")


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Generate a PDF of numbered track-meet stickers from a YAML config."
    )
    parser.add_argument("config", help="Path to YAML config file")
    parser.add_argument(
        "--output", "-o", default=None,
        help="Override the output PDF filename from the config"
    )
    args = parser.parse_args()

    if not Path(args.config).exists():
        sys.exit(f"ERROR: Config file not found: {args.config}")

    cfg = load_config(args.config)
    validate_config(cfg)
    generate_pdf(cfg, output_override=args.output)


if __name__ == "__main__":
    main()
