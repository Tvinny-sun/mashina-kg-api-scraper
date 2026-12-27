import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font


def save_to_csv(rows: list[dict], filepath: str) -> None:
  if not rows:
    return
  path = Path(filepath)
  path.parent.mkdir(parents=True, exist_ok=True)

  with open(path, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter=";")
    writer.writeheader()
    writer.writerows(rows)


def save_to_xlsx(rows: list[dict], filepath: str) -> None:
  if not rows:
    return
  path = Path(filepath)
  path.parent.mkdir(parents=True, exist_ok=True)

  wb = Workbook()
  ws = wb.active
  assert ws is not None
  ws.title = "Mashina Catalog"

  headers = list(rows[0].keys())
  ws.append(headers)

  for cell in ws[1]:
    cell.font = Font(bold=True)

  for row in rows:
    ws.append([row.get(h, "") for h in headers])

  wb.save(path)
