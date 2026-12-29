import json
from pathlib import Path

from .models import Notice


def read_jsonl(path: Path) -> list[Notice]:
    result = []
    with path.open(encoding="utf-8-sig") as stream:
        for line_no, line in enumerate(stream, 1):
            try:
                data = json.loads(line)
                if not isinstance(data, dict) or "source" in data:
                    raise ValueError("来源由适配器指定")
                result.append(Notice.model_validate({**data, "source": "jsonl"}))
            except ValueError as error:
                raise ValueError(f"公告行 {line_no}：{error}") from error
    return result
