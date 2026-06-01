# Sticker Printer

Generates printable PDF sheets of numbered stickers for track meets. Configure the paper size, sticker grid, number range (or a CSV of numbers and labels), font, and layout — then print at 100% scale.

## Requirements

Python 3.8+ and two packages:

```
pip install -r requirements.txt
```

## Usage

```
python sticker_printer.py config.yaml
python sticker_printer.py config.yaml --output heat1.pdf
```

The `--output` flag overrides the filename in the config without editing it.

## Configuration

All settings live in a YAML file. `config.yaml` is the provided example. Every section is optional and falls back to a sensible default if omitted.

---

### `output`

```yaml
output: stickers.pdf
```

Name of the generated PDF.

---

### `paper`

```yaml
paper:
  width_in: 8.5
  height_in: 11.0
```

Physical paper dimensions in inches. Default is US Letter.

---

### `stickers`

```yaml
stickers:
  width_in: 4.0
  height_in: 3.333
  columns: 2
  rows: 3
```

Size of each sticker cell and how many fit per page. The tool warns at startup if the grid + margins + gutters exceed the paper dimensions.

---

### `margins` and `gutters`

```yaml
margins:
  top_in: 0.5
  bottom_in: 0.5
  left_in: 0.125
  right_in: 0.125

gutters:
  horizontal_in: 0.25   # space between columns
  vertical_in: 0.0      # space between rows
```

All values are in inches and default to `0` if omitted.

---

### `numbers`

Two modes are supported: an explicit number range, or a CSV file.

**Range mode:**

```yaml
numbers:
  start: 1
  end: 100
  copies: 3
  grouping: consecutive
```

**CSV mode** — when `csv_file` is set, `start`/`end` and `label.text` are ignored:

```yaml
numbers:
  csv_file: athletes.csv
  copies: 2
  grouping: spread
```

The CSV file has no header row. Column 1 is the number (any string), column 2 is the label text:

```
1,Smith
2,Jones
100,Williams
```

**`copies`** — how many times each number is printed. Default `1`.

**`grouping`** controls the order when `copies > 1`:

| Value | Order |
|---|---|
| `consecutive` | `1 1 1  2 2 2  3 3 3` — all copies of a number together (cut-and-stack) |
| `spread` | `1 2 3 … N  1 2 3 … N` — full range repeated each run |

---

### `label`

Optional text printed on every sticker (team name, event, etc.). In CSV mode the label text comes from the CSV instead.

```yaml
label:
  text: "WILDCATS 2026"
  position: top   # top | bottom | left | right | none
```

`left` and `right` rotate the text 90° along the respective edge. The number is always centered in the full sticker cell regardless of label position.

---

### `border`

```yaml
border: true
```

Set to `false` to omit the light grid lines around each cell — useful when printing on pre-cut label sheets.

---

### `font`

**Built-in fonts** (no file path needed):

```yaml
font:
  name: Helvetica-Bold
  number_size: 96    # points; 72pt = 1 inch
  label_size: 14
```

Available built-in names: `Helvetica`, `Helvetica-Bold`, `Helvetica-Oblique`, `Helvetica-BoldOblique`, `Times-Roman`, `Times-Bold`, `Times-Italic`, `Times-BoldItalic`, `Courier`, `Courier-Bold`.

**System TTF/OTF fonts** — set `file` to the full path:

```yaml
font:
  name: Impact          # alias used internally; can be anything
  file: C:\Windows\Fonts\impact.ttf
  number_size: 120
  label_size: 14
```

Windows fonts are in `C:\Windows\Fonts\`. `name` is required when `file` is set.

**Auto horizontal scaling:**

```yaml
font:
  number_max_width_pct: 90   # default
```

If a rendered number is wider than this percentage of the sticker width, it is automatically squeezed horizontally to fit — height is unchanged. Set to `100` to allow numbers to use the full sticker width, or lower to keep more padding. Default is `90`.
