from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import requests

import main as app


class TestMainCLI(unittest.TestCase):
    def tearDown(self):
        for handler in list(app.logger.handlers):
            app.logger.removeHandler(handler)
            handler.close()

    def test_invalid_cli_args_rejected(self):
        for bad_args in (["main.py", "--size", "0"], ["main.py", "--delay", "-1"], ["main.py", "--start-page", "0"]):
            with patch("sys.argv", bad_args):
                with self.assertRaises(SystemExit) as cm:
                    app.parse_args()
                self.assertEqual(cm.exception.code, 2)


    def test_parse_args_defaults_and_custom(self):
        with patch("sys.argv", ["main.py"]):
            args = app.parse_args()
        self.assertEqual(args.category_id, 1)
        self.assertEqual(args.size, 50)
        self.assertFalse(args.stop_on_existing)

        with patch("sys.argv", ["main.py", "--category-id", "2", "--max-pages", "3", "--stop-on-existing", "--formats", "csv", "json"]):
            custom = app.parse_args()
        self.assertEqual(custom.category_id, 2)
        self.assertEqual(custom.max_pages, 3)
        self.assertTrue(custom.stop_on_existing)
        self.assertEqual(custom.formats, ["csv", "json"])

    def test_checkpoint_resume_and_stop_on_existing(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {
                "items": [{"id": 10, "title": "BMW X5 2020", "brand": "bmw", "year": 2020}],
                "pages": 5,
                "total": 200,
            }

            with patch("main.ApiClient", return_value=mock_client):
                app.run(output_dir=str(out_dir), max_pages=1, formats=["csv"])
                self.assertEqual(mock_client.get_json.call_args.kwargs["params"]["page"], 1)

                app.run(output_dir=str(out_dir), max_pages=1, formats=["csv"])
                self.assertEqual(mock_client.get_json.call_args.kwargs["params"]["page"], 2)

                mock_client.get_json.reset_mock()
                app.run(output_dir=str(out_dir), stop_on_existing=True, formats=["csv"])
                self.assertEqual(mock_client.get_json.call_args.kwargs["params"]["page"], 1)

    def test_permission_error_does_not_block_other_exports(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {
                "items": [{"id": 20, "title": "Audi A6 2019", "brand": "audi", "year": 2019}],
                "pages": 1,
                "total": 1,
            }

        with patch("main.ApiClient", return_value=mock_client):
            with patch("src.exporter.save_to_xlsx", side_effect=PermissionError("File is open in Excel")):
                app.run(output_dir=str(out_dir), formats=["csv", "xlsx", "json"])

            csv_files = list(out_dir.glob("*.csv"))
            json_files = list(out_dir.glob("*.json"))
            self.assertEqual(len(csv_files), 1)
            self.assertEqual(len(json_files), 1)

    def test_all_exports_blocked_exits_with_code_1(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {
                "items": [{"id": 21, "title": "Audi A4 2020", "brand": "audi", "year": 2020}],
                "pages": 1,
                "total": 1,
            }

            with patch("main.ApiClient", return_value=mock_client):
                with patch("src.exporter.save_to_xlsx", side_effect=PermissionError("File is open")):
                    with self.assertRaises(SystemExit) as cm:
                        app.run(output_dir=str(out_dir), formats=["xlsx"])
                    self.assertEqual(cm.exception.code, 1)

    def test_network_error_exits_with_code_1(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.side_effect = requests.RequestException("Network down")

            with patch("main.ApiClient", return_value=mock_client):
                with self.assertRaises(SystemExit) as cm:
                    app.run(output_dir=str(out_dir), formats=["csv"])

            self.assertEqual(cm.exception.code, 1)

    def test_isolated_logger_switches_output_dirs(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            dir_1 = Path(tmpdir) / "run_1"
            dir_2 = Path(tmpdir) / "run_2"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {"items": [], "pages": 1, "total": 0}

            with patch("main.ApiClient", return_value=mock_client):
                app.run(output_dir=str(dir_1), formats=["csv"])
                app.run(output_dir=str(dir_2), formats=["csv"])

            log_1 = (dir_1 / "scraper.log").read_text(encoding="utf-8")
            log_2 = (dir_2 / "scraper.log").read_text(encoding="utf-8")
            self.assertEqual(len(log_1.strip().splitlines()), 2)
            self.assertEqual(len(log_2.strip().splitlines()), 2)

    def test_invalid_api_schema_exits_with_code_1_and_logs_traceback(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {"message": "blocked"}
            with patch("main.ApiClient", return_value=mock_client):
                with self.assertRaises(SystemExit) as cm:
                    app.run(output_dir=str(out_dir), formats=["csv"])
                self.assertEqual(cm.exception.code, 1)
            log_text = (out_dir / "scraper.log").read_text(encoding="utf-8")
            self.assertIn("Traceback", log_text)

    def test_full_pass_resets_checkpoint_and_stop_on_existing_updates_price(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.__enter__.return_value = mock_client
            mock_client.get_json.return_value = {
                "items": [{"id": 10, "title": "BMW X5 2020", "brand": "bmw", "price": 100}],
                "pages": 1,
                "total": 1,
            }
            with patch("main.ApiClient", return_value=mock_client):
                app.run(output_dir=str(out_dir), formats=["csv"])
                mock_client.get_json.return_value = {
                    "items": [{"id": 10, "title": "BMW X5 2020", "brand": "bmw", "price": 999}],
                    "pages": 2,
                    "total": 2,
                }
                app.run(output_dir=str(out_dir), stop_on_existing=True, formats=["csv"])
                self.assertEqual(mock_client.get_json.call_args.kwargs["params"]["page"], 1)
                csv_text = (out_dir / "mashina_cars_cat_1.csv").read_text(encoding="utf-8-sig")
                self.assertIn("999", csv_text)
                mock_client.get_json.return_value = {"items": [], "pages": 1, "total": 0}
                app.run(output_dir=str(out_dir), purge=True, formats=["csv"])
                self.assertFalse((out_dir / "mashina_cars_cat_1.csv").exists())


if __name__ == "__main__":
    unittest.main()
