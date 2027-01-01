from pathlib import Path
import logging
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import requests

import main as app


class TestMainCLI(unittest.TestCase):
    def tearDown(self):
        root = logging.getLogger()
        for handler in list(root.handlers):
            handler.close()
            root.removeHandler(handler)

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

    def test_network_error_exits_with_code_1(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_dir = Path(tmpdir) / "out"
            mock_client = MagicMock()
            mock_client.get_json.side_effect = requests.RequestException("Network down")

            with patch("main.ApiClient", return_value=mock_client):
                with self.assertRaises(SystemExit) as cm:
                    app.run(output_dir=str(out_dir), formats=["csv"])

            self.assertEqual(cm.exception.code, 1)

    def test_isolated_logger_switches_output_dirs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            dir_1 = Path(tmpdir) / "run_1"
            dir_2 = Path(tmpdir) / "run_2"
            mock_client = MagicMock()
            mock_client.get_json.return_value = {"items": [], "pages": 1, "total": 0}

            with patch("main.ApiClient", return_value=mock_client):
                app.run(output_dir=str(dir_1), formats=["csv"])
                app.run(output_dir=str(dir_2), formats=["csv"])

            log_1 = (dir_1 / "scraper.log").read_text(encoding="utf-8")
            log_2 = (dir_2 / "scraper.log").read_text(encoding="utf-8")
            self.assertEqual(len(log_1.strip().splitlines()), 2)
            self.assertEqual(len(log_2.strip().splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
