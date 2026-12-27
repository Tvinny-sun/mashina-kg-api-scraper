import random
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class ApiClient:

    def __init__(
        self,
        base_url: str,
        delay: float = 1.2,
        referer: str | None = None,
        timeout: int = 20,
    ):
        self.base_url = base_url.rstrip("/")
        self.delay = delay
        self.timeout = timeout
        self.session = self._create_session(referer)

    def _create_session(self, referer: str | None = None) -> requests.Session:
        session = requests.Session()
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "ru-RU,ru;q=0.9,uk;q=0.8,en-US;q=0.7",
        }
        if referer:
            headers["Referer"] = referer
        session.headers.update(headers)

        retry_strategy = Retry(
            total=4,
            backoff_factor=2.0,
            status_forcelist=[403, 429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def get_json(self, endpoint: str, params: dict | None = None) -> dict:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        response = self.session.get(url, params=params, timeout=self.timeout)
        response.raise_for_status()
        time.sleep(random.uniform(self.delay * 0.8, self.delay * 1.4))
        try:
            return response.json()
        except requests.exceptions.JSONDecodeError as err:
            preview = response.text[:150].replace("\n", " ")
            raise ValueError(f"Expected JSON from {url}, got: {preview}") from err
