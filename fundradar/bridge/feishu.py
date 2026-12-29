"""Only the validated Feishu bot endpoint may receive a sanitized digest."""

import io
import logging
import os
import re
from contextlib import contextmanager

import httpx
from rich.console import Console
from src.models import WebhookConfig
from src.services import webhook
from src.services.webhook import (
    WebhookDeliveryResult,
    WebhookDeliveryStatus,
    WebhookNotifier,
)

ENV = "FUNDRADAR_FEISHU_URL"
BOT = re.compile(
    r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[a-zA-Z0-9_-]{16,128}"
)


class _Feishu(WebhookNotifier):
    def __init__(self, *args, endpoint, **kwargs):
        self._endpoint = endpoint
        super().__init__(*args, **kwargs)

    def _validate_config(self):
        self.url = self._validate_url(self._endpoint)

    async def notify(self, variables: dict) -> WebhookDeliveryResult:
        # The upstream generic sender follows public redirects. Feishu must
        # receive exactly one POST to the configured host and never redirect.
        url, body, headers = self._render_request_components(variables)
        if url != self.url or not body:
            return WebhookDeliveryResult(WebhookDeliveryStatus.SKIPPED)
        async with httpx.AsyncClient(
            timeout=30, trust_env=False, follow_redirects=False
        ) as client:
            response = await webhook.safe_request(
                client,
                "POST",
                url,
                headers=headers,
                content=body.encode("utf-8"),
                max_redirects=0,
                max_bytes=65536,
            )
        return self._handle_response_status(response, "[redacted]")

    def _handle_response_status(
        self, response: httpx.Response, safe_url: str
    ) -> WebhookDeliveryResult:
        # A generic webhook treats any 2xx as success. Require a real receipt.
        status = response.status_code
        if 200 <= status < 300:
            try:
                data = response.json()
            except ValueError:
                data = None
            if isinstance(data, dict):
                codes = [data[k] for k in ("code", "StatusCode") if k in data]
                if codes and all(type(c) is int for c in codes):
                    if all(c == 0 for c in codes):
                        return WebhookDeliveryResult(
                            WebhookDeliveryStatus.SUCCESS, status
                        )
                    if all(c != 0 for c in codes):
                        return WebhookDeliveryResult(
                            WebhookDeliveryStatus.PLATFORM_FAILURE, status
                        )
        if 400 <= status < 500 and status != 408:
            return WebhookDeliveryResult(WebhookDeliveryStatus.HTTP_FAILURE, status)
        return WebhookDeliveryResult(WebhookDeliveryStatus.INTERNAL_FAILURE, status)


@contextmanager
def _quiet_transport():
    # Horizon prints upstream messages, which can include the URL on errors.
    loggers = [
        logging.getLogger(name)
        for name in (
            "src.services.webhook",
            "httpx",
            "httpcore.http11",
            "httpcore.http2",
            "httpcore.connection",
        )
    ]
    prior = [logger.disabled for logger in loggers]
    try:
        for logger in loggers:
            logger.disabled = True
        yield
    finally:
        for logger, disabled in zip(loggers, prior, strict=True):
            logger.disabled = disabled


async def send_digest(text: str, *, endpoint: str = "") -> str:
    url = endpoint or os.environ.get(ENV, "")
    if not BOT.fullmatch(url):
        return "failed"
    config = WebhookConfig(
        enabled=True,
        platform="feishu",
        url_env=ENV,
        request_body={"msg_type": "text", "content": {"text": "#{text}"}},
    )
    with _quiet_transport():
        try:
            bot = _Feishu(config, endpoint=url, console=Console(file=io.StringIO()))
            if bot.url != url:
                return "failed"
            result = await bot.notify({"text": text})
        except Exception:  # noqa: BLE001 - no exception contents may escape the delivery boundary
            return "unknown"
    if result.sent:
        return "sent"
    if result.status in {
        WebhookDeliveryStatus.PLATFORM_FAILURE,
        WebhookDeliveryStatus.HTTP_FAILURE,
        WebhookDeliveryStatus.SKIPPED,
    }:
        return "failed"
    return "unknown"
