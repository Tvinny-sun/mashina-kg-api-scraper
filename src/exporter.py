import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def save_to_csv(rows: list[dict], filepath: str) -> None:
    if not rows:
        return
    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)

    with open(target, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def style_worksheet(ws, max_width: int = 48) -> None:
    top_bg = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    top_font = Font(color="FFFFFF", bold=True, size=11)
    alt_bg = PatternFill(start_color="F2F5F9", end_color="F2F5F9", fill_type="solid")
    url_font = Font(color="0B57D0", underline="single")

    line = Side(style="thin", color="D0D7DE")
    grid = Border(left=line, right=line, top=line, bottom=line)

    for cell in ws[1]:
        cell.fill = top_bg
        cell.font = top_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = grid

    ws.row_dimensions[1].height = 26
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    col_map = {str(c.value).lower(): idx for idx, c in enumerate(ws[1], start=1)}

    for r_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        shaded = r_idx % 2 == 0
        for cell in row:
            cell.border = grid
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if shaded:
                cell.fill = alt_bg

        if "price" in col_map:
            p_cell = ws.cell(row=r_idx, column=col_map["price"])
            if isinstance(p_cell.value, (int, float)):
                p_cell.number_format = "#,##0"
                p_cell.alignment = Alignment(horizontal="right", vertical="center")

        for center_col in ("year", "currency", "id"):
            if center_col in col_map:
                ws.cell(row=r_idx, column=col_map[center_col]).alignment = Alignment(
                    horizontal="center", vertical="center"
                )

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


def save_to_xlsx(rows: list[dict], filepath: str) -> None:
    if not rows:
        return
    target = Path(filepath)
    target.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Catalog"

    cols = list(rows[0].keys())
    ws.append(cols)
    for item in rows:
        ws.append([item.get(k, "") for k in cols])

    style_worksheet(ws)
    wb.save(target)
