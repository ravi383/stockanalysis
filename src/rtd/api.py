from fastapi import FastAPI, HTTPException

from rtd.analysis import analyze
from rtd.groww_data import (
    GrowwConfigurationError,
    GrowwHistoricalDataError,
    fetch_historical_candles,
)
from rtd.models import (
    AnalysisRequest,
    AnalysisResult,
    HistoricalDataRequest,
    HistoricalDataResult,
    ScanRequest,
    ScanResult,
)


app = FastAPI(
    title="Indian Equity Research API",
    description="Analysis-only stock screening API. No order execution is implemented.",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "analysis-only"}


@app.post("/api/v1/analyze", response_model=AnalysisResult)
def analyze_stock(request: AnalysisRequest) -> AnalysisResult:
    return analyze(request)


@app.post("/api/v1/history", response_model=HistoricalDataResult)
def get_historical_data(request: HistoricalDataRequest) -> HistoricalDataResult:
    try:
        return fetch_historical_candles(request)
    except GrowwConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except GrowwHistoricalDataError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.post("/api/v1/scan", response_model=ScanResult)
def scan_stocks(request: ScanRequest) -> ScanResult:
    results = [analyze(stock) for stock in request.stocks]
    rank_key = lambda result: (-result.score, -result.metrics["relative_volume"]
                               if result.metrics["relative_volume"] is not None else 0)
    buy_now = sorted(
        (result for result in results if result.recommendation == "BUY NOW"), key=rank_key
    )[:20]
    upcoming = sorted(
        (result for result in results if result.recommendation == "UPCOMING BREAKOUTS"),
        key=rank_key,
    )[:20]
    other = sorted(
        (result for result in results
         if result.recommendation not in {"BUY NOW", "UPCOMING BREAKOUTS"}),
        key=rank_key,
    )[:20]
    return ScanResult(
        scanned_count=len(results), buy_now=buy_now,
        upcoming_breakouts=upcoming, other_candidates=other,
    )