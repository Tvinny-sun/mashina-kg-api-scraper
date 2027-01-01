import unittest
from unittest.mock import MagicMock, patch
import requests
from requests.adapters import HTTPAdapter

from src.client import ApiClient
from src.config import RETRY_TOTAL



class TestApiClient(unittest.TestCase):
    def _mock_response(self, status_code: int = 200, payload: dict | None = None):
        resp = MagicMock(spec=requests.Response)
        resp.status_code = status_code
        resp.json.return_value = payload or {"ok": True}
        if status_code >= 400:
            resp.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
        return resp

    def test_headers_referer_and_single_proxy_retries(self):
        client = ApiClient(
            base_url="https://example.com",
            delay=0,
            referer="https://example.com",
            proxies="http://p1:8080",
            extra_headers={"X-Custom": "123"},
        )
        self.assertEqual(client.base_url, "https://example.com")
        self.assertEqual(client.session.headers["Referer"], "https://example.com")
        self.assertEqual(client.session.headers["X-Custom"], "123")
        adapter = client.session.get_adapter("https://example.com")
        assert isinstance(adapter, HTTPAdapter)
        self.assertEqual(adapter.max_retries.total, RETRY_TOTAL)
        client.close()

    def test_round_robin_proxy_rotation_and_preservation_on_5xx(self):
        client = ApiClient(
            base_url="https://example.com",
            delay=0,
            proxies=["http://p1:8080", "http://p2:8080"],
        )
        adapter = client.session.get_adapter("https://example.com")
        assert isinstance(adapter, HTTPAdapter)
        self.assertEqual(adapter.max_retries.total, 1)

        err_502 = self._mock_response(502)
        ok_200 = self._mock_response(200, {"items": [1, 2]})

        with (
            patch("src.client.time.sleep") as mock_sleep,
            patch.object(client.session, "request", side_effect=[err_502, ok_200]) as mock_req,
        ):
            data = client.get_json("cars", params={"page": 1})

        self.assertEqual(data, {"items": [1, 2]})
        self.assertEqual(len(client.proxies), 2)
        self.assertEqual(mock_req.call_args_list[0].kwargs["proxies"]["http"], "http://p1:8080")
        self.assertEqual(mock_req.call_args_list[1].kwargs["proxies"]["http"], "http://p2:8080")
        mock_sleep.assert_called_once()
        client.close()

    def test_post_json_and_context_manager(self):
        with ApiClient(base_url="https://example.com", delay=0) as client:
            ok_200 = self._mock_response(200, {"created": True})
            with patch.object(client.session, "request", return_value=ok_200) as mock_req:
                res = client.post_json("/submit", json_body={"id": 42})

            self.assertEqual(res, {"created": True})
            self.assertEqual(mock_req.call_args.kwargs["method"], "POST")
            self.assertEqual(mock_req.call_args.kwargs["json"], {"id": 42})

    def test_403_raises_permission_error_immediately(self):
        with ApiClient(base_url="https://example.com", delay=0) as client:
            err_403 = self._mock_response(403)
            with patch.object(client.session, "request", return_value=err_403) as mock_req:
                with self.assertRaises(PermissionError):
                    client.get_json("forbidden")
            self.assertEqual(mock_req.call_count, 1)

    def test_429_all_proxies_fail_raises_http_error(self):
        with ApiClient(
            base_url="https://example.com",
            delay=0,
            proxies=["http://p1:8080", "http://p2:8080"],
        ) as client:
            err_429 = self._mock_response(429)
            with (
                patch("src.client.time.sleep") as mock_sleep,
                patch.object(client.session, "request", side_effect=[err_429, err_429]),
            ):
                with self.assertRaises(requests.HTTPError):
                    client.get_json("rate-limited")
            mock_sleep.assert_called_once()

    def test_timeout_and_retry_after_cap(self):
        from src.client import BoundedRetry
        from src.config import MAX_RETRY_WAIT

        retry = BoundedRetry(total=1)
        fake_resp = MagicMock()
        fake_resp.headers = {"Retry-After": "120"}
        self.assertEqual(retry.get_retry_after(fake_resp), MAX_RETRY_WAIT)

        with ApiClient(base_url="https://example.com", delay=0) as client:
            with patch.object(
                client.session, "request", side_effect=requests.Timeout("Read timed out")
            ):
                with self.assertRaises(requests.Timeout):
                    client.get_json("slow-endpoint")

    def test_html_response_json_decode_error_rotates_proxy(self):
        with ApiClient(
            base_url="https://example.com",
            delay=0,
            proxies=["http://p1:8080", "http://p2:8080"],
        ) as client:
            html_resp = self._mock_response(200)
            html_resp.json.side_effect = requests.exceptions.JSONDecodeError(
                "Expecting value", "<html>Blocked</html>", 0
            )
            ok_200 = self._mock_response(200, {"items": [1, 2, 3]})

            with (
                patch("src.client.time.sleep") as mock_sleep,
                patch.object(
                    client.session, "request", side_effect=[html_resp, ok_200]
                ) as mock_req,
            ):
                data = client.get_json("cars", params={"page": 1})

            self.assertEqual(data, {"items": [1, 2, 3]})
            self.assertEqual(mock_req.call_count, 2)
            self.assertEqual(
                mock_req.call_args_list[0].kwargs["proxies"]["http"], "http://p1:8080"
            )
            self.assertEqual(
                mock_req.call_args_list[1].kwargs["proxies"]["http"], "http://p2:8080"
            )
            mock_sleep.assert_called_once()


if __name__ == "__main__":
    unittest.main()
