import csv
import json
import logging
import os
import re
import tempfile
from collections.abc import Iterable
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from openpyxl.worksheet.worksheet import Worksheet

from src.config import (
    EXCEL_CENTERED_COLS,
    EXCEL_PRICE_COLS,
    EXCEL_URL_COLS,
    MAX_STYLED_ROWS,
)

logger = logging.getLogger(__name__)
_ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_FORMULA_PREFIXES = ("=", "+", "-", "@")

def escape_formula(val: Any) -> Any:
    if isinstance(val, str) and val.startswith(_FORMULA_PREFIXES):
        return f"'{val}"
    return val

def sanitize_excel_value(val: Any) -> Any:
    if val is None:
        return ""
    if isinstance(val, str):
        cleaned = _ILLEGAL_XML_RE.sub("", val)
        return escape_formula(cleaned)
    return val

def _make_temp_path(target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.stem}_", suffix=".tmp", dir=target.parent)
    os.close(fd)
    return Path(tmp_name)

def save_to_csv(rows: Iterable[dict], filepath: str) -> int:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return 0
    target = Path(filepath)
    tmp_path = _make_temp_path(target)
    count = 0
    try:
        with open(tmp_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(first.keys()), delimiter=";")
            writer.writeheader()
            for row in chain([first], iterator):
                safe_row = {k: escape_formula(v) for k, v in row.items()}
                writer.writerow(safe_row)
                count += 1
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return count


def style_worksheet(ws: "Worksheet", max_width: int = 48) -> None:
    from openpyxl.cell.cell import Cell
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    top_bg = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    top_font = Font(color="FFFFFF", bold=True, size=11)
    alt_bg = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")
    url_font = Font(color="0B57D0", underline="single")

    line = Side(style="thin", color="D0D7DE")
    grid = Border(left=line, right=line, top=line, bottom=line)

    align_header = Alignment(horizontal="center", vertical="center")
    align_default = Alignment(vertical="center", wrap_text=True)
    align_center = Alignment(horizontal="center", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")

    col_widths: dict[int, int] = {}

    for idx, cell in enumerate(ws[1], start=1):
        cell.fill = top_bg
        cell.font = top_font
        cell.alignment = align_header
        cell.border = grid
        col_widths[idx] = len(str(cell.value or ""))

    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    col_map = {str(c.value).lower(): idx for idx, c in enumerate(ws[1], start=1)}

    price_idxs = {col_map[c.lower()] for c in EXCEL_PRICE_COLS if c.lower() in col_map}
    center_idxs = {col_map[c.lower()] for c in EXCEL_CENTERED_COLS if c.lower() in col_map}
    url_idxs = {col_map[c.lower()] for c in EXCEL_URL_COLS if c.lower() in col_map}

    for r_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        shaded = r_idx % 2 == 0
        for c_idx, cell in enumerate(row, start=1):
            cell.border = grid
            if shaded:
                cell.fill = alt_bg
            val_len = len(str(cell.value or ""))
            if val_len > col_widths.get(c_idx, 0):
                col_widths[c_idx] = val_len

            if c_idx in price_idxs and isinstance(cell.value, (int, float)):
                cell.number_format = "#,##0"
                cell.alignment = align_right
            elif c_idx in center_idxs:
                cell.alignment = align_center
            else:
                cell.alignment = align_default

            if c_idx in url_idxs:
                link = str(cell.value or "")
                if link.startswith("http") and isinstance(cell, Cell):
                    cell.hyperlink = link
                    cell.font = url_font

    for idx, longest in col_widths.items():
        letter = get_column_letter(idx)
        ws.column_dimensions[letter].width = min(max(longest + 6, 11), max_width)


def save_to_xlsx(
    rows: Iterable[dict],
    filepath: str,
    max_styled_rows: int = MAX_STYLED_ROWS,
) -> int:
    from openpyxl import Workbook

    iterator = iter(rows)
    first = next(iterator, None)

    if first is None:
        return 0

    target = Path(filepath)
    cols = list(first.keys())
    buffered: list[dict] = []
    use_write_only = False

    for item in chain([first], iterator):
        buffered.append(item)
        if len(buffered) > max_styled_rows:
            use_write_only = True
            logger.warning(
                f"Row count exceeds {max_styled_rows}. Switching to unstyled write_only mode."
            )
            break
    tmp_path = _make_temp_path(target)

    try:
        if not use_write_only:
            wb = Workbook()
            ws = wb.active

            assert ws is not None
            ws.title = "Catalog"
            ws.append(cols)

            for item in buffered:
                ws.append([sanitize_excel_value(item.get(k)) for k in cols])
            style_worksheet(ws)
            wb.save(tmp_path)
            wb.close()
            os.replace(tmp_path, target)
            return len(buffered)
        
        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title="Catalog")
        ws.append(cols)
        count = 0

        for item in chain(buffered, iterator):
            ws.append([sanitize_excel_value(item.get(k)) for k in cols])
            count += 1

        wb.save(tmp_path)
        wb.close()
        os.replace(tmp_path, target)
        return count
    
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def save_to_json(rows: Iterable[dict], filepath: str) -> int:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return 0
    target = Path(filepath)
    tmp_path = _make_temp_path(target)
    count = 0
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write("[\n")
            for idx, record in enumerate(chain([first], iterator)):
                if idx > 0:
                    f.write(",\n")
                dumped = json.dumps(record, ensure_ascii=False, indent=2)
                indented = "\n".join(f"  {line}" for line in dumped.splitlines())
                f.write(indented)
                count += 1
            f.write("\n]\n")
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return count


def save_to_jsonl(rows: Iterable[dict], filepath: str) -> int:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return 0
    target = Path(filepath)
    tmp_path = _make_temp_path(target)
    total = 0
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            for record in chain([first], iterator):
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                total += 1
        os.replace(tmp_path, target)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    return total

