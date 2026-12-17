# RTD

Analysis-only Indian equity research API. Groww access is limited to historical market data; this application does not place or manage orders.

## Groww Historical Data

The API uses the current `get_historical_candles` SDK method. The deprecated `get_historical_candle_data` method is not used. Configure an access token in the environment; do not commit credentials:

```powershell
$env:GROWW_API_TOKEN = "<Groww access token>"
uv run rtd
```

Request candles for an equity instrument using its Groww symbol:

```json
{
	"symbol": "WIPRO",
	"groww_symbol": "NSE-WIPRO",
	"company_name": "Wipro Limited",
	"sector": "IT",
	"start_time": "2025-01-01 09:15:00",
	"end_time": "2025-02-01 15:30:00",
	"interval": "1day"
}
```

Send this body to `POST /api/v1/history`. The response contains normalized OHLCV candles and the timestamp of the last returned candle. Supported interval values are `1minute`, `2minute`, `3minute`, `5minute`, `10minute`, `15minute`, `30minute`, `1hour`, `4hour`, `1day`, `1week`, and `1month`. Requests are limited to 30 days for 1-5 minute candles, 90 days for 10-30 minute candles, and 180 days for 1-hour through monthly candles, matching Groww's published backtesting limits.

The historical endpoint only retrieves data; it does not automatically invoke recommendations. The existing `POST /api/v1/analyze` endpoint analyzes caller-supplied candles. Since its trend logic requires at least 220 candles, a single daily history request may not provide enough data under Groww's documented 180-day request window. Longer histories currently need to be requested and combined by the caller; automatic pagination and deduplication are not implemented.

## Validation

Run the test suite with `uv run pytest -q`.
