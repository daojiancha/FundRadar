from pathlib import Path

from .models import Config, JsonlConfig


def load_config(path: Path) -> Config:
    config = Config.model_validate_json(path.read_text(encoding="utf-8-sig"))
    parent = path.resolve().parent
    config.documents = {
        url: (parent / file).resolve() for url, file in config.documents.items()
    }
    if config.holdings is not None:
        config.holdings = (parent / config.holdings).resolve()
    for source in config.sources:
        if isinstance(source, JsonlConfig):
            source.path = (parent / source.path).resolve()
    return config
