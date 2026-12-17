from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from rtd.api import app
from rtd.groww_data import fetch_historical_candles
from rtd.models import HistoricalDataRequest


class FakeGrowwAPI:
    EXCHANGE_NSE = "NSE"
    EXCHANGE_BSE = "BSE"
    SEGMENT_CASH = "CASH"
    CANDLE_INTERVAL_DAY = "1day"

    def __init__(self) -> None:
        self.request = None

    def get_historical_candles(self, **kwargs):
        self.request = kwargs
        return {
            "candles": [
                ["2025-01-02T09:15:00", 100, 105, 99, 104, 1200, None],
                ["2025-01-03T09:15:00", 104, 108, 103, 107, 1500, None],
            ]
        }


def make_history_request(**overrides) -> HistoricalDataRequest:
    payload = {
        "symbol": "WIPRO",
        "groww_symbol": "NSE-WIPRO",
        "company_name": "Wipro Limited",
        "sector": "IT",
        "start_time": "2025-01-01 09:15:00",
        "end_time": "2025-02-01 15:30:00",
        "interval": "1day",
    }
    payload.update(overrides)
    return HistoricalDataRequest(**payload)


def test_fetch_uses_documented_sdk_method_and_normalizes_candles() -> None:
    sdk = FakeGrowwAPI()

    result = fetch_historical_candles(make_history_request(), groww_api=sdk)

    assert sdk.request == {
        "exchange": "NSE",
        "segment": "CASH",
        "groww_symbol": "NSE-WIPRO",
        "start_time": "2025-01-01 09:15:00",
        "end_time": "2025-02-01 15:30:00",
        "candle_interval": "1day",
    }
    assert result.data_source == "Groww get_historical_candles"
    assert result.data_timestamp == datetime.fromisoformat("2025-01-03T09:15:00+05:30")
    assert result.candles[-1].close == 107
    assert result.candles[-1].volume == 1500


def test_historical_request_rejects_ranges_beyond_documented_window() -> None:
    with pytest.raises(ValidationError, match="at most 180 days"):
        make_history_request(end_time="2025-08-01 15:30:00")


def test_history_endpoint_reports_missing_credentials(monkeypatch) -> None:
    from rtd import api as api_module

    def missing_credentials(_request):
        from rtd.groww_data import GrowwConfigurationError

        raise GrowwConfigurationError("Set GROWW_API_TOKEN to enable Groww historical data")

    monkeypatch.setattr(api_module, "fetch_historical_candles", missing_credentials)
    response = TestClient(app).post(
        "/api/v1/history",
        json=make_history_request().model_dump(),
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Set GROWW_API_TOKEN to enable Groww historical data"