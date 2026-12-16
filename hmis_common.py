"""
hmis_common.py
Shared, reusable rules for building HMIS district-month files.

Every block builder (build_first_block.py for 2014-15..2016-17, and the later
builder for 2017-18..2019-20) must import its rules from here so the stacked
files are built identically. Nothing in this module modifies raw files: they
are only ever opened read-only ("rb").

Contents
  * constants: states, item mapping, column order, schema, NA text
  * month / financial-year conversion, time_index, post, treatment
  * NA / value rules (blank -> NA, -1 -> NA, commas removed, 0 stays 0)
  * district and district_key rules
  * constructed variables (totals, shares, rates)
  * file-format sniffing and HTML workbook reader (rowspan/colspan aware)
  * item extraction with strict code + label matching
  * an independent (regex based) raw-cell reader for spot checks
  * CSV writing / reading and the generic audit checks
"""

import csv
import html
import os
import re
from decimal import Decimal
from html.parser import HTMLParser

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

NA_TEXT = "NA"
BASE_YEAR = 2014                 # time_index = (year - BASE_YEAR) * 12 + month - 3
POLICY_START_MONTH = "2017-06"   # post = 1 from this month on
TREATED_STATES = ("Telangana",)

STATES = ("Telangana", "Andhra Pradesh", "Karnataka", "Maharashtra")
STATE_OUTPUT_STEM = {
    "Telangana": "telangana",
    "Andhra Pradesh": "andhra_pradesh",
    "Karnataka": "karnataka",
    "Maharashtra": "maharashtra",
}

FY_MONTH_NAMES = ("April", "May", "June", "July", "August", "September",
                  "October", "November", "December", "January", "February", "March")
ANNUAL_TOTAL_HEADER = "Total"
TOTAL_CATEGORY = "TOTAL"

# Output column -> (item code, item label), matched exactly (label: case and
# extra whitespace ignored). Only rows with category TOTAL are used.
OUTPUT_ITEMS = (
    ("public_deliveries", "2.2",
     "Deliveries conducted at Public Institutions (Including C-Sections)"),
    ("private_deliveries", "2.3",
     "Deliveries conducted at Private Institutions (Including C-Sections)"),
    ("public_cs", "3.1.5",
     "Total Number of Caesarean (C-Section) deliveries performed at Public facilities "
     "i.e. PHC, CHC, SDH, DH and other State owned public institutions "
     "(sum of items from 3.1.1 to 3.1.4)"),
    ("private_cs", "3.2",
     "No. of C-section deliveries performed at Private facilities"),
    ("home_deliveries", "2.1.1.c",
     "Total number of deliveries conducted at Home and attended by trained or "
     "non-trained SBA (i.e. sum of 2.1.1.a and 2.1.1.b)"),
)

# Items read only for check 5 (component sums). Same strict matching.
CHECK_ITEMS = (
    ("3.1.1", "Number of Caesarean (C-Section) deliveries performed at PHCs (Primary Health Centre)"),
    ("3.1.2", "Number of Caesarean (C-Section) deliveries performed at CHCs (Community Health Centre)"),
    ("3.1.3", "Number of Caesarean (C-Section) deliveries performed at SDHs (Sub-divisional Hospital) "
              "or DHs (District Hospital)"),
    ("3.1.4", "Number of Caesarean (C-Section) deliveries performed at other State owned public institutions"),
    ("2.1.1.a", "Number of deliveries conducted at Home and attended by trained SBA"
                "(i.e. Doctor or Nurse or ANM)"),
    ("2.1.1.b", "Number of deliveries conducted at Home and attended by non trained SBA "
                "(i.e. trained TBA or Relatives etc.)"),
)

# total item code -> component item codes (check 5; never used to compute values)
COMPONENT_RULES = (
    ("3.1.5", ("3.1.1", "3.1.2", "3.1.3", "3.1.4")),
    ("2.1.1.c", ("2.1.1.a", "2.1.1.b")),
)

COUNT_COLUMNS = tuple(c for c, _, _ in OUTPUT_ITEMS)
SHARE_RATE_COLUMNS = ("public_delivery_share", "private_delivery_share",
                      "public_cs_rate", "private_cs_rate")
CONSTRUCTED_COLUMNS = ("total_deliveries",) + SHARE_RATE_COLUMNS + ("treatment", "post", "time_index")

COLUMNS = (
    "state", "district", "district_key", "fy", "month",
    "public_deliveries", "private_deliveries", "public_cs", "private_cs", "home_deliveries",
    "total_deliveries", "public_delivery_share", "private_delivery_share",
    "public_cs_rate", "private_cs_rate", "treatment", "post", "time_index",
)

SCHEMA = {
    "state": "string", "district": "string", "district_key": "string",
    "fy": "string", "month": "string",
    "public_deliveries": "integer", "private_deliveries": "integer",
    "public_cs": "integer", "private_cs": "integer", "home_deliveries": "integer",
    "total_deliveries": "integer",
    "public_delivery_share": "float", "private_delivery_share": "float",
    "public_cs_rate": "float", "private_cs_rate": "float",
    "treatment": "integer", "post": "integer", "time_index": "integer",
}
assert tuple(SCHEMA) == COLUMNS


class StopError(Exception):
    """A rule was violated; processing must stop and the message shown."""


# ---------------------------------------------------------------------------
# Month / financial-year rules
# ---------------------------------------------------------------------------

def fy_from_folder(folder_name):
    """'2014-2015' -> '2014-15'."""
    m = re.fullmatch(r"(\d{4})-(\d{4})", folder_name)
    if not m or int(m.group(2)) != int(m.group(1)) + 1:
        raise StopError(f"Folder name is not a financial year: {folder_name!r}")
    return f"{m.group(1)}-{m.group(2)[-2:]}"


def fy_folder(fy):
    """'2014-15' -> '2014-2015'."""
    y1 = fy_start_year(fy)
    return f"{y1}-{y1 + 1}"


def fy_start_year(fy):
    m = re.fullmatch(r"(\d{4})-(\d{2})", fy)
    if not m:
        raise StopError(f"Bad fy text {fy!r}; expected like 2014-15")
    y1 = int(m.group(1))
    if (y1 + 1) % 100 != int(m.group(2)):
        raise StopError(f"Bad fy text {fy!r}; second year must follow the first")
    return y1


def fy_month(fy, month_name):
    """Financial year + month name -> 'YYYY-MM'. Jan-Mar fall in the second calendar year."""
    idx = FY_MONTH_NAMES.index(month_name)
    y1 = fy_start_year(fy)
    cal_month = (idx + 3) % 12 + 1          # April (idx 0) -> 4 ... March (idx 11) -> 3
    year = y1 if idx <= 8 else y1 + 1       # Jan/Feb/Mar -> second year
    return f"{year:04d}-{cal_month:02d}"


def fy_months(fy):
    return [fy_month(fy, name) for name in FY_MONTH_NAMES]


def parse_month(month):
    m = re.fullmatch(r"(\d{4})-(\d{2})", month)
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise StopError(f"Bad month text {month!r}; expected YYYY-MM")
    return int(m.group(1)), int(m.group(2))


def fy_of_month(month):
    y, m = parse_month(month)
    y1 = y if m >= 4 else y - 1
    return f"{y1}-{(y1 + 1) % 100:02d}"


def time_index(month):
    y, m = parse_month(month)
    return (y - BASE_YEAR) * 12 + m - 3


def post_of_month(month):
    return 1 if time_index(month) >= time_index(POLICY_START_MONTH) else 0


def treatment_of_state(state):
    if state not in STATES:
        raise StopError(f"Unknown state {state!r}")
    return 1 if state in TREATED_STATES else 0


# ---------------------------------------------------------------------------
# NA / value rules
# ---------------------------------------------------------------------------

_INT_RE = re.compile(r"[+-]?\d+")
_INTEGRAL_FLOAT_RE = re.compile(r"[+-]?\d+\.0+")


def parse_count(raw):
    """Raw cell text -> int, or None for NA.

    blank -> NA; -1 -> NA; 0 stays 0; commas removed. Anything that is not a
    whole number raises StopError (never silently turned into NA).
    """
    if raw is None:
        return None
    s = str(raw).replace("\xa0", " ").strip()
    if s == "":
        return None
    s = s.replace(",", "")
    if _INT_RE.fullmatch(s):
        v = int(s)
    elif _INTEGRAL_FLOAT_RE.fullmatch(s):
        v = int(s.split(".")[0])
    else:
        raise StopError(f"Value is not a whole number: {raw!r}")
    return None if v == -1 else v


def is_na(v):
    return v is None


# ---------------------------------------------------------------------------
# District rules
# ---------------------------------------------------------------------------

def clean_district(raw):
    """district = the name in the file, trimmed only."""
    return str(raw).strip()


def district_key(district):
    """Uppercase, trimmed, repeated spaces reduced to one. No other change."""
    return re.sub(r" {2,}", " ", str(district).strip().upper())


def is_non_district_name(name, state):
    """State-total and other aggregate rows that are not districts."""
    low = " ".join(name.lower().split())
    if low in {state.lower(), "total", "grand total", "state total", "all", "all districts"}:
        return True
    return "total" in low.split()


# ---------------------------------------------------------------------------
# Label / code matching
# ---------------------------------------------------------------------------

def normalize_label(s):
    """Ignore only letter case and extra whitespace."""
    return " ".join(str(s).split()).lower()


def normalize_code(raw):
    """Item code as text. A code stored as a number (e.g. 2.2 or 3.2) is turned
    into its shortest text form so it still matches."""
    if isinstance(raw, bool):
        raise StopError(f"Boolean item code {raw!r}")
    if isinstance(raw, int):
        return str(raw)
    if isinstance(raw, float):
        return repr(raw) if not raw.is_integer() else str(int(raw))
    return str(raw).replace("\xa0", " ").strip()


# ---------------------------------------------------------------------------
# Constructed variables
# ---------------------------------------------------------------------------

def na_sum(*values):
    return None if any(v is None for v in values) else sum(values)


def na_ratio(num, den):
    if num is None or den is None or den == 0:
        return None
    return num / den


def build_row(state, district, fy, month, counts):
    """counts: dict with the five COUNT_COLUMNS (int or None)."""
    if fy_of_month(month) != fy:
        raise StopError(f"Month {month} does not belong to fy {fy}")
    row = {
        "state": state,
        "district": district,
        "district_key": district_key(district),
        "fy": fy,
        "month": month,
    }
    for c in COUNT_COLUMNS:
        row[c] = counts[c]
    row.update(constructed_values(row, state, month))
    return row


def constructed_values(row, state, month):
    pub, priv, home = row["public_deliveries"], row["private_deliveries"], row["home_deliveries"]
    total = na_sum(pub, priv, home)
    return {
        "total_deliveries": total,
        "public_delivery_share": na_ratio(pub, total),
        "private_delivery_share": na_ratio(priv, total),
        "public_cs_rate": na_ratio(row["public_cs"], pub),
        "private_cs_rate": na_ratio(row["private_cs"], priv),
        "treatment": treatment_of_state(state),
        "post": post_of_month(month),
        "time_index": time_index(month),
    }


# ---------------------------------------------------------------------------
# CSV writing / reading
# ---------------------------------------------------------------------------

def format_value(value, typ):
    if value is None:
        return NA_TEXT
    if typ == "integer":
        if isinstance(value, bool) or not isinstance(value, int):
            raise StopError(f"Expected integer, got {value!r}")
        return str(value)
    if typ == "float":
        if not isinstance(value, float):
            raise StopError(f"Expected float, got {value!r}")
        # shortest round-trip decimal, never scientific notation, never rounded
        text = format(Decimal(repr(value)), "f")
        return text if "." in text else text + ".0"
    return str(value)


def write_csv(rows, path, columns=COLUMNS, schema=SCHEMA):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(columns)
        for r in rows:
            w.writerow([format_value(r[c], schema.get(c, "string")) for c in columns])


def write_plain_csv(rows, path, columns):
    """Audit tables: None -> NA, everything else str()."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(columns)
        for r in rows:
            w.writerow([NA_TEXT if r.get(c) is None else str(r.get(c)) for c in columns])


def read_csv_text(path):
    """Read a CSV as text only (no type guessing): (header, list of dicts)."""
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh)
        header = next(rd)
        rows = [dict(zip(header, rec)) for rec in rd]
    return header, rows


def parse_typed(text, typ):
    if text == NA_TEXT:
        return None
    if typ == "integer":
        if not re.fullmatch(r"-?\d+", text):
            raise ValueError(f"not an integer: {text!r}")
        return int(text)
    if typ == "float":
        if not re.fullmatch(r"-?\d+\.\d+", text):
            raise ValueError(f"not a float: {text!r}")
        return float(text)
    return text


# ---------------------------------------------------------------------------
# File discovery and format sniffing
# ---------------------------------------------------------------------------

def find_state_file(folder, state):
    """Exactly one file whose name (without extension, trailing digits/spaces
    removed) equals the state name, ignoring case. Hidden files ignored."""
    if not os.path.isdir(folder):
        raise StopError(f"Missing folder: {folder}")
    hits = []
    for name in sorted(os.listdir(folder)):
        if name.startswith(".") or not os.path.isfile(os.path.join(folder, name)):
            continue
        stem = os.path.splitext(name)[0]
        stem = re.sub(r"[\s_\-]*\d*$", "", stem)
        if stem.strip().lower() == state.lower():
            hits.append(os.path.join(folder, name))
    if len(hits) != 1:
        raise StopError(f"Expected exactly one file for {state} in {folder}, found {len(hits)}: {hits}")
    return hits[0]


def sniff_format(path):
    """Detect the real format from the first bytes, ignoring the extension."""
    with open(path, "rb") as fh:
        head = fh.read(4096)
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "ole2_xls"
    if head.startswith(b"PK\x03\x04"):
        return "zip_xlsx"
    probe = head
    if probe.startswith(b"\xef\xbb\xbf"):
        probe = probe[3:]
    low = probe.lstrip().lower()
    if low.startswith(b"<?xml") and b"urn:schemas-microsoft-com:office:spreadsheet" in low:
        return "xml_spreadsheet_2003"
    if low.startswith(b"<html") or low.startswith(b"<!doctype html") or b"<table" in low[:4096] \
            or (low.startswith(b"<?xml") and b"<html" in low):
        return "html"
    return "unknown"


def _html_encoding(raw_bytes):
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    m = re.search(rb"charset\s*=\s*[\"']?([A-Za-z0-9_\-]+)", raw_bytes[:8192])
    return m.group(1).decode("ascii") if m else "utf-8"


# ---------------------------------------------------------------------------
# HTML workbook reader (primary path)
# ---------------------------------------------------------------------------

class _TableHTMLParser(HTMLParser):
    """Collects every <table> as a list of rows of (text, rowspan, colspan).
    Handles cells and rows that are not explicitly closed."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self._stack = []          # open tables (nesting guard)
        self._row = None
        self._cell = None

    def _close_cell(self):
        if self._cell is not None and self._row is not None:
            text, rs, cs = self._cell
            self._row.append(("".join(text), rs, cs))
        self._cell = None

    def _close_row(self):
        self._close_cell()
        if self._row is not None and self._stack:
            self._stack[-1].append(self._row)
        self._row = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table":
            if self._stack:
                raise StopError("Nested <table> found; layout not supported")
            t = []
            self.tables.append(t)
            self._stack.append(t)
        elif tag == "tr":
            self._close_row()
            self._row = []
        elif tag in ("td", "th"):
            if self._row is None:
                self._row = []
            self._close_cell()
            a = {k.lower(): (v or "") for k, v in attrs}
            rs = int(a.get("rowspan", "1") or 1)
            cs = int(a.get("colspan", "1") or 1)
            self._cell = ([], rs, cs)
        elif tag == "br" and self._cell is not None:
            self._cell[0].append(" ")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("td", "th"):
            self._close_cell()
        elif tag == "tr":
            self._close_row()
        elif tag == "table":
            self._close_row()
            if self._stack:
                self._stack.pop()

    def handle_data(self, data):
        if self._cell is not None:
            self._cell[0].append(data)


def expand_spans(rows):
    """Turn rows of (text, rowspan, colspan) into a rectangular-ish grid of
    strings, copying rowspan/colspan text into the covered positions."""
    grid = []
    carry = {}   # col -> [text, remaining_rows]
    for r in rows:
        out = []
        col = 0
        cells = list(r)
        k = 0
        while k < len(cells) or col in carry:
            if col in carry:
                text, left = carry[col]
                out.append(text)
                if left > 1:
                    carry[col][1] = left - 1
                else:
                    del carry[col]
                col += 1
                continue
            text, rs, cs = cells[k]
            k += 1
            for _ in range(cs):
                out.append(text)
                if rs > 1:
                    carry[col] = [text, rs - 1]
                col += 1
        grid.append(out)
    return grid


def read_html_workbook(path):
    """Returns dict(format, encoding, sheets=[{name, grid}], diag={...})."""
    with open(path, "rb") as fh:
        raw = fh.read()
    enc = _html_encoding(raw)
    try:
        text = raw.decode(enc)          # strict: any undecodable byte stops
    except (UnicodeDecodeError, LookupError) as e:
        raise StopError(f"{path}: cannot decode as {enc}: {e}")
    p = _TableHTMLParser()
    p.feed(text)
    p.close()
    names = re.findall(r"<x:Name>(.*?)</x:Name>", text, flags=re.I | re.S)
    sheets = []
    for i, t in enumerate(p.tables):
        name = names[i].strip() if len(names) == len(p.tables) else f"table{i + 1}"
        sheets.append({"name": name, "grid": expand_spans(t), "raw_rows": len(t)})
    titles = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()
              for h in re.findall(r"<h1\b[^>]*>(.*?)</h1>", text, flags=re.I | re.S)]
    diag = {
        "bytes": len(raw),
        "encoding": enc,
        "raw_tr_tags": len(re.findall(r"<tr[\s>]", text, flags=re.I)),
        "raw_table_open": len(re.findall(r"<table[\s>]", text, flags=re.I)),
        "raw_table_close": len(re.findall(r"</table\s*>", text, flags=re.I)),
        "ends_with_html_close": text.rstrip().lower().endswith("</html>"),
        "parsed_rows": sum(len(t) for t in p.tables),
        "titles": titles,
    }
    return {"format": "html", "encoding": enc, "sheets": sheets, "diag": diag}


def read_workbook(path):
    fmt = sniff_format(path)
    if fmt == "html":
        return read_html_workbook(path)
    # Other formats exist in later years (e.g. a real .xlsx for Telangana
    # 2017-18). Their readers must be added here and validated by the same
    # checks before use; until then stop rather than guess.
    raise StopError(f"{path}: detected format {fmt!r} has no reader yet")


# ---------------------------------------------------------------------------
# Item extraction (one file)
# ---------------------------------------------------------------------------

def _find_header(grid):
    """Locate the row with April..March followed by Total. Returns
    (row_index, first_month_col) or None."""
    want = [m.lower() for m in FY_MONTH_NAMES] + [ANNUAL_TOTAL_HEADER.lower()]
    for i, row in enumerate(grid):
        vals = [" ".join(c.split()).lower() for c in row]
        for j in range(0, len(vals) - len(want) + 1):
            if vals[j:j + len(want)] == want:
                return i, j
    return None


def extract_items(path, state, fy, workbook=None):
    """Parse one file and return the target items per district.

    Returns dict:
      districts: [district names in file order]
      items: {district: {code: {"months": [12 int|None], "total": int|None,
                                "raw_label": str, "sheet": str}}}
      sheets_seen: [(sheet name, status)]
      excluded: [dict] non-district rows excluded
      diag: reader diagnostics + parse counts
    Raises StopError on any mapping problem.
    """
    wb = workbook or read_workbook(path)
    targets = [(code, label, col) for col, code, label in OUTPUT_ITEMS] + \
              [(code, label, None) for code, label in CHECK_ITEMS]
    code_to_label = {code: normalize_label(label) for code, label, _ in targets}
    label_to_code = {normalize_label(label): code for code, label, _ in targets}

    items = {}
    districts = []
    sheets_seen = []
    excluded = []
    unparsed_rows = []
    counts = {"header_rows": 0, "structural_rows": 0, "data_rows": 0,
              "pre_header_rows": 0, "bad_width_rows": 0, "non_integer_values_other_items": 0}

    for sh in wb["sheets"]:
        grid = sh["grid"]
        hdr = _find_header(grid)
        if hdr is None:
            sheets_seen.append((sh["name"], "no April..March,Total header: no HMIS data"))
            # any numeric content in such a sheet would be unexplained
            if any(re.fullmatch(r"\s*-?[\d,]+\s*", c or "") for row in grid for c in row):
                raise StopError(f"{path} sheet {sh['name']}: numbers found but no month header")
            continue
        h, m0 = hdr
        if m0 < 4:
            raise StopError(f"{path} sheet {sh['name']}: fewer than 4 label columns before April")
        c_dist, c_code, c_label, c_cat = m0 - 4, m0 - 3, m0 - 2, m0 - 1
        width = len(grid[h])
        sheets_seen.append((sh["name"], f"HMIS table: header row {h + 1}, April at column {m0 + 1}"))
        counts["header_rows"] += 1
        counts["pre_header_rows"] += h
        current = None
        for ri in range(h + 1, len(grid)):
            row = grid[ri]
            if len(row) != width:
                counts["bad_width_rows"] += 1
                unparsed_rows.append((sh["name"], ri + 1, f"width {len(row)} != {width}"))
                continue
            d_raw, code_raw, label_raw, cat_raw = row[c_dist], row[c_code], row[c_label], row[c_cat]
            vals = row[m0:m0 + 13]
            code = normalize_code(code_raw)
            cat = cat_raw.replace("\xa0", " ").strip()
            if code == "" and cat == "":
                if all(v.replace("\xa0", " ").strip() == "" for v in vals):
                    counts["structural_rows"] += 1      # e.g. the "District" caption row
                    continue
                unparsed_rows.append((sh["name"], ri + 1, "values without item code/category"))
                continue
            d = clean_district(d_raw)
            if d == "":
                if current is None:
                    raise StopError(f"{path} sheet {sh['name']} row {ri + 1}: data row before any district")
                d = current            # fill down
            current = d
            if is_non_district_name(d, state):
                excluded.append({"sheet": sh["name"], "row": ri + 1, "district": d, "code": code})
                continue
            counts["data_rows"] += 1
            if d not in items:
                items[d] = {}
                districts.append(d)
            if cat.upper() != TOTAL_CATEGORY:
                continue
            nlab = normalize_label(label_raw)
            if code in code_to_label:
                if nlab != code_to_label[code]:
                    raise StopError(
                        f"LABEL MISMATCH\n  file: {path}\n  sheet: {sh['name']}\n  district: {d}\n"
                        f"  code: {code}\n  label in file: {label_raw.strip()!r}\n"
                        f"  expected label: {[l for c, l, _ in targets if c == code][0]!r}")
                if code in items[d]:
                    raise StopError(
                        f"REPEATED ITEM\n  file: {path}\n  sheet: {sh['name']}\n  district: {d}\n"
                        f"  code: {code}\n  label: {label_raw.strip()!r}")
                try:
                    months = [parse_count(v) for v in vals[:12]]
                    total = parse_count(vals[12])
                except StopError as e:
                    raise StopError(f"{path} sheet {sh['name']} district {d} code {code}: {e}")
                items[d][code] = {"months": months, "total": total,
                                  "raw_label": label_raw.strip(), "sheet": sh["name"]}
            elif nlab in label_to_code:
                raise StopError(
                    f"CODE MISMATCH\n  file: {path}\n  sheet: {sh['name']}\n  district: {d}\n"
                    f"  code in file: {code!r} (expected {label_to_code[nlab]!r})\n"
                    f"  label: {label_raw.strip()!r}")
            else:
                for v in vals:
                    try:
                        parse_count(v)
                    except StopError:
                        counts["non_integer_values_other_items"] += 1

    if not any(s[1].startswith("HMIS table") for s in sheets_seen):
        raise StopError(f"{path}: no sheet with an April..March,Total header")
    if unparsed_rows:
        raise StopError(f"{path}: rows that could not be parsed: {unparsed_rows[:10]}")
    for d in districts:
        for code, label, _ in targets:
            if code not in items[d]:
                raise StopError(
                    f"MISSING ITEM\n  file: {path}\n  district: {d}\n  code: {code}\n  label: {label!r}")
    diag = dict(wb["diag"])
    diag.update(counts)
    diag["format"] = wb["format"]
    return {"districts": districts, "items": items, "sheets_seen": sheets_seen,
            "excluded": excluded, "diag": diag}


def rows_from_extraction(state, fy, ext):
    months = fy_months(fy)
    out = []
    for d in ext["districts"]:
        it = ext["items"][d]
        for mi, month in enumerate(months):
            counts = {col: it[code]["months"][mi] for col, code, _ in OUTPUT_ITEMS}
            out.append(build_row(state, d, fy, month, counts))
    return out


def sort_rows(rows):
    return sorted(rows, key=lambda r: (r["district_key"], r["month"]))


# ---------------------------------------------------------------------------
# Independent raw-cell reader (check 13). Deliberately does NOT use
# HTMLParser, expand_spans, parse_count or extract_items.
# ---------------------------------------------------------------------------

class IndependentHTMLIndex:
    _TR = re.compile(r"<tr\b[^>]*>(.*?)(?=<tr\b|</table\s*>)", re.I | re.S)
    _TD = re.compile(r"<t[dh]\b([^>]*)>(.*?)(?=<t[dh]\b|</tr\s*>|$)", re.I | re.S)
    _SPAN = re.compile(r"(rowspan|colspan)\s*=\s*[\"']?(\d+)", re.I)

    def __init__(self, path):
        with open(path, "rb") as fh:
            raw = fh.read()
        m = re.search(rb"charset=([\w\-]+)", raw[:8192])
        text = raw.decode(m.group(1).decode() if m else "utf-8")
        self.rows = []      # (district, code, category, {month_name: raw_text})
        for tbl in re.findall(r"<table\b.*?</table\s*>", text, flags=re.I | re.S):
            occupied = {}   # (r, c) -> text
            r = 0
            grid_rows = []
            for tr in self._TR.findall(tbl):
                c = 0
                for attrs, content in self._TD.findall(tr):
                    while (r, c) in occupied:
                        c += 1
                    spans = {k.lower(): int(v) for k, v in self._SPAN.findall(attrs)}
                    val = html.unescape(re.sub(r"<[^>]+>", "", content))
                    for dr in range(spans.get("rowspan", 1)):
                        for dc in range(spans.get("colspan", 1)):
                            occupied[(r + dr, c + dc)] = val
                    c += spans.get("colspan", 1)
                grid_rows.append(r)
                r += 1
            ncols = 1 + max((cc for (_, cc) in occupied), default=-1)
            grid = [[occupied.get((rr, cc), "").strip() for cc in range(ncols)] for rr in grid_rows]
            hdr_row, apr = None, None
            for i, g in enumerate(grid):
                if "April" in g and "March" in g:
                    hdr_row, apr = i, g.index("April")
                    break
            if hdr_row is None:
                continue
            mcols = {name: grid[hdr_row].index(name) for name in FY_MONTH_NAMES}
            for g in grid[hdr_row + 1:]:
                self.rows.append((g[apr - 4], g[apr - 3], g[apr - 1],
                                  {name: g[col] for name, col in mcols.items()}))

    def cell(self, district, code, month_name):
        hits = [r for r in self.rows
                if r[0] == district and r[1] == code and r[2].upper() == "TOTAL"]
        if len(hits) != 1:
            raise StopError(f"independent reader found {len(hits)} rows for {district} {code}")
        raw = hits[0][3][month_name]
        s = re.sub(r"[\s,]", "", raw.replace("\xa0", ""))
        if s in ("", "-1"):
            return NA_TEXT
        return str(int(s))


# ---------------------------------------------------------------------------
# Generic audit checks (shared by every block)
# ---------------------------------------------------------------------------

def check_no_duplicates(rows_by_state):
    dups = []
    for state, rows in rows_by_state.items():
        seen = {}
        for r in rows:
            k = (r["state"], r["district_key"], r["month"])
            seen[k] = seen.get(k, 0) + 1
        dups += [k for k, n in seen.items() if n > 1]
    return dups


def check_months_complete(rows_by_state):
    """Each district has the 12 months of each fy it appears in."""
    bad = []
    for state, rows in rows_by_state.items():
        by = {}
        for r in rows:
            by.setdefault((r["district_key"], r["fy"]), []).append(r["month"])
        for (dk, fy), ms in by.items():
            if sorted(ms) != fy_months(fy):
                bad.append((state, dk, fy, len(ms)))
    return bad


def check_annual_totals(state, fy, ext):
    """Sum of the 12 months (NA treated as missing) vs the file's Total."""
    out = []
    for d in ext["districts"]:
        for col, code, _ in OUTPUT_ITEMS:
            it = ext["items"][d][code]
            present = [v for v in it["months"] if v is not None]
            s = sum(present) if present else None
            if s != it["total"]:
                out.append({"check": "4_annual_total", "state": state, "fy": fy, "district": d,
                            "district_key": district_key(d), "month": "", "column": col, "code": code,
                            "value": s, "expected": it["total"],
                            "detail": f"sum of {len(present)} non-NA months = {s}; file Total = {it['total']}"})
    return out


def check_component_sums(state, fy, ext):
    out = []
    months = fy_months(fy)
    for d in ext["districts"]:
        it = ext["items"][d]
        for total_code, comps in COMPONENT_RULES:
            for mi, month in enumerate(months):
                tot = it[total_code]["months"][mi]
                parts = [it[c]["months"][mi] for c in comps]
                present = [p for p in parts if p is not None]
                s = sum(present) if present else None
                if s != tot:
                    out.append({"check": "5_component_sum", "state": state, "fy": fy, "district": d,
                                "district_key": district_key(d), "month": month, "column": "",
                                "code": total_code, "value": tot, "expected": s,
                                "detail": f"{total_code}={tot}; " + " + ".join(
                                    f"{c}={NA_TEXT if p is None else p}" for c, p in zip(comps, parts))})
    return out


def check_cs_le_deliveries(rows):
    out = []
    for r in rows:
        for cs, dl in (("public_cs", "public_deliveries"), ("private_cs", "private_deliveries")):
            if r[cs] is not None and r[dl] is not None and r[cs] > r[dl]:
                out.append(_exc("6_cs_le_deliveries", r, cs, r[cs], r[dl], f"{cs}={r[cs]} > {dl}={r[dl]}"))
    return out


def check_negative(rows, state, fy_ext_pairs):
    out = []
    for r in rows:
        for c in COUNT_COLUMNS + ("total_deliveries",):
            if r[c] is not None and r[c] < 0:
                out.append(_exc("7_negative", r, c, r[c], "", "negative value"))
    for fy, ext in fy_ext_pairs:
        for d in ext["districts"]:
            for code, info in ext["items"][d].items():
                for v in info["months"] + [info["total"]]:
                    if v is not None and v < 0:
                        out.append({"check": "7_negative_raw_item", "state": state, "fy": fy, "district": d,
                                    "district_key": district_key(d), "month": "", "column": "", "code": code,
                                    "value": v, "expected": "", "detail": "negative raw value"})
    return out


def check_shares(rows):
    out = []
    for r in rows:
        for c in ("public_delivery_share", "private_delivery_share"):
            v = r[c]
            if v is not None and not (0.0 <= v <= 1.0):
                out.append(_exc("9_share_range", r, c, v, "0..1", "share outside 0..1"))
        p, q, t = r["public_deliveries"], r["private_deliveries"], r["total_deliveries"]
        if None not in (p, q, t) and t != 0 and p + q > t:     # exact integer form of share sum <= 1
            out.append(_exc("9_share_sum", r, "public+private share", (p + q) / t, "<=1", "share sum > 1"))
        for c in ("public_cs_rate", "private_cs_rate"):
            v = r[c]
            if v is not None and v > 1.0:
                out.append(_exc("9_cs_rate_above_1", r, c, v, "<=1", "cs rate above 1 (reported, not changed)"))
            if v is not None and v < 0.0:
                out.append(_exc("9_cs_rate_negative", r, c, v, ">=0", "negative cs rate"))
    return out


def check_float_share_sum(rows):
    """Floating sum of the two stored shares above 1 (rounding only)."""
    n = 0
    worst = 0.0
    for r in rows:
        a, b = r["public_delivery_share"], r["private_delivery_share"]
        if a is not None and b is not None and a + b > 1.0:
            n += 1
            worst = max(worst, a + b - 1.0)
    return n, worst


def recompute_from_csv(path):
    """Check 10: recompute constructed columns from the saved count columns.
    Returns list of mismatches (exact text comparison, NA positions included)."""
    header, rows = read_csv_text(path)
    bad = []
    for i, t in enumerate(rows):
        r = {c: parse_typed(t[c], SCHEMA[c]) for c in COLUMNS}
        exp = constructed_values(r, r["state"], r["month"])
        for c in CONSTRUCTED_COLUMNS:
            want = format_value(exp[c], SCHEMA[c])
            if want != t[c]:
                bad.append((os.path.basename(path), i + 2, c, t[c], want))
    return bad


def check_identifiers(path):
    """Check 11 (generic part): treatment, post, fy and time_index follow their rules."""
    header, rows = read_csv_text(path)
    bad = []
    for i, t in enumerate(rows):
        m = t["month"]
        if t["state"] not in STATES:
            bad.append((i + 2, "state", t["state"]))
        if t["treatment"] != str(treatment_of_state(t["state"])):
            bad.append((i + 2, "treatment", t["treatment"]))
        if t["post"] != str(post_of_month(m)):
            bad.append((i + 2, "post", t["post"]))
        if t["fy"] != fy_of_month(m):
            bad.append((i + 2, "fy", t["fy"]))
        if t["time_index"] != str(time_index(m)):
            bad.append((i + 2, "time_index", t["time_index"]))
        if not re.fullmatch(r"\d{4}-\d{2}", m) or not re.fullmatch(r"\d{4}-\d{2}", t["fy"]):
            bad.append((i + 2, "month/fy format", m))
        if t["district_key"] != district_key(t["district"]):
            bad.append((i + 2, "district_key", t["district_key"]))
        if t["district"] != t["district"].strip():
            bad.append((i + 2, "district not trimmed", t["district"]))
    return bad


def check_schema(paths):
    """Check 12: identical columns/order and every value parses as its type."""
    problems = []
    headers = {}
    for p in paths:
        header, rows = read_csv_text(p)
        headers[p] = tuple(header)
        if tuple(header) != COLUMNS:
            problems.append((os.path.basename(p), "header", header))
        for i, t in enumerate(rows):
            if len(t) != len(COLUMNS):
                problems.append((os.path.basename(p), i + 2, "field count"))
                continue
            for c in COLUMNS:
                try:
                    v = parse_typed(t[c], SCHEMA[c])
                except ValueError as e:
                    problems.append((os.path.basename(p), i + 2, c, str(e)))
                    continue
                if SCHEMA[c] == "string" and (v is None or v == ""):
                    problems.append((os.path.basename(p), i + 2, c, "missing identifier"))
    if len(set(headers.values())) != 1:
        problems.append(("headers differ across files", headers))
    return problems


def _exc(check, r, column, value, expected, detail):
    return {"check": check, "state": r["state"], "fy": r["fy"], "district": r["district"],
            "district_key": r["district_key"], "month": r["month"], "column": column, "code": "",
            "value": value, "expected": expected, "detail": detail}


EXCEPTION_COLUMNS = ("check", "state", "fy", "district", "district_key", "month",
                     "column", "code", "value", "expected", "detail")
