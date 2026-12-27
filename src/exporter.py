import csv
import re
from collections.abc import Iterable
from itertools import chain
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from src.config import MAX_STYLED_ROWS

_ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def sanitize_excel_value(val: Any) -> Any:
    if val is None:
        return ""
    if isinstance(val, str):
        return _ILLEGAL_XML_RE.sub("", val)
    return val


def save_to_csv(rows: Iterable[dict], filepath: str) -> int:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return 0

    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with open(target, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(first.keys()), delimiter=";")
        writer.writeheader()
        for row in chain([first], iterator):
            writer.writerow(row)
            count += 1

    return count


def style_worksheet(ws, max_width: int = 48) -> None:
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

    for cell in ws[1]:
        cell.fill = top_bg
        cell.font = top_font
        cell.alignment = align_header
        cell.border = grid

    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    col_map = {str(c.value).lower(): idx for idx, c in enumerate(ws[1], start=1)}
    centered_cols = ("year", "currency", "id", "category_id", "scraped_at")

    for r_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        shaded = r_idx % 2 == 0
        for cell in row:
            cell.border = grid
            cell.alignment = align_default
            if shaded:
                cell.fill = alt_bg

        if "price" in col_map:
            p_cell = ws.cell(row=r_idx, column=col_map["price"])
            if isinstance(p_cell.value, (int, float)):
                p_cell.number_format = "#,##0"
                p_cell.alignment = align_right

        for center_col in centered_cols:
            if center_col in col_map:
                ws.cell(row=r_idx, column=col_map[center_col]).alignment = align_center

        if "url" in col_map:
            u_cell = ws.cell(row=r_idx, column=col_map["url"])
            link = str(u_cell.value or "")
            if link.startswith("http") and isinstance(u_cell, Cell):
                u_cell.hyperlink = link
                u_cell.font = url_font

    for col in ws.columns:
        idx = col[0].column
        if idx is None:
            continue
        letter = get_column_letter(idx)
        longest = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[letter].width = min(max(longest + 6, 11), max_width)


def save_to_xlsx(
    rows: Iterable[dict],
    filepath: str,
    max_styled_rows: int = MAX_STYLED_ROWS,
) -> int:
    iterator = iter(rows)
    first = next(iterator, None)
    if first is None:
        return 0

    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)
    cols = list(first.keys())

    buffered: list[dict] = []
    use_write_only = False

    for item in chain([first], iterator):
        buffered.append(item)
        if len(buffered) > max_styled_rows:
            use_write_only = True
            break

    if not use_write_only:
        wb = Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = "Catalog"
        ws.append(cols)
        for item in buffered:
            ws.append([sanitize_excel_value(item.get(k)) for k in cols])
        style_worksheet(ws)
        wb.save(target)
        return len(buffered)

    wb = Workbook(write_only=True)
    ws = wb.create_sheet(title="Catalog")
    ws.append(cols)
    count = 0
    for item in chain(buffered, iterator):
        ws.append([sanitize_excel_value(item.get(k)) for k in cols])
        count += 1
    wb.save(target)
    return count
