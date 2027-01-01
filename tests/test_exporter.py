import csv
import json
from pathlib import Path
import tempfile
import unittest
import unittest.mock
import openpyxl

from src.exporter import (
    sanitize_excel_value,
    save_to_csv,
    save_to_json,
    save_to_jsonl,
    save_to_xlsx,
)


class TestExporter(unittest.TestCase):
    def setUp(self):
        self.headers = ["id", "title", "price", "url"]
        self.rows = [
            {
                "id": 1,
                "title": "BMW\x00 X5\x07",
                "price": 35000.0,
                "url": "https :// mashina.kg / details / bmw-x5-1",
            },
            {
                "id": 2,
                "title": "Toyota Camry",
                "price": 18500.0,
                "url": "",
            },
        ]
        for r in self.rows:
            r["url"] = r["url"].replace(" ", "")

    def test_sanitize_excel_value_and_csv(self):
        self.assertEqual(sanitize_excel_value("Bad\x00Text\x1f"), "BadText")
        self.assertEqual(sanitize_excel_value(123), 123)

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "out.csv"
            save_to_csv(iter(self.rows), str(csv_path))

            with csv_path.open("r", encoding="utf-8-sig") as f:
                data = list(csv.DictReader(f, delimiter=";"))
            self.assertEqual(len(data), 2)
            self.assertIn("Toyota Camry", data[1].values())

    def test_xlsx_styled_and_write_only_modes(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            styled_path = Path(tmpdir) / "styled.xlsx"
            save_to_xlsx(iter(self.rows), str(styled_path))

            wb = openpyxl.load_workbook(styled_path)
            ws = wb.active
            assert ws is not None
            self.assertEqual(ws["B2"].value, "BMW X5")
            self.assertEqual(ws["C2"].number_format, "#,##0")
            self.assertEqual(ws["D2"].hyperlink.target, self.rows[0]["url"])
            wb.close()

            fast_path = Path(tmpdir) / "fast.xlsx"
            with unittest.mock.patch("src.exporter.MAX_STYLED_ROWS", 1):
                save_to_xlsx(iter(self.rows), str(fast_path))
            wb_fast = openpyxl.load_workbook(fast_path)
            ws_fast = wb_fast.active
            assert ws_fast is not None
            self.assertEqual(ws_fast.max_row, 3)
            wb_fast.close()


    def test_streaming_json_and_jsonl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = Path(tmpdir) / "out.json"
            save_to_json(iter(self.rows), str(json_path))
            loaded = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[0]["id"], 1)

            empty_json = Path(tmpdir) / "empty.json"
            save_to_json(iter([]), str(empty_json))
            self.assertFalse(empty_json.exists())

            jsonl_path = Path(tmpdir) / "out.jsonl"
            save_to_jsonl(iter(self.rows), str(jsonl_path))
            lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[1])["id"], 2)

    def test_csv_and_json_work_without_openpyxl(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "no_xl.csv"
            json_path = Path(tmpdir) / "no_xl.json"
        with unittest.mock.patch.dict("sys.modules", {"openpyxl": None}):
            self.assertEqual(save_to_csv(iter(self.rows), str(csv_path)), 2)
            self.assertEqual(save_to_json(iter(self.rows), str(json_path)), 2)

    def test_formula_injection_escaped_in_csv_and_xlsx(self):
        malicious = [{"id": 1, "title": '=HYPERLINK("http://evil.test","Click")', "price": 100.0, "url": ""}]
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "safe.csv"
            xlsx_path = Path(tmpdir) / "safe.xlsx"
            save_to_csv(iter(malicious), str(csv_path))
            save_to_xlsx(iter(malicious), str(xlsx_path))
            with csv_path.open("r", encoding="utf-8-sig") as f:
                csv_rows = list(csv.DictReader(f, delimiter=";"))
            self.assertTrue(csv_rows[0]["title"].startswith("'="))
            wb = openpyxl.load_workbook(xlsx_path)
            ws = wb.active
            assert ws is not None
            self.assertTrue(str(ws["B2"].value).startswith("'="))
            wb.close()


if __name__ == "__main__":
    unittest.main()
