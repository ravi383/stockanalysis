from math import isfinite

from rtd.models import AnalysisRequest, AnalysisResult


MIN_HISTORY = 220


def _ema(values: list[float], period: int) -> list[float]:
    multiplier = 2 / (period + 1)
    result = [values[0]]
    for value in values[1:]:
        result.append((value * multiplier) + (result[-1] * (1 - multiplier)))
    return result


def _rsi(values: list[float], period: int = 14) -> float:
    changes = [current - previous for previous, current in zip(values, values[1:])]
    recent = changes[-period:]
    gains = sum(max(change, 0) for change in recent) / period
    losses = sum(max(-change, 0) for change in recent) / period
    if losses == 0:
        return 100.0 if gains else 50.0
    return 100 - (100 / (1 + gains / losses))


def analyze(request: AnalysisRequest) -> AnalysisResult:
    candles = request.candles
    closes = [candle.close for candle in candles]
    latest = candles[-1]
    quality: list[str] = []
    if len(candles) < MIN_HISTORY:
        quality.append(f"Insufficient history: {len(candles)} candles; {MIN_HISTORY} required")

    ema_20 = _ema(closes, 20)[-1]
    ema_50 = _ema(closes, 50)[-1]
    ema_100 = _ema(closes, 100)[-1]
    ema_200_values = _ema(closes, 200)
    dema_200 = 2 * ema_200_values[-1] - _ema(ema_200_values, 200)[-1]
    rsi = _rsi(closes)
    macd_line = _ema(closes, 12)[-1] - _ema(closes, 26)[-1]
    macd_signal = _ema(
        [fast - slow for fast, slow in zip(_ema(closes, 12), _ema(closes, 26))], 9
    )[-1]
    true_ranges = [
        max(candle.high - candle.low, abs(candle.high - candles[index - 1].close),
            abs(candle.low - candles[index - 1].close))
        for index, candle in enumerate(candles)
        if index > 0
    ]
    atr = sum(true_ranges[-14:]) / min(14, len(true_ranges))
    average_volume = sum(candle.volume for candle in candles[-21:-1]) / min(20, len(candles) - 1)
    rvol = latest.volume / average_volume if average_volume > 0 else None
    resistance = max(candle.high for candle in candles[-21:-1])
    breakout = latest.close > resistance
    above_dema = latest.close > dema_200
    near_resistance = latest.close <= resistance and latest.close >= resistance * 0.98

    metrics = {
        "ema_20": ema_20,
        "ema_50": ema_50,
        "ema_100": ema_100,
        "dema_200": dema_200,
        "rsi_14": rsi,
        "macd_line": macd_line,
        "macd_signal": macd_signal,
        "atr_14": atr,
        "atr_percent": atr / latest.close * 100,
        "relative_volume": rvol,
        "resistance_20d": resistance,
        "above_200_dema": above_dema,
        "breakout_confirmed": breakout,
    }
    bullish_checks = [above_dema, latest.close > ema_20, latest.close > ema_50,
                      rsi >= 55, macd_line > macd_signal, rvol is not None and rvol >= 2]
    score = round(100 * sum(bullish_checks) / len(bullish_checks))
    confirmed = len(candles) >= MIN_HISTORY and breakout and rvol is not None and rvol >= 2 and above_dema

    strategies: list[str] = []
    reasons: list[str] = []
    risks: list[str] = []
    if above_dema:
        strategies.append("200 DEMA trend")
        reasons.append(f"Close is above 200 DEMA ({dema_200:.2f})")
    if breakout:
        strategies.append("20-day resistance breakout")
        reasons.append(f"Close {latest.close:.2f} is above prior 20-session high {resistance:.2f}")
    if rvol is not None and rvol >= 2:
        strategies.append("High relative volume")
        reasons.append(f"Relative volume is {rvol:.2f}x the preceding 20-session average")
    if rsi >= 55:
        reasons.append(f"RSI(14) is {rsi:.1f}, above the 55 momentum threshold")
    if macd_line > macd_signal:
        reasons.append("MACD line is above its signal line")

    if quality:
        recommendation = "INSUFFICIENT DATA"
        reasons = []
        risks.append("No recommendation is made until the minimum daily history is available")
    elif confirmed:
        recommendation = "BUY NOW" if score >= 67 else "WAIT FOR PULLBACK"
    elif near_resistance and above_dema:
        recommendation = "UPCOMING BREAKOUTS"
        risks.append("Resistance has not yet been cleared by a candle close")
    else:
        recommendation = "WATCHLIST" if score >= 50 else "AVOID"
        risks.append("The confirmed breakout conditions are not met")

    if rvol is None or rvol < 2:
        risks.append("Relative volume is below the 2x confirmation threshold or unavailable")
    if not above_dema:
        risks.append("Price is not above its 200 DEMA")

    entry_range = stop_loss = target_1 = target_2 = None
    if recommendation == "BUY NOW":
        entry_range = [round(latest.close, 2), round(latest.close + 0.25 * atr, 2)]
        stop_loss = round(latest.close - 1.5 * atr, 2)
        risk = latest.close - stop_loss
        target_1 = round(latest.close + 2 * risk, 2)
        target_2 = round(latest.close + 3 * risk, 2)
        risks.append("Levels use a basic ATR model and do not account for gaps, slippage, or nearby resistance")

    return AnalysisResult(
        symbol=request.symbol.upper(), company_name=request.company_name, sector=request.sector,
        recommendation=recommendation, score=score, current_price=latest.close,
        data_source=request.data_source, data_timestamp=request.data_timestamp,
        metrics={key: round(value, 4) if isinstance(value, float) and isfinite(value) else value
                 for key, value in metrics.items()},
        strategies=strategies, reasons=reasons, risks=risks, entry_range=entry_range,
        stop_loss=stop_loss, target_1=target_1, target_2=target_2, data_quality=quality,
    )