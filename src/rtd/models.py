from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Candle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    open: float = Field(gt=0)
    high: float = Field(gt=0)
    low: float = Field(gt=0)
    close: float = Field(gt=0)
    volume: float = Field(ge=0)

    @model_validator(mode="after")
    def validate_ohlc(self) -> "Candle":
        if self.low > min(self.open, self.close) or self.high < max(self.open, self.close):
            raise ValueError("Candle high/low must contain its open and close")
        if self.low > self.high:
            raise ValueError("Candle low cannot exceed high")
        return self


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    company_name: str | None = None
    sector: str | None = None
    data_source: str = Field(min_length=1, max_length=80)
    data_timestamp: datetime
    candles: list[Candle] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_candle_order(self) -> "AnalysisRequest":
        timestamps = [candle.timestamp for candle in self.candles]
        if timestamps != sorted(timestamps) or len(timestamps) != len(set(timestamps)):
            raise ValueError("Candles must have unique timestamps in ascending order")
        if self.data_timestamp < timestamps[-1]:
            raise ValueError("data_timestamp cannot be older than the latest candle")
        return self


class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stocks: list[AnalysisRequest] = Field(min_length=1, max_length=3000)


class HistoricalDataRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9._-]+$")
    groww_symbol: str = Field(pattern=r"^(NSE|BSE)-[A-Za-z0-9._-]+$")
    company_name: str | None = None
    sector: str | None = None
    start_time: str
    end_time: str
    interval: Literal[
        "1minute", "2minute", "3minute", "5minute", "10minute", "15minute",
        "30minute", "1hour", "4hour", "1day", "1week", "1month",
    ]

    @model_validator(mode="after")
    def validate_request_window(self) -> "HistoricalDataRequest":
        try:
            start = datetime.strptime(self.start_time, "%Y-%m-%d %H:%M:%S")
            end = datetime.strptime(self.end_time, "%Y-%m-%d %H:%M:%S")
        except ValueError as error:
            raise ValueError("Times must use YYYY-MM-DD HH:mm:ss format") from error
        if end <= start:
            raise ValueError("end_time must be after start_time")

        max_days = (
            30 if self.interval in {"1minute", "2minute", "3minute", "5minute"}
            else 90 if self.interval in {"10minute", "15minute", "30minute"}
            else 180
        )
        if end - start > timedelta(days=max_days):
            raise ValueError(
                f"The documented {self.interval} request window is at most {max_days} days"
            )
        return self


class HistoricalDataResult(BaseModel):
    symbol: str
    groww_symbol: str
    company_name: str | None
    sector: str | None
    interval: str
    data_source: str
    data_timestamp: datetime
    candles: list[Candle]


class AnalysisResult(BaseModel):
    symbol: str
    company_name: str | None
    sector: str | None
    recommendation: str
    score: int
    current_price: float
    data_source: str
    data_timestamp: datetime
    metrics: dict[str, float | bool | None]
    strategies: list[str]
    reasons: list[str]
    risks: list[str]
    entry_range: list[float] | None
    stop_loss: float | None
    target_1: float | None
    target_2: float | None
    data_quality: list[str]


class ScanResult(BaseModel):
    scanned_count: int
    buy_now: list[AnalysisResult]
    upcoming_breakouts: list[AnalysisResult]
    other_candidates: list[AnalysisResult]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)