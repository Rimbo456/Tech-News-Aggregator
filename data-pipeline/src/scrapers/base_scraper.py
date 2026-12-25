import logging
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from src.schemas.article import RawArticle

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_USER_AGENT = "tech-news-aggregator/0.1 (data-pipeline)"


def _is_retryable_error(exc: BaseException) -> bool:
    """Chỉ retry lỗi mạng tạm thời, timeout, HTTP 429 hoặc 5xx."""
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or 500 <= status < 600
    return False


class BaseScraper(ABC):
    """Abstract base class định nghĩa interface và HTTP retry/rate-limit dùng chung."""

    source_key: str = "base"

    def __init__(
        self,
        *,
        http_client: httpx.Client | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        rate_limit_delay: float = 0.5,
    ) -> None:
        self._owns_client = http_client is None
        self._http = http_client or httpx.Client(
            timeout=httpx.Timeout(timeout),
            headers={"User-Agent": user_agent},
            follow_redirects=True,
        )
        self._rate_limit_delay = rate_limit_delay

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def __enter__(self) -> "BaseScraper":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _sleep_rate_limit(self) -> None:
        if self._rate_limit_delay > 0:
            time.sleep(self._rate_limit_delay)

    @retry(
        retry=retry_if_exception(_is_retryable_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def fetch_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        response = self._http.get(url, params=params, headers=headers)
        response.raise_for_status()
        return response.json()

    @retry(
        retry=retry_if_exception(_is_retryable_error),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def fetch_text(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> str:
        response = self._http.get(url, params=params, headers=headers)
        response.raise_for_status()
        return response.text

    @abstractmethod
    def fetch_articles(self) -> list[RawArticle]:
        """Thu thập và trả về danh sách `RawArticle` đã chuẩn hóa."""
