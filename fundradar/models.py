"""Validated FundRadar domain contracts. No upstream imports."""

import re
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    HttpUrl,
    PrivateAttr,
    StrictBool,
    StrictInt,
    StringConstraints,
    field_validator,
    model_validator,
)

SHANGHAI = ZoneInfo("Asia/Shanghai")
StockId = Annotated[str, StringConstraints(pattern=r"^(SH|SZ)\.[0-9]{6}$")]
FundId = Annotated[str, StringConstraints(pattern=r"^F\.[0-9]{6}$")]


def utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("时间必须包含时区")
    try:
        return value.astimezone(UTC)
    except OverflowError as exc:
        raise ValueError("时间超出 UTC 范围") from exc


def public_url(value: HttpUrl) -> HttpUrl:
    if value.username is not None or value.password is not None:
        raise ValueError("链接不能含凭据")
    return value


DocumentUrl = Annotated[HttpUrl, AfterValidator(public_url)]


def require_iso_time(value: object) -> object:
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not re.match(
        r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ]", value
    ):
        raise ValueError("需要带时区的 ISO 日期时间")
    return value


Instant = Annotated[
    AwareDatetime, BeforeValidator(require_iso_time), AfterValidator(utc)
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Watch(Model):
    stocks: list[StockId] = Field(default_factory=list)
    funds: list[FundId] = Field(default_factory=list)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if not (self.stocks or self.funds):
            raise ValueError("请至少关注一只股票或基金")
        self.stocks = list(dict.fromkeys(self.stocks))
        self.funds = list(dict.fromkeys(self.funds))
        return self


class JsonlConfig(Model):
    kind: Literal["jsonl"]
    path: Path


class RSSConfig(Model):
    kind: Literal["rss"]
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\r\n]+$")
    stock_id: StockId
    url: DocumentUrl

    @field_validator("url", mode="before")
    @classmethod
    def https_only(cls, value):
        from urllib.parse import unquote

        if not str(value).lower().startswith("https://") or "${" in unquote(str(value)):
            raise ValueError("RSS 必须使用固定 HTTPS 地址")
        return value


class CninfoConfig(Model):
    kind: Literal["cninfo"]


class SSEConfig(Model):
    kind: Literal["sse"]
    stock_id: StockId

    @field_validator("stock_id")
    @classmethod
    def shanghai_only(cls, stock_id):
        if not stock_id.startswith("SH."):
            raise ValueError("上交所来源仅限沪市证券")
        return stock_id


class SSEWatch(Model):
    kind: Literal["sse_watch"]


class BOCConfig(Model):
    kind: Literal["boc"]


class SZSEConfig(Model):
    kind: Literal["szse"]
    stock_id: StockId

    @field_validator("stock_id")
    @classmethod
    def shenzhen_only(cls, stock_id):
        if not stock_id.startswith(("SZ.00", "SZ.30")):
            raise ValueError("深交所来源仅限深市 A 股")
        return stock_id


class SZSEWatch(Model):
    kind: Literal["szse_watch"]


SourceConfig = Annotated[
    JsonlConfig
    | RSSConfig
    | CninfoConfig
    | SSEConfig
    | SSEWatch
    | SZSEConfig
    | SZSEWatch
    | BOCConfig,
    Field(discriminator="kind"),
]


class Options(Model):
    enabled: bool = False


MODEL_DEFAULTS = {
    "ollama": "qwen2.5:0.5b",
    "deepseek": "deepseek-flash",
    "qwen": "qwen-plus",
}


class AIOptions(Options):
    provider: Literal["ollama", "deepseek", "qwen"] = "ollama"
    model: str = Field(
        default="qwen2.5:0.5b",
        min_length=1,
        max_length=120,
        pattern=r"^[a-zA-Z0-9_./:-]+$",
    )
    base_url: DocumentUrl | None = None
    allow_remote: StrictBool = False
    _session_key: str = PrivateAttr(default="")

    @model_validator(mode="after")
    def boundary(self) -> Self:
        if "model" not in self.model_fields_set:
            self.model = MODEL_DEFAULTS[self.provider]
        if self.provider != "ollama":
            if self.base_url is not None or (self.enabled and not self.allow_remote):
                raise ValueError("远程推理必须明确授权并使用官方地址")
            return self
        url = self.base_url or HttpUrl("http://127.0.0.1:11434/v1")
        if (
            url.query
            or url.fragment
            or url.path.rstrip("/") not in ("", "/v1")
            or url.host not in {"127.0.0.1", "[::1]"}
        ):
            raise ValueError("模型必须使用本地回环地址")
        self.base_url = url
        return self


class Config(Model):
    lookback_hours: int = Field(default=24, ge=1, le=168)
    sync_public: list[FundId] = Field(default_factory=list, max_length=5)
    sync_bosera: list[FundId] = Field(default_factory=list, max_length=5)
    sync_chinaamc: list[FundId] = Field(default_factory=list, max_length=5)
    sync_efunds: list[FundId] = Field(default_factory=list, max_length=5)
    ocr: StrictBool = False
    issuer_pdf: StrictBool = False
    fetch_pdf: StrictBool = False
    documents: dict[str, Path] = Field(default_factory=dict)
    watch: Watch
    holdings: Path | None = None
    sources: list[SourceConfig] = Field(min_length=1)
    ai: AIOptions = Field(default_factory=AIOptions)
    feishu: Options = Field(default_factory=Options)

    @model_validator(mode="after")
    def unique_feeds(self) -> Self:
        sync = (
            self.sync_efunds + self.sync_chinaamc + self.sync_bosera + self.sync_public
        )
        if (
            len(set(sync)) != len(sync)
            or set(sync) - set(self.watch.funds)
            or len(sync) > 5
        ):
            raise ValueError("最多同步五只已关注基金，请勿重复或跨管理人配置同一基金")
        keys = [
            (s.stock_id, s.name.strip())
            for s in self.sources
            if isinstance(s, RSSConfig)
        ]
        if len(keys) != len(set(keys)):
            raise ValueError("同股订阅名称不可重复")
        return self


class Holding(Model):
    observed: bool = False
    fund_id: FundId
    period_end: date
    disclosed_at: Instant
    scope: Literal["top10", "full"]
    stock_id: StockId
    weight_pct: Decimal = Field(gt=0, le=100)
    report_url: DocumentUrl

    @field_validator("period_end", mode="before")
    @classmethod
    def iso_date(cls, value: object) -> object:
        if type(value) is date:
            return value
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value
        ):
            raise ValueError("报告期末应使用 YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if self.period_end > self.disclosed_at.astimezone(SHANGHAI).date():
            raise ValueError("披露日期早于报告期末")
        return self


class ExposureIndex(Model):
    targets: set[StockId]
    direct: set[StockId]
    by_stock: dict[StockId, list[Holding]]
    missing_funds: list[FundId]
    warnings: list[str]


NonEmpty = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Origin(Model):
    source: NonEmpty
    id: NonEmpty
    published_at: Instant
    url: DocumentUrl
    source_date: date | None = None


class Notice(Origin):
    stock_id: StockId
    title: NonEmpty
    body: str | None = None
    local_text: bool = False
    pdf_text: bool = False


SourceStatus = Literal["success", "empty", "partial_failure", "failure"]


class Batch(Model):
    source: NonEmpty
    coverage: set[StockId]
    items: list[Notice] = Field(default_factory=list)
    status: SourceStatus
    errors: list[str] = Field(default_factory=list)


class Event(Notice):
    ocr_pages: list[int] = Field(default_factory=list)
    issuer_pdf_url: DocumentUrl | None = None
    pdf_sha256: str | None = None
    pdf_pages_read: int = 0
    event_key: str
    member_keys: list[str]
    origins: list[Origin]
    conflict: bool
    direct: bool
    holdings: list[Holding]
    category: Literal["更正", "监管", "业绩预告", "其他"]


class Selection(Model):
    events: list[Event]
    counts: dict[str, int]
    warnings: list[str]


class EvidenceChoice(Model):
    sentence_ids: list[StrictInt] = Field(min_length=1, max_length=2)
    topic: Literal[
        "correction_scope", "reply_deadline", "profit_basis", "effective_date"
    ]


class Annotation(Model):
    mode: Literal["title_only", "excerpt", "ai_excerpt"]
    excerpt: str | None = None
    sentence_ids: list[int] = Field(default_factory=list)
    pages: list[int] = Field(default_factory=list)
    fallback: bool = False


class Previous(Model):
    title: str
    url: DocumentUrl
    published_at: Instant
    excerpt: str
    pages: list[int]


class ReportEvent(Event):
    numbers: list[str] = Field(default_factory=list)
    previous: Previous | None = None
    body: None = Field(default=None, exclude=True)
    mode: Literal["title_only", "excerpt", "ai_excerpt"]
    sentence_ids: list[int]
    pages: list[int] = Field(default_factory=list)
    excerpt: str | None
    review: str
    related_correction: bool


class Report(Model):
    new_events: list[str] | None = None
    schema_version: Literal[1] = 1
    as_of: AwareDatetime
    hours: int
    missing_funds: list[FundId]
    funds_configured: bool
    source_status: dict[str, SourceStatus]
    mode: Literal["demo", "run"] = "demo"
    uncovered: list[StockId] = Field(default_factory=list)
    counts: dict[str, int]
    events: list[ReportEvent]
    overlap_evidence: list[Holding]
    overlap: dict[StockId, dict[FundId, Decimal]]
    warnings: list[str]
