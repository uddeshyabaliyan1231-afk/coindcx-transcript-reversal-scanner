import requests
import time
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

# ================= CONFIGURATION =================

BASE_URL = "https://public.coindcx.com"
INSTRUMENTS_URL = (
    "https://api.coindcx.com/exchange/v1/derivatives/futures/data/"
    "active_instruments?margin_currency_short_name[]=USDT"
)

TIMEFRAME = "5"
CANDLE_LIMIT = 100
MAX_WORKERS = 5
REQUEST_TIMEOUT = 15

# ==================================================


def get_instruments():
    """Fetch all active USDT futures instruments."""

    try:
        response = requests.get(
            INSTRUMENTS_URL,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        data = response.json()

        instruments = []

        if isinstance(data, list):
            for item in data:
                if isinstance(item, str):
                    instruments.append(item)
                elif isinstance(item, dict):
                    symbol = (
                        item.get("pair")
                        or item.get("symbol")
                        or item.get("instrument")
                    )
                    if symbol:
                        instruments.append(symbol)

        elif isinstance(data, dict):
            for item in data.get("data", []):
                if isinstance(item, str):
                    instruments.append(item)
                elif isinstance(item, dict):
                    symbol = (
                        item.get("pair")
                        or item.get("symbol")
                        or item.get("instrument")
                    )
                    if symbol:
                        instruments.append(symbol)

        return sorted(set(instruments))

    except Exception as error:
        print("Instrument error:", error)
        return []


def get_candles(pair):
    """Fetch 5-minute futures candles."""

    end_time = int(time.time())
    start_time = end_time - (CANDLE_LIMIT * 5 * 60)

    url = f"{BASE_URL}/market_data/candlesticks"

    params = {
        "pair": pair,
        "from": start_time,
        "to": end_time,
        "resolution": TIMEFRAME,
        "pcode": "f"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        data = response.json()

        if isinstance(data, dict):
            data = data.get("data", [])

        candles = []

        for item in data:
            if isinstance(item, dict):
                candles.append({
                    "time": float(item.get("time", 0)),
                    "open": float(item.get("open", 0)),
                    "high": float(item.get("high", 0)),
                    "low": float(item.get("low", 0)),
                    "close": float(item.get("close", 0)),
                    "volume": float(item.get("volume", 0))
                })

            elif isinstance(item, list) and len(item) >= 6:
                candles.append({
                    "time": float(item[0]),
                    "open": float(item[1]),
                    "high": float(item[2]),
                    "low": float(item[3]),
                    "close": float(item[4]),
                    "volume": float(item[5])
                })

        candles.sort(key=lambda x: x["time"])
        return candles

    except Exception:
        return []


def ema(values, period):
    """Calculate exponential moving average."""

    if len(values) < period:
        return []

    multiplier = 2 / (period + 1)
    result = [sum(values[:period]) / period]

    for price in values[period:]:
        result.append(
            (price - result[-1]) * multiplier + result[-1]
        )

    return result


def candle_strength(candle):
    """Return candle body strength as a percentage of range."""

    candle_range = candle["high"] - candle["low"]

    if candle_range <= 0:
        return 0

    body = abs(candle["close"] - candle["open"])
    return (body / candle_range) * 100


def analyze_coin(pair):
    candles = get_candles(pair)

    if len(candles) < 60:
        return None

    # Ignore the currently forming candle.
    candles = candles[:-1]

    if len(candles) < 55:
        return None

    closes = [c["close"] for c in candles]

    ema20 = ema(closes, 20)
    ema50 = ema(closes, 50)

    if not ema20 or not ema50:
        return None

    latest = candles[-1]
    previous = candles[-2]

    current_ema20 = ema20[-1]
    previous_ema20 = ema20[-4]
    current_ema50 = ema50[-1]

    # Recent market structure levels.
    recent = candles[-21:-2]

    if len(recent) < 15:
        return None

    recent_high = max(c["high"] for c in recent)
    recent_low = min(c["low"] for c in recent)

    # Previous local structure levels for BOS.
    structure = candles[-9:-2]

    local_high = max(c["high"] for c in structure)
    local_low = min(c["low"] for c in structure)

    # Volume expansion.
    recent_volumes = [c["volume"] for c in candles[-21:-1]]
    average_volume = sum(recent_volumes) / len(recent_volumes)

    volume_confirmed = (
        average_volume > 0
        and latest["volume"] > average_volume * 1.2
    )

    # Trend before reversal.
    bullish_trend = (
        current_ema20 > current_ema50
        and current_ema20 > previous_ema20
        and closes[-5] > current_ema50
    )

    bearish_trend = (
        current_ema20 < current_ema50
        and current_ema20 < previous_ema20
        and closes[-5] < current_ema50
    )

    # Liquidity sweep: price crosses a level but closes back inside.
    sell_sweep = (
        latest["high"] > recent_high
        and latest["close"] < recent_high
    )

    buy_sweep = (
        latest["low"] < recent_low
        and latest["close"] > recent_low
    )

    # Strong opposite-direction candle.
    strong_red = (
        latest["close"] < latest["open"]
        and candle_strength(latest) >= 55
    )

    strong_green = (
        latest["close"] > latest["open"]
        and candle_strength(latest) >= 55
    )

    # Break of local market structure.
    bearish_bos = latest["close"] < local_low
    bullish_bos = latest["close"] > local_high

    # Retest and rejection of the broken structure level.
    sell_retest = (
        latest["high"] >= local_low
        and latest["close"] < local_low
        and latest["close"] < latest["open"]
    )

    buy_retest = (
        latest["low"] <= local_high
        and latest["close"] > local_high
        and latest["close"] > latest["open"]
    )

    # Reversal setup scoring.
    sell_score = 0
    buy_score = 0

    if bullish_trend:
        sell_score += 1

    if bearish_trend:
        buy_score += 1

    if sell_sweep:
        sell_score += 2

    if buy_sweep:
        buy_score += 2

    if strong_red:
        sell_score += 1

    if strong_green:
        buy_score += 1

    if bearish_bos:
        sell_score += 2

    if bullish_bos:
        buy_score += 2

    if sell_retest:
        sell_score += 2

    if buy_retest:
        buy_score += 2

    if volume_confirmed:
        sell_score += 1
        buy_score += 1

    # Only return a signal when reversal confirmation is strong.
    if sell_score >= 6 and sell_score > buy_score:
        return {
            "coin": pair,
            "signal": "SELL",
            "score": sell_score,
            "price": latest["close"],
            "level": local_low,
            "time": latest["time"]
        }

    if buy_score >= 6 and buy_score > sell_score:
        return {
            "coin": pair,
            "signal": "BUY",
            "score": buy_score,
            "price": latest["close"],
            "level": local_high,
            "time": latest["time"]
        }

    return None


def run_scanner():
    print("\n======================================")
    print(" COINDCX TRANSCRIPT REVERSAL SCANNER")
    print(" TIMEFRAME: 5 MINUTES")
    print("======================================\n")

    instruments = get_instruments()

    if not instruments:
        print("No instruments received. Check API connection.")
        return

    print("Total instruments found:", len(instruments))
    print("Scanning all available instruments...\n")

    results = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(analyze_coin, pair): pair
            for pair in instruments
        }

        for future in as_completed(futures):
            try:
                result = future.result()

                if result:
                    results.append(result)

                    print(
                        f"{result['signal']} | "
                        f"{result['coin']} | "
                        f"Price: {result['price']} | "
                        f"Score: {result['score']}/9"
                    )

            except Exception:
                continue

    print("\n========== SCAN COMPLETE ==========")

    if not results:
        print("No confirmed BUY/SELL signals right now.")
    else:
        results.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        print("\nFINAL SIGNALS:\n")

        for result in results:
            print(
                f"{result['signal']} | "
                f"{result['coin']} | "
                f"Entry reference: {result['price']} | "
                f"Structure level: {result['level']} | "
                f"Score: {result['score']}/9"
            )


if __name__ == "__main__":
    while True:
        run_scanner()
        print("\nNext scan in 60 seconds...")
        time.sleep(60)
