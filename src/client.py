import logging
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
    USER_AGENTS,
)

logger = logging.getLogger(__name__)


class ApiClient:
    def __init__(
        self,
        base_url: str,
        delay: float = DEFAULT_DELAY,
        referer: str | None = None,
        timeout: int = DEFAULT_TIMEOUT,
        proxies: list[str] | str | None = None,
        extra_headers: dict[str, str] | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.delay = delay
        self.timeout = timeout
        self._has_requested = False

        if isinstance(proxies, str):
            self.proxies = [p.strip() for p in proxies.split(",") if p.strip()]
        else:
            self.proxies = list(proxies) if proxies else []

        self.session = self._create_session(referer, extra_headers)

    def _create_session(
        self,
        referer: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> requests.Session:
        session = requests.Session()
        headers = DEFAULT_HEADERS.copy()
        headers["User-Agent"] = random.choice(USER_AGENTS)
        if referer:
            headers["Referer"] = referer
        if extra_headers:
            headers.update(extra_headers)
        session.headers.update(headers)

        retry_count = 0 if self.proxies else RETRY_TOTAL
        retry_strategy = Retry(
            total=retry_count,
            backoff_factor=RETRY_BACKOFF,
            status_forcelist=RETRY_STATUS_FORCELIST,
            allowed_methods=["GET", "POST"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _pick_proxy(self) -> tuple[str | None, dict[str, str] | None]:
        if not self.proxies:
            return None, None
        chosen = random.choice(self.proxies)
        return chosen, {"http": chosen, "https": chosen}

    def request_json(
        self,
        method: str,
        endpoint: str,
        params: dict | None = None,
        json_body: dict | None = None,
    ) -> dict:
        if self._has_requested and self.delay > 0:
            time.sleep(random.uniform(self.delay * 0.8, self.delay * 1.4))

        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        max_attempts = max(len(self.proxies), 1)
        last_error: Exception | None = None

        for attempt in range(max_attempts):
            proxy_url, proxy_dict = self._pick_proxy()
            if attempt > 0:
                self.session.headers["User-Agent"] = random.choice(USER_AGENTS)

            try:
                response = self.session.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    json=json_body,
                    timeout=self.timeout,
                    proxies=proxy_dict,
                )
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

            except (PermissionError, requests.RequestException) as err:
                self._has_requested = True
                last_error = err
                if proxy_url and len(self.proxies) > 1:
                    self.proxies.remove(proxy_url)
                    logger.warning(
                        f"Proxy failed ({err}). Rotating to next proxy ({len(self.proxies)} left)..."
                    )
                    continue
                raise

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"Request failed for {url}")

    def get_json(self, endpoint: str, params: dict | None = None) -> dict:
        return self.request_json("GET", endpoint, params=params)

    def post_json(
        self,
        endpoint: str,
        json_body: dict | None = None,
        params: dict | None = None,
    ) -> dict:
        return self.request_json("POST", endpoint, params=params, json_body=json_body)

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "ApiClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
