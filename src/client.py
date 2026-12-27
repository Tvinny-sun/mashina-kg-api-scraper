import random
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import (
    DEFAULT_DELAY,
    DEFAULT_HEADERS,
    DEFAULT_TIMEOUT,
    RETRY_BACKOFF,
    RETRY_STATUS_FORCELIST,
    RETRY_TOTAL,
)


class ApiClient:
    def __init__(
        self,
        base_url: str,
        delay: float = DEFAULT_DELAY,
        referer: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        proxy: str | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.delay = delay
        self.timeout = timeout
        self._has_requested = False
        self.session = self._create_session(referer, proxy)

    def _create_session(
        self,
        referer: str | None = None,
        proxy: str | None = None,
    ) -> requests.Session:
        session = requests.Session()
        headers = DEFAULT_HEADERS.copy()
        if referer:
            headers["Referer"] = referer
        session.headers.update(headers)

        if proxy:
            session.proxies.update({"http": proxy, "https": proxy})

        retry_strategy = Retry(
            total=RETRY_TOTAL,
            backoff_factor=RETRY_BACKOFF,
            status_forcelist=RETRY_STATUS_FORCELIST,
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def get_json(self, endpoint: str, params: dict | None = None) -> dict:
        if self._has_requested and self.delay > 0:
            time.sleep(random.uniform(self.delay * 0.8, self.delay * 1.4))

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        response = self.session.get(url, params=params, timeout=self.timeout)
        self._has_requested = True

        if response.status_code == 403:
            raise PermissionError(
                f"Access denied (403 Forbidden) at {url}. Check headers or use a proxy."
            )

        response.raise_for_status()

        try:
            return response.json()
        except requests.exceptions.JSONDecodeError as err:
            preview = response.text[:150].replace("\n", " ")
            raise ValueError(f"Expected JSON from {url}, got: {preview}") from err

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "ApiClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

