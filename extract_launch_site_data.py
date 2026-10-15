"""Extract launch/landing site tables from SHV/FSVL "Fluggebiet" poster PDFs.

Usage:
    python extract_launch_site_data.py [PDF_OR_DIR ...] [-o OUTDIR]

Without arguments, all PDFs in ./launch-site-files (next to this script) are processed.
Writes OUTDIR/sites.json plus one CSV per table type (startplaetze.csv, landeplaetze.csv).

The posters come in several layouts (German/French/Italian, right- or left-aligned row
labels, with or without grid lines, tables side by side, launch and landing sites mixed in
one table). Most tables have a "Name" / "Nom" / "Nome" row label with one site per column,
which is used as the anchor; single-site tables without one are titled with the site name.
PDFs without a text layer (scanned or outlined text) are reported and skipped.
"""

import argparse
import csv
import ctypes
import json
import logging
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw
from PIL import ImageStat

# Harmless "Cannot set gray non-stroke color" noise from the InDesign exports.
logging.getLogger("pdfminer").setLevel(logging.ERROR)

HERE = Path(__file__).resolve().parent
KINDS = ("startplaetze", "landeplaetze")

NAME_LABEL = re.compile(r"(Name|Nom|Nome)\s*[:/]?", re.I)
KIND_HEADINGS = {
    "startplaetze": re.compile(r"^(?:\w{1,2}[:.])?(Startpl|D[ée]collages?|Decoll)", re.I),
    "landeplaetze": re.compile(r"^(?:\w{1,2}[:.])?(Landepl|Notlandepl|Atterrissages?|Atterragg)", re.I),
}

# Normalized field name -> label keywords (DE / FR / IT), matched against the start of the label.
FIELDS = {
    "name": ["name", "nom", "nome"],
    "category": ["kategorie", "catégorie", "categorie", "categoria", "typ", "type", "fluggerät"],
    "coordinates": ["koordina", "coordonnées", "coordonnees", "coordinate", "wgs"],
    "altitude": ["höhe", "altitude", "altitudine", "höhenlage"],
    "access": ["zugang", "zufahrt", "anreise", "acc", "zustieg", "erreichbarkeit"],
    "difficulty": ["schwierigkeit", "difficulté", "difficulte", "difficoltà", "difficolta"],
    "wind": ["windrichtung", "startrichtung", "orientation", "direction", "direzione",
             "orientamento", "exposition", "ausrichtung", "direz", "wind"],
    "remarks": ["besonderes", "besonderheit", "bemerkung", "hinweis", "particularit",
                "remarque", "particolarit", "osservazion", "note"],
    "active": ["aktiv", "betriebszeit", "saison", "période", "periode", "periodo", "ouverture",
               "horaire", "orario", "actif", "attivo"],
    "restrictions": ["einschränkung", "restriction", "restrizion", "limitation"],
    "landing_pattern": ["landevolte", "landeanflug", "landerichtung", "volte", "approche"],
    "hazards": ["gefahr", "danger", "pericol"],
    "rules": ["regeln", "règles", "regole"],
}

CATEGORY_LINE = re.compile(
    r"^\s*((Parapente|Parapendio|Delta|Deltaplano|Gleitschirm|Hängegleiter|GS|HG)\s*([+/,&;]|und|et|e)?\s*)+$",
    re.I)
DEC_COORD = re.compile(r"(\d{1,2}[.,]\d{3,})\s*°?\s*[NE]?\s*[,/;]?\s*(\d{1,2}[.,]\d{3,})")
DMS_PART = r"(\d{1,2})\s*°\s*[´']?\s*(\d{1,2})\s*['‘’′´]\s*(\d{1,2}(?:[.,]\d+)?)?"
DMS_COORD = re.compile(DMS_PART + r".*?" + DMS_PART)
LV_COORD = re.compile(r"\b([12]?['’ ]?\d{3}['’ ]?\d{3})(?:\.\d+)?\s*[/,;]\s*([12]?['’ ]?\d{3}['’ ]?\d{3})\b")


# ---------------------------------------------------------------- word helpers


def pdfium_text_objects(path, page_index):
    """(box, text, clipped) of every text object; box in top-down page coordinates.

    `clipped` is True when the object lies entirely outside its clip path. Some posters carry
    an older copy of the table that is clipped away; pdfplumber reports its words anyway.
    """
    doc = pdfium.PdfDocument(path)
    page = doc[page_index]
    textpage = page.get_textpage()
    height = page.get_height()
    out = []
    for obj in page.get_objects(max_depth=8):
        if obj.type != pdfium_raw.FPDF_PAGEOBJ_TEXT:
            continue
        n = pdfium_raw.FPDFTextObj_GetText(obj.raw, textpage.raw, None, 0)
        buf = (ctypes.c_ushort * max(n, 1))()
        pdfium_raw.FPDFTextObj_GetText(obj.raw, textpage.raw, buf, n)
        text = bytes(buf).decode("utf-16-le", errors="ignore").rstrip("\x00")
        left, bottom, right, top = obj.get_bounds()
        clips = []
        clip = pdfium_raw.FPDFPageObj_GetClipPath(obj.raw)
        for i in range(pdfium_raw.FPDFClipPath_CountPaths(clip) if clip else 0):
            pts = []
            for j in range(pdfium_raw.FPDFClipPath_CountPathSegments(clip, i)):
                seg = pdfium_raw.FPDFClipPath_GetPathSegment(clip, i, j)
                x, y = ctypes.c_float(), ctypes.c_float()
                pdfium_raw.FPDFPathSegment_GetPoint(seg, x, y)
                pts.append((x.value, y.value))
            if pts:
                clips.append((min(p[0] for p in pts), min(p[1] for p in pts),
                              max(p[0] for p in pts), max(p[1] for p in pts)))
        clipped = bool(clips) and not any(
            left < c[2] and right > c[0] and bottom < c[3] and top > c[1] for c in clips)
        out.append(((left, height - top, right, height - bottom), text, clipped))
    textpage.close()
    page.close()
    doc.close()
    return out


def is_clipped(word, text_objects):
    """Word comes only from clipped-away text objects (and from no visible one)."""
    cx, cy = (word["x0"] + word["x1"]) / 2, (word["top"] + word["bottom"]) / 2
    hits = [clipped for (x0, y0, x1, y1), text, clipped in text_objects
            if x0 - 1 <= cx <= x1 + 1 and y0 - 1 <= cy <= y1 + 1 and word["text"][:4] in text]
    return bool(hits) and all(hits)


def visible_words(page, text_objects=()):
    """Words actually drawn on the page.

    Several posters embed the map as a PDF whose own text layer (labels, legends, even a
    stray "Name") is clipped away or covered. pdfplumber still reports it, so render the
    page and drop words whose bounding box is a flat, empty area.
    """
    words = page.extract_words(extra_attrs=["fontname", "size"])
    for i, w in enumerate(words):
        w["order"] = i
        w["text"] = unicodedata.normalize("NFC", decode_cids(w["text"]))
    scale = max(1.0, 1200 / page.width)
    img = page.to_image(resolution=72 * scale).original.convert("L")
    seen, shown = Counter(), Counter()
    for w in words:
        box = [int(w["x0"] * scale), int(w["top"] * scale),
               int(w["x1"] * scale) + 1, int(w["bottom"] * scale) + 1]
        w["shown"] = box[2] > box[0] and box[3] > box[1] and ImageStat.Stat(img.crop(box)).stddev[0] > 6
        seen[w["fontname"]] += 1
        shown[w["fontname"]] += w["shown"]
    # A font that is mostly invisible belongs to a hidden layer: drop all of its words, also
    # the ones that happen to sit on top of visible content.
    hidden_fonts = {f for f in seen if seen[f] >= 5 and shown[f] / seen[f] < 0.75}
    words = [w for w in words if w["shown"] and w["upright"] and w["fontname"] not in hidden_fonts
             and not is_clipped(w, text_objects)]
    # Of two overlapping words keep the longer one: the other is a duplicate or a pictogram.
    out = []
    for w in words:
        clash = [o for o in out if overlap(o, w) >= 0.5]
        if any(len(o["text"]) > len(w["text"]) for o in clash):
            continue
        out = [o for o in out if o not in clash]
        out.append(w)
    return out


def overlap(a, b):
    """Overlapping share of the smaller of two word boxes."""
    dx = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    dy = min(a["bottom"], b["bottom"]) - max(a["top"], b["top"])
    if dx <= 0 or dy <= 0:
        return 0.0
    area = min((a["x1"] - a["x0"]) * (a["bottom"] - a["top"]), (b["x1"] - b["x0"]) * (b["bottom"] - b["top"]))
    return dx * dy / area if area > 0 else 0.0


# Some Ticino posters use a font without a Unicode map; its glyph ids follow the standard
# TrueType order (ASCII - 29) plus a few accented letters and ligatures.
CID_EXTRA = {104: "Ü", 106: "à", 108: "ä", 124: "ö", 129: "ü", 191: "fi", 192: "fl"}


def decode_cids(text):
    def char(m):
        n = int(m[1])
        return chr(n + 29) if 3 <= n <= 93 else CID_EXTRA.get(n, "")
    return re.sub(r"\(cid:(\d+)\)", char, text)


def lines_of(words, tol=None):
    """Group words into text lines (sorted top to bottom, words left to right)."""
    lines = []
    for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
        t = tol if tol is not None else w["size"] * 0.4
        for ln in lines:
            if abs(ln[0]["top"] - w["top"]) <= t:
                ln.append(w)
                break
        else:
            lines.append([w])
    return [sorted(ln, key=lambda w: w["x0"]) for ln in lines]


def join_lines(lines):
    """Join wrapped cell lines, undoing end-of-line hyphenation ("Wasser-" + "auen")."""
    out = ""
    for line in lines:
        if out.endswith("-") and line[:1].islower():
            out = out[:-1] + line
        else:
            out = f"{out} {line}".strip()
    return out


def text_of(words):
    return join_lines(" ".join(w["text"] for w in ln) for ln in lines_of(words))


def font_family(w):
    name = re.split(r"[-,]", w["fontname"].split("+")[-1])[0]
    name = re.sub(r"(MT|PS|Std|Pro|Fett|Standard|Bold)$", "", name)
    return "Arial" if name == "Helvetica" else name  # metric twins, mixed in some posters


# ---------------------------------------------------------------- table detection


def find_anchors(words):
    """"Name"-style row labels, merging bilingual variants ("Name Nom", or stacked)."""
    hits = [w for w in words if NAME_LABEL.fullmatch(w["text"])]
    anchors = []
    for w in sorted(hits, key=lambda w: (w["top"], w["x0"])):
        for a in anchors:
            same_line = abs(a["top"] - w["top"]) < 3 and 0 <= w["x0"] - a["x1"] < 3 * w["size"]
            stacked = 0 < w["top"] - a["top"] < 1.6 * w["size"] and abs(a["x1"] - w["x1"]) < 3
            if same_line or stacked:
                a.update(x0=min(a["x0"], w["x0"]), x1=max(a["x1"], w["x1"]),
                         bottom=max(a["bottom"], w["bottom"]), text=f"{a['text']} {w['text']}")
                break
        else:
            anchors.append(dict(w))
    return anchors


def label_lines(anchor, words, value_x):
    """Row labels below the anchor, aligned with it on the left or on the right."""
    size = anchor["size"]
    out = []
    for ln in lines_of([w for w in words if w["top"] >= anchor["top"] - 2 and w["x1"] < value_x - 2]):
        right = [i for i, w in enumerate(ln) if abs(w["x1"] - anchor["x1"]) < 4]
        left = [i for i, w in enumerate(ln) if abs(w["x0"] - anchor["x0"]) < 4]
        if right:
            i = right[-1]
            j = i
            while j > 0 and ln[j]["x0"] - ln[j - 1]["x1"] < size:
                j -= 1
            seg = ln[j:i + 1]
        elif left:
            i = left[0]
            j = i
            while j + 1 < len(ln) and ln[j + 1]["x0"] - ln[j]["x1"] < size:
                j += 1
            seg = ln[i:j + 1]
        else:
            continue
        italic = re.search(r"Italic|Oblique", seg[0]["fontname"]) is not None
        if (font_family(seg[0]) == font_family(anchor) and abs(seg[0]["size"] - size) < 0.35 * size
                and italic == (re.search(r"Italic|Oblique", anchor["fontname"]) is not None)):
            out.append(seg)
    return out


def split_columns(name_words, values, size):
    """Column start positions from the Name row: split on wide gaps, or on narrower gaps where
    text in other rows starts at the same x (a column edge)."""
    line_starts = [ln[0]["x0"] for ln in lines_of(values)]
    line_starts += [b["x0"] for ln in lines_of(values) for a, b in zip(ln, ln[1:])
                    if b["x0"] - a["x1"] > 1.2 * size]
    name_words = [w for w in name_words if re.search(r"\w", w["text"])]  # no "●" bullets
    per_line = []
    for line in lines_of(name_words):  # names may wrap onto a second line
        starts = [line[0]["x0"]]
        for a, b in zip(line, line[1:]):
            gap = b["x0"] - a["x1"]
            aligned = sum(abs(x - b["x0"]) < 2 for x in line_starts) >= 2
            if gap > max(1.2 * size, 8) or (gap > 0.4 * size and aligned):
                starts.append(b["x0"])
        per_line.append(starts)
    main = max(per_line, key=len)
    # Columns seen only on another line must line up with text in the rows below.
    found = main + [x for starts in per_line if starts is not main for x in starts
                    if any(abs(x - v) < size for v in line_starts)]
    # Drop starts that fall inside a word of another line, and near-duplicates.
    found = [x for x in found if not any(w["x0"] < x - 2 and w["x1"] > x + 2 for w in name_words)]
    starts = []
    for x in sorted(found):
        if not starts or x - starts[-1] > size:
            starts.append(x)
    return starts


def cell_columns(cell, starts, edges):
    """Text lines of a table row per column.

    Each text line is cut into segments at column starts; a segment running across a column
    start (a merged cell such as "Ganzjährig" under several sites) goes to every column it
    covers.
    """
    n = len(starts)
    out = [[] for _ in range(n)]
    for ln in lines_of(cell):
        segs = [[ln[0]]]
        for prev, w in zip(ln, ln[1:]):
            # Split at a column start only where the gap is wider than a word space.
            if w["x0"] - prev["x1"] > 0.5 * w["size"] and any(
                    prev["x1"] <= x + 1 and w["x0"] >= x - 1 for x in edges[1:-1] + starts[1:]):
                segs.append([w])
            else:
                segs[-1].append(w)
        for seg in segs:
            x0, x1 = seg[0]["x0"], seg[-1]["x1"]
            cols = [j for j in range(n) if edges[j] <= x0 < edges[j + 1]
                    or (x0 < starts[j] - 2 and x1 > starts[j] + 2)]
            for j in cols:
                out[j].append(" ".join(w["text"] for w in seg))
    # Merge segments of the same line that ended up in one column.
    return out


def rules_right_end(page, x0, top, bottom):
    """Right end of the horizontal rules that start at x0 (chained segments), or None."""
    segs = sorted((ln["x0"], ln["x1"]) for ln in page.lines + page.rects
                  if ln["bottom"] - ln["top"] <= 2 and top <= ln["top"] <= bottom and ln["x1"] - ln["x0"] > 5)
    ends = []
    for y_segs in [segs]:
        end = None
        for a, b in y_segs:
            if end is None and a <= x0 + 5 and b > x0:
                end = b
            elif end is not None and a <= end + 3:
                end = max(end, b)
        if end:
            ends.append(end)
    return max(ends, default=None)


def grid_ys(page, x0, x1, top, bottom):
    """y positions of horizontal rules crossing most of the value area of a table."""
    ys = []
    for ln in page.lines + page.rects:
        h = ln["bottom"] - ln["top"]
        if h > 2 or not (top - 4 <= ln["top"] <= bottom + 4):
            continue
        if min(ln["x1"], x1) - max(ln["x0"], x0) > 0.3 * (x1 - x0) or (
            ln["x1"] - ln["x0"] > 20 and x0 - 5 <= ln["x0"] and ln["x1"] <= x1 + 5
        ):
            ys.append(round(ln["top"]))
    return sorted(set(ys))


def is_heading(w, size):
    """Section title: a real word set clearly larger than the table text."""
    return w["size"] > size * 1.15 and len(w["text"]) >= 4 and w["text"][0].isalpha()


def heading_kind(words, y, x0, x1, max_dy, size):
    """Kind named by the nearest heading above y starting in [x0, x1).

    Returns "other" when the nearest heading is something else (e.g. a "Besonderes" box
    that sits next to the table).
    """
    best = None
    for w in words:
        dy = y - w["top"]
        if not (w["bottom"] < y + 1 and dy < max_dy and x0 <= w["x0"] < x1 and w["size"] >= size * 0.95):
            continue
        # Letter-spaced titles come out in pieces ("Déc", "o", "llages"): read on to the right.
        text, right = w["text"], w["x1"]
        for o in sorted((o for o in words if abs(o["top"] - w["top"]) < 2 and o["x0"] > w["x0"]),
                        key=lambda o: o["x0"]):
            if o["x0"] - right > 0.5 * w["size"]:
                break
            text, right = text + o["text"], o["x1"]
        if re.match(r"Start.*Lande|D[ée]coll.*Atterr|Decoll.*Atterr", text, re.I):
            kind = "mixed"  # "Start- und Landeplätze": decide per site
        else:
            kind = next((k for k, rx in KIND_HEADINGS.items() if rx.match(text)), None)
        if kind is None and not is_heading(w, size):
            continue
        if best is None or dy < best[0] - 1:
            best = (dy, kind or "other")
    return best and best[1]


def id_kind(name):
    """Landing sites are lettered ("A", "B2", "C."); launch sites use numbers."""
    return "landeplaetze" if re.match(r"[A-Z]\d?[.:]?(\s|$)", name) else None


def row_bands(rows, ys, size, bottom):
    """Vertical [lo, hi) band of every row: grid rules between labels if present, else label tops."""
    bounds = []
    for i, r in enumerate(rows):
        center = (r["top"] + r["bottom"]) / 2
        if i + 1 < len(rows):
            nxt = rows[i + 1]
            between = [y for y in ys if center < y < (nxt["top"] + nxt["bottom"]) / 2]
            hi = between[0] if between else nxt["top"] - size * 0.5
        else:
            # Last row: the rule under it, if any, else as far as its text goes.
            under = [y for y in ys if center < y <= bottom + 1]
            hi = under[0] if under and ys[0] < rows[0]["bottom"] else bottom
        bounds.append(hi)
    lo = rows[0]["top"] - size * 0.5
    out = []
    for hi in bounds:
        out.append((lo, hi))
        lo = hi
    return out


def normalize_label(label):
    low = label.lower()
    for key, words in FIELDS.items():
        if any(low.startswith(k) for k in words):
            return key
    return label


def titled_anchors(words, anchors):
    """First label rows of single-site tables that have no "Name" row.

    Some posters (Ticino, Werdenberg) title each table with the site instead:
    "1: Decollo Startplatz Parusciana, 1218m" followed by "Categoria", "Coordinate", ...
    """
    out = {}
    for ln in lines_of(words):
        w = ln[0]
        seg = [w]
        for o in ln[1:]:
            if o["x0"] - seg[-1]["x1"] > w["size"] or o["fontname"] != w["fontname"]:
                break
            seg.append(o)
        label = " ".join(o["text"] for o in seg)
        if normalize_label(label) not in FIELDS or normalize_label(label) == "name":
            continue
        title = [o for o in words if is_heading(o, w["size"]) and o["x0"] > seg[-1]["x1"]
                 and 0 < w["top"] - o["bottom"] < 2.5 * w["size"]]
        if not title:
            continue
        # A "title" next to a Name label is just the (larger) Name row of a regular table.
        if any(abs(a["top"] - title[0]["top"]) < a["size"] for a in anchors):
            continue
        # The label must be the first line under the title (otherwise it's a regular table row).
        if any(title[0]["bottom"] <= o["top"] < w["top"] - 1 and o["x1"] > seg[0]["x0"] and o["x0"] < seg[-1]["x1"]
               for o in words):
            continue
        title_line = [o for o in words if abs(o["bottom"] - title[0]["bottom"]) < 0.3 * title[0]["size"]
                      and o["x0"] > seg[-1]["x1"]]
        key = round(title[0]["top"])
        # Only the first label line under a title starts the table.
        if key not in out or w["top"] < out[key]["top"]:
            out[key] = dict(w, x0=seg[0]["x0"], x1=seg[-1]["x1"], text=label,
                            title=text_of(title_line), title_top=min(o["top"] for o in title_line))
    return list(out.values())


def extract_tables(page, words, source):
    """(kind, record) for every site in the tables on this page."""
    anchors = find_anchors(words)
    anchors += titled_anchors(words, anchors)
    sites = []
    for anchor in anchors:
        sites += parse_table(page, words, anchors, anchor, source)
    return sites


def parse_table(page, words, anchors, anchor, source):
    size = anchor["size"]
    titled = "title" in anchor
    name_line = [w for w in words if anchor["top"] - 0.3 * size < (w["top"] + w["bottom"]) / 2
                 < anchor["bottom"] + 0.3 * size and w["x0"] > anchor["x1"] + 2]
    # The value area ends at the next table's label column on the same height.
    others = [a for a in anchors if a is not anchor and a["x0"] > anchor["x1"]
              and abs(a["top"] - anchor["top"]) < 40 * size]
    x_right = min([a["x0"] - 2 for a in others], default=page.width)
    name_line = sorted((w for w in name_line if w["x1"] <= x_right), key=lambda w: w["x0"])
    if not name_line:
        return []
    # Site names share one font size; smaller text on the same line is a caption or similar.
    name_line = [w for w in name_line if abs(w["size"] - name_line[0]["size"]) < 0.12 * name_line[0]["size"]]
    value_x = name_line[0]["x0"]
    if value_x - anchor["x1"] > 25 * size:
        return []
    # Where the table has horizontal rules, it ends where they end (a separate box such as
    # "Hinweise" may continue to the right).
    rule_end = rules_right_end(page, value_x, anchor["top"] - size, anchor["top"] + 6 * size)
    if rule_end and rule_end > value_x + 10 * size:
        x_right = min(x_right, rule_end + 2)
        name_line = [w for w in name_line if w["x1"] <= x_right]

    # Vertical extent: until the next anchor in this label column or a heading.
    below = [a for a in anchors if a["top"] > anchor["bottom"] and abs(a["x1"] - anchor["x1"]) < 6]
    y_end = min([a.get("title_top", a["top"]) - 2 for a in below], default=page.height)
    heading = [w for w in words if anchor["bottom"] < w["top"] < y_end and is_heading(w, size)
               and w["x0"] >= anchor["x0"] - 20 and w["x0"] < min(x_right, name_line[-1]["x1"] + 2 * size)]
    if heading:
        y_end = min(w["top"] - 2 for w in heading)

    zone = [w for w in words if anchor["top"] - size <= w["top"] < y_end]
    labels = label_lines(anchor, zone, value_x)
    labels = [seg for seg in labels if seg[0]["top"] >= anchor["top"] - 2]
    # Stop at the first big vertical gap between labels (end of the table).
    zone_values = sorted(w["top"] for w in zone if value_x - size <= w["x0"] < x_right)
    kept = labels[:1]
    for seg in labels[1:]:
        y0, y1 = kept[-1][0]["top"], seg[0]["top"]
        if y1 - y0 > 9 * size:
            # A long gap is fine while cell text fills it (a tall multi-line cell).
            tops = [y0] + [t for t in zone_values if y0 < t < y1] + [y1]
            if max(b - a for a, b in zip(tops, tops[1:])) > 3 * size:
                break
        kept.append(seg)
    labels = kept
    if not labels:
        return []

    values = [w for w in zone if value_x - size <= w["x0"] and w["x1"] <= x_right + 1]
    # Map pictograms (P, i) overlapping the table: single letters in a font the table text
    # itself doesn't use.
    text_fonts = {w["fontname"] for w in values if len(w["text"]) > 1}
    values = [w for w in values if len(w["text"]) > 1 or w["fontname"] in text_fonts or w in name_line]
    # Last row: follow its text down while lines stay close together, and stop at text that
    # starts left of the value columns (a note or address block below the table).
    last_top = labels[-1][0]["top"]
    outside = [w["top"] for w in zone if w["top"] > last_top + size and w["x1"] < value_x - size
               and w["x0"] < anchor["x0"] - 2 * size]
    stop = min(outside, default=page.height)
    tail = sorted({round(w["top"]) for w in values if last_top <= w["top"] < stop})
    bottom = last_top + size
    for y in tail:
        if y - bottom > 1.2 * size:
            break
        bottom = y + size
    values = [w for w in values if w["top"] < bottom]

    # Merge wrapped labels: a label line right below another with no value on its line, or,
    # in tables with grid rules, with no rule between the two lines.
    ys = grid_ys(page, value_x, x_right, anchor["top"] - size, bottom)
    def ruled(a, b):
        mid_a = (a[0]["top"] + a[0]["bottom"]) / 2
        mid_b = (b[0]["top"] + b[0]["bottom"]) / 2
        return any(mid_a < y < mid_b for y in ys)
    pairs = list(zip(labels, labels[1:]))
    dense_grid = bool(pairs) and sum(ruled(a, b) for a, b in pairs) >= 0.6 * len(pairs)
    rows = []
    for prev, seg in zip([None] + labels, labels):
        top = seg[0]["top"]
        has_value = any(abs(w["top"] - top) < size * 0.5 for w in values)
        wrapped = prev is not None and (not has_value or (dense_grid and not ruled(prev, seg))
                                        or prev[-1]["text"].endswith(("/", "-")))
        if rows and top - rows[-1]["bottom"] < 0.5 * size and wrapped:
            rows[-1]["text"] += " " + text_of(seg)
            rows[-1]["bottom"] = max(w["bottom"] for w in seg)
        else:
            rows.append({"text": text_of(seg), "top": top, "bottom": max(w["bottom"] for w in seg)})
    rows[0]["text"] = anchor["text"]

    bounds = row_bands(rows, ys, size, bottom)
    starts = [value_x] if titled else split_columns(name_line, values, size)
    if len(starts) > 1:
        # Don't let the last column run into unrelated boxes further right (e.g. "Luftraum").
        width = max(b - a for a, b in zip(starts, starts[1:]))
        x_right = min(x_right, starts[-1] + 1.3 * width)
    edges = [s - size * 0.6 for s in starts] + [x_right + 1]
    n = len(starts)
    records = [{"name": anchor["title"]} if titled else {} for _ in range(n)]
    for r, (lo, hi) in zip(rows, bounds):
        cell = [w for w in values if lo <= (w["top"] + w["bottom"]) / 2 < hi]
        if not cell:
            continue
        key = normalize_label(r["text"])
        col_lines = cell_columns(cell, starts, edges)
        if key in ("name", "coordinates") and not any(normalize_label(o["text"]) == "category" for o in rows):
            # Unlabelled category line ("Parapente + Delta") under the name or coordinates.
            for rec, lines in zip(records, col_lines):
                cats = [ln for ln in lines if CATEGORY_LINE.match(ln)]
                if cats and len(cats) < len(lines):
                    rec["category"] = " ".join(cats)
                    lines[:] = [ln for ln in lines if ln not in cats]
        per_col = [join_lines(lines) for lines in col_lines]
        for rec, val in zip(records, per_col):
            # A repeated label (e.g. a table-wide "Besonderes" below the per-site one) adds on.
            if rec.get(key) and val and val != rec[key]:
                val = f"{rec[key]} | {val}"
            rec[key] = val or rec.get(key, "")

    table_kind = heading_kind(words, anchor["top"], anchor["x0"] - 50, x_right, 12 * size, size)
    mixed = table_kind == "mixed"
    if table_kind in ("other", "mixed"):
        table_kind = None
    sites = []
    for j, rec in enumerate(records):
        name = rec.get("name", "")
        col_right = max([w["x1"] for w in name_line if edges[j] <= w["x0"] < edges[j + 1]], default=edges[j + 1])
        col_kind = None if titled else heading_kind(words, anchor["top"], edges[j], min(edges[j + 1], col_right + size),
                                                    4 * size, size)
        if not name or name.endswith(":") or col_kind == "other":  # side notes next to the table
            continue
        kind = ((col_kind if col_kind != "mixed" else None) or id_kind(name) or table_kind
                or ("startplaetze" if re.match(r"\d", name) else None))
        rec["name"] = name.lstrip("●•·▪ ")
        rec.update(parse_coordinates(rec.get("coordinates", "")))
        if kind is None and (mixed or col_kind == "mixed"):
            # "Startplatz / Landeplatz" with a single unnumbered site: it is both.
            sites += [("startplaetze", rec), ("landeplaetze", rec)]
        elif kind is None:
            print(f"warning: {source}: can't tell if {name!r} is a launch or landing site", file=sys.stderr)
        else:
            sites.append((kind, rec))
    return sites


# ---------------------------------------------------------------- coordinates


def lv_to_wgs84(east, north):
    """Swiss LV03/LV95 grid coordinates -> WGS84 (swisstopo approximation, ~1 m)."""
    if east > 2_000_000:
        east, north = east - 2_000_000, north - 1_000_000
    y, x = (east - 600_000) / 1e6, (north - 200_000) / 1e6
    lon = (2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x * x - 0.0436 * y ** 3)
    lat = (16.9023892 + 3.238272 * x - 0.270978 * y * y - 0.002528 * x * x
           - 0.0447 * y * y * x - 0.0140 * x ** 3)
    return round(lat * 100 / 36, 5), round(lon * 100 / 36, 5)


def parse_coordinates(text):
    text = text or ""
    m = DMS_COORD.search(text)
    if m:
        vals = [float((g or "0").replace(",", ".")) for g in m.groups()]
        lat = vals[0] + vals[1] / 60 + vals[2] / 3600
        lon = vals[3] + vals[4] / 60 + vals[5] / 3600
        return {"lat": round(lat, 6), "lon": round(lon, 6)}
    m = DEC_COORD.search(text)
    if m:
        a, b = (float(g.replace(",", ".")) for g in m.groups())
        lat, lon = (a, b) if a > b else (b, a)  # Switzerland: lat ~46-48 > lon ~6-10
        return {"lat": lat, "lon": lon}
    m = LV_COORD.search(text)
    if m:
        a, b = (int(re.sub(r"\D", "", g)) for g in m.groups())
        east, north = max(a, b), min(a, b)
        if 400_000 < east % 1_000_000 < 900_000:
            lat, lon = lv_to_wgs84(east, north)
            return {"lat": lat, "lon": lon}
    return {"lat": None, "lon": None}


# ---------------------------------------------------------------- per file


TITLE = re.compile(r"^(?:Fluggebiet|Atterrissage de |Sites? de vol (?:de |du |des |d['’])?|Site di volo (?:di )?|"
                   r"Sito di volo (?:di )?|Zone de vol (?:de )?)\s*(.+)$", re.I)


def area_name(words):
    lines = lines_of(words)
    for i, ln in enumerate(lines):
        m = TITLE.match(" ".join(w["text"] for w in ln))
        if m:
            name = m[1].strip()
            # Title broken over two lines ("Sites de vol du" / "Raimeux de Grandval").
            if name.lower() in ("du", "de", "des", "di", "d'", "d’", "") and i + 1 < len(lines):
                name = " ".join(w["text"] for w in lines[i + 1])
            return name
    return None


def extract_pdf(path):
    out = {"source": path.name, "fluggebiet": None, "startplaetze": [], "landeplaetze": []}
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages):
            words = visible_words(page, pdfium_text_objects(path, i))
            if not words:
                continue
            out["fluggebiet"] = out["fluggebiet"] or area_name(words)
            for kind, rec in extract_tables(page, words, path.name):
                out[kind].append(rec)
        if not any(page.chars for page in pdf.pages):
            print(f"warning: {path.name}: no text layer (scanned/outlined), needs OCR", file=sys.stderr)
        elif not out["startplaetze"] and not out["landeplaetze"]:
            print(f"warning: {path.name}: no tables found", file=sys.stderr)
    return out


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("inputs", nargs="*", type=Path, default=[HERE / "launch-site-files"],
                    help="PDF files or directories (default: ./launch-site-files)")
    ap.add_argument("-o", "--outdir", type=Path, default=HERE / "output")
    args = ap.parse_args()

    pdfs = []
    for p in args.inputs:
        pdfs.extend(sorted(p.glob("*.pdf")) if p.is_dir() else [p])
    if not pdfs:
        ap.error(f"no PDFs found in {', '.join(map(str, args.inputs))}")

    results = []
    for p in pdfs:
        try:
            results.append(extract_pdf(p))
        except Exception as e:  # keep going on a bad file
            print(f"error: {p.name}: {e!r}", file=sys.stderr)

    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "sites.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    for kind in KINDS:
        rows = [{"source": r["source"], "fluggebiet": r["fluggebiet"], **rec}
                for r in results for rec in r[kind]]
        write_csv(args.outdir / f"{kind}.csv", rows)
    n_s = sum(len(r["startplaetze"]) for r in results)
    n_l = sum(len(r["landeplaetze"]) for r in results)
    print(f"{len(results)} PDFs, {n_s} launch sites, {n_l} landing sites -> {args.outdir}/")


if __name__ == "__main__":
    main()
