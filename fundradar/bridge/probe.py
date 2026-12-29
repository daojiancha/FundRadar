"""Check the installed upstream API without credentials or network requests."""

from importlib.metadata import distribution
from inspect import iscoroutinefunction, signature
from pathlib import Path


def check() -> dict[str, str]:
    from src import models
    from src.ai.client import AIClient
    from src.scrapers.rss import RSSScraper
    from src.services.webhook import WebhookNotifier

    dist = distribution("horizon")
    origin = Path(models.__file__).resolve()
    if not any(
        str(f) == "src/models.py" and f.locate().resolve() == origin
        for f in dist.files or []
    ):
        raise ImportError("src.models does not belong to the installed Horizon")

    result = {"distribution": dist.name, "version": dist.version}
    for method, args, kwargs in [
        (RSSScraper.fetch, (None,), {}),
        (AIClient.complete, ("system", "user"), {"temperature": 0, "max_tokens": 300}),
        (WebhookNotifier.notify, ({"text": "demo"},), {}),
    ]:
        if not iscoroutinefunction(method):
            raise TypeError(f"{method.__qualname__} must be async")
        signature(method).bind(None, *args, **kwargs)
        result[method.__name__] = method.__qualname__
    return result
