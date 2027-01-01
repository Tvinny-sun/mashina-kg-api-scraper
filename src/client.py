import logging
import random
import time
from itertools import cycle

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Any

from src.config import (
    DEFAULT_DELAY,
    DEFAULT_HEADERS,
    DEFAULT_TIMEOUT,
    MAX_RETRY_WAIT,
    RETRY_BACKOFF,
    RETRY_STATUS_FORCELIST,
    RETRY_TOTAL,
    USER_AGENTS,
)

logger = logging.getLogger(__name__)

MAX_RETRY_WAIT = 15.0


class BoundedRetry(Retry):
    def get_retry_after(self, response: Any) -> float | None:
        retry_after = super().get_retry_after(response)
        if retry_after is None:
            return None
        capped = min(max(retry_after, 0.0), MAX_RETRY_WAIT)
        if retry_after > MAX_RETRY_WAIT:
            logger.warning(
                f"Server Retry-After={retry_after:.1f}s capped to {capped:.1f}s."
            )
        return capped

    def sleep_for_retry(self, response: Any = None) -> bool:
        retry_after = self.get_retry_after(response)
        if retry_after:
            logger.warning(f"Waiting {retry_after:.1f}s due to Retry-After header...")
            time.sleep(retry_after)
            return True
        return False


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

        self._proxy_cycle = cycle(self.proxies) if self.proxies else None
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

        retry_count = 1 if len(self.proxies) > 1 else RETRY_TOTAL
        retry_strategy = BoundedRetry(
            total=retry_count,
            backoff_factor=RETRY_BACKOFF,
            backoff_max=MAX_RETRY_WAIT,
            status_forcelist=RETRY_STATUS_FORCELIST,
            allowed_methods=["GET", "POST"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _pick_proxy(self) -> tuple[str | None, dict[str, str] | None]:
        if not self._proxy_cycle:
            return None, None
        chosen = next(self._proxy_cycle)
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
                resp = self.session.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    json=json_body,
                    timeout=self.timeout,
                    proxies=proxy_dict,
                )
                self._has_requested = True

                if resp.status_code == 403:
                    raise PermissionError(f"403 Forbidden at {url}")

                resp.raise_for_status()
                return resp.json()
            except (PermissionError, requests.RequestException) as exc:
                self._has_requested = True
                last_error = exc
                if proxy_url and len(self.proxies) > 1 and attempt < max_attempts - 1:
                    backoff = min(RETRY_BACKOFF * (attempt + 1), 10.0) + random.uniform(0.1, 0.5)
                    logger.warning(
                        f"Proxy error ({exc}). Waiting {backoff:.1f}s before switching to next proxy..."
                    )
                    time.sleep(backoff)
                    continue
                raise

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"All attempts failed for {url}")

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
