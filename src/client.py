import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class ApiClient:

  def __init__(self, base_url: str, delay: float = 1.2):
    self.base_url = base_url.rstrip("/")
    self.delay = delay
    self.session = self._create_session()

  def _create_session(self) -> requests.Session:
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "ru-RU,ru;q=0.9,uk;q=0.8,en-US;q=0.7",
        "Referer": "https://mashina.kg/",
    })

    retry_strategy = Retry(
        total=4,
        backoff_factor=2.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "POST"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

  def get_json(self, endpoint: str, params: dict | None = None) -> dict:
    url = f"{self.base_url}/{endpoint.lstrip('/')}"
    response = self.session.get(url, params=params, timeout=20)
    response.raise_for_status()
    time.sleep(self.delay)
    return response.json()
