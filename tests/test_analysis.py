from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from rtd.api import app
from rtd.analysis import analyze
from rtd.models import AnalysisRequest


client = TestClient(app)


def make_request(count: int = 240, breakout: bool = False) -> AnalysisRequest:
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    candles = []
    for index in range(count):
        close = 100 + index * 0.2
        if breakout and index == count - 1:
            close += 8
        candles.append({
            "timestamp": start + timedelta(days=index),
            "open": close - 0.3,
            "high": close + 0.5,
            "low": close - 0.6,
            "close": close,
            "volume": 1000 if index < count - 1 else (2500 if breakout else 1000),
        })
    return AnalysisRequest(
        symbol="TEST", company_name="Test Co", sector="Industrials",
        data_source="test-fixture", data_timestamp=candles[-1]["timestamp"], candles=candles,
    )


def test_insufficient_history_never_generates_buy_signal() -> None:
    result = analyze(make_request(30, breakout=True))

    assert result.recommendation == "INSUFFICIENT DATA"
    assert result.entry_range is None
    assert result.data_quality


def test_confirmed_breakout_includes_explainable_levels() -> None:
    result = analyze(make_request(breakout=True))

    assert result.recommendation == "BUY NOW"
    assert result.entry_range is not None
    assert result.stop_loss is not None
    assert result.target_1 is not None and result.target_2 is not None
    assert "20-day resistance breakout" in result.strategies
    assert any("relative volume" in reason.lower() for reason in result.reasons)


def test_health_endpoint_is_analysis_only() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "analysis-only"}


def test_scan_splits_confirmed_and_upcoming_breakouts() -> None:
    response = client.post("/api/v1/scan", json={
        "stocks": [
            make_request(breakout=True).model_dump(mode="json"),
            make_request().model_dump(mode="json"),
        ]
    })

    assert response.status_code == 200
    result = response.json()
    assert result["scanned_count"] == 2
    assert [stock["symbol"] for stock in result["buy_now"]] == ["TEST"]
    assert [stock["symbol"] for stock in result["upcoming_breakouts"]] == ["TEST"]


def test_candle_validation_rejects_impossible_ohlc() -> None:
    payload = make_request(1).model_dump(mode="json")
    payload["candles"][0]["high"] = 1

    response = client.post("/api/v1/analyze", json=payload)

    assert response.status_code == 422