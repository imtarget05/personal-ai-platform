"""
Technical Indicators & Feature Engineering
-------------------------------------------
Tạo 50+ derived features từ OHLCV data cho ML models.

Bao gồm:
- Trend indicators (SMA, EMA, MACD)
- Momentum indicators (RSI, Stochastic, Williams %R)
- Volatility indicators (Bollinger Bands, ATR)
- Volume indicators (OBV, Volume SMA)
- Statistical features (rolling z-score, skew, kurtosis)
- Price pattern features
"""

import logging
import numpy as np
import pandas as pd
from typing import List, Optional

logger = logging.getLogger(__name__)


def add_all_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add all technical indicators and derived features to the DataFrame.
    Returns a new DataFrame with added columns.
    """
    df = df.copy()

    # ── Trend Indicators ──────────────────────────────────────────────
    df = _add_trend_indicators(df)

    # ── Momentum Indicators ───────────────────────────────────────────
    df = _add_momentum_indicators(df)

    # ── Volatility Indicators ─────────────────────────────────────────
    df = _add_volatility_indicators(df)

    # ── Volume Indicators ─────────────────────────────────────────────
    df = _add_volume_indicators(df)

    # ── Statistical Features ──────────────────────────────────────────
    df = _add_statistical_features(df)

    # ── Price Pattern Features ────────────────────────────────────────
    df = _add_price_pattern_features(df)

    # ── Target: Future return (for supervised learning) ───────────────
    df["target_1d"] = df["close"].pct_change(-1)  # Next day return
    df["target_5d"] = df["close"].pct_change(-5).shift(-5)  # 5-day forward return
    df["target_20d"] = df["close"].pct_change(-20).shift(-20)  # 20-day forward return

    # Drop NaN rows from indicator computation
    df.dropna(inplace=True)

    logger.info(f"Added features: {len(df.columns)} total columns")
    return df


def _add_trend_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """SMA, EMA, MACD, Ichimoku-like features."""
    # Simple Moving Averages
    for period in [5, 10, 20, 50, 200]:
        df[f"sma_{period}"] = df["close"].rolling(window=period).mean()
        df[f"close_sma_{period}_ratio"] = df["close"] / df[f"sma_{period}"] - 1

    # Exponential Moving Averages
    for period in [12, 26]:
        df[f"ema_{period}"] = df["close"].ewm(span=period, adjust=False).mean()
        df[f"close_ema_{period}_ratio"] = df["close"] / df[f"ema_{period}"] - 1

    # MACD
    ema_12 = df["close"].ewm(span=12, adjust=False).mean()
    ema_26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = ema_12 - ema_26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_histogram"] = df["macd"] - df["macd_signal"]
    df["macd_histogram_change"] = df["macd_histogram"].diff()

    return df


def _add_momentum_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """RSI, Stochastic, Williams %R, ROC, CCI."""
    # RSI (Relative Strength Index)
    for period in [6, 14, 21]:
        delta = df["close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)
        avg_gain = gain.rolling(window=period).mean()
        avg_loss = loss.rolling(window=period).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        df[f"rsi_{period}"] = 100 - (100 / (1 + rs))

    # Stochastic Oscillator
    low_14 = df["low"].rolling(window=14).min()
    high_14 = df["high"].rolling(window=14).max()
    df["stoch_k"] = 100 * (df["close"] - low_14) / (high_14 - low_14).replace(0, np.nan)
    df["stoch_d"] = df["stoch_k"].rolling(window=3).mean()

    # Williams %R
    df["williams_r"] = -100 * (high_14 - df["close"]) / (high_14 - low_14).replace(0, np.nan)

    # Rate of Change
    for period in [5, 10, 20]:
        df[f"roc_{period}"] = df["close"].pct_change(period) * 100

    # CCI (Commodity Channel Index)
    tp = (df["high"] + df["low"] + df["close"]) / 3  # Typical Price
    sma_20 = tp.rolling(window=20).mean()
    mad_20 = tp.rolling(window=20).apply(lambda x: np.abs(x - x.mean()).mean())
    df["cci"] = (tp - sma_20) / (0.015 * mad_20.replace(0, np.nan))

    return df


def _add_volatility_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Bollinger Bands, ATR, Keltner Channels."""
    # Bollinger Bands
    for period in [20]:
        sma = df["close"].rolling(window=period).mean()
        std = df["close"].rolling(window=period).std()
        df["bb_middle"] = sma
        df["bb_upper"] = sma + 2 * std
        df["bb_lower"] = sma - 2 * std
        df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / sma
        df["bb_position"] = (df["close"] - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"]).replace(0, np.nan)

    # ATR (Average True Range)
    high_low = df["high"] - df["low"]
    high_close = np.abs(df["high"] - df["close"].shift())
    low_close = np.abs(df["low"] - df["close"].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    for period in [7, 14]:
        df[f"atr_{period}"] = tr.rolling(window=period).mean()
        df[f"atr_{period}_pct"] = df[f"atr_{period}"] / df["close"] * 100

    # Historical Volatility (rolling std of log returns)
    log_returns = np.log(df["close"] / df["close"].shift(1))
    for period in [10, 21, 63]:
        df[f"volatility_{period}d"] = log_returns.rolling(window=period).std() * np.sqrt(252)

    return df


def _add_volume_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """OBV, Volume SMA, Volume Price Trend."""
    # On-Balance Volume
    obv = (np.sign(df["close"].diff()) * df["volume"]).fillna(0).cumsum()
    df["obv"] = obv
    df["obv_sma_20"] = obv.rolling(window=20).mean()
    df["obv_ratio"] = obv / df["obv_sma_20"].replace(0, np.nan)

    # Volume SMA ratio
    for period in [5, 20]:
        df[f"volume_sma_{period}"] = df["volume"].rolling(window=period).mean()
        df[f"volume_ratio_{period}"] = df["volume"] / df[f"volume_sma_{period}"].replace(0, np.nan)

    # Volume Price Trend
    vpt = (df["volume"] * df["close"].pct_change()).fillna(0).cumsum()
    df["vpt"] = vpt

    # Money Flow Index
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    money_flow = typical_price * df["volume"]
    positive_flow = money_flow.where(typical_price > typical_price.shift(1), 0).rolling(14).sum()
    negative_flow = money_flow.where(typical_price < typical_price.shift(1), 0).rolling(14).sum()
    mfi = 100 - (100 / (1 + positive_flow / negative_flow.replace(0, np.nan)))
    df["mfi"] = mfi

    return df


def _add_statistical_features(df: pd.DataFrame) -> pd.DataFrame:
    """Rolling z-score, skew, kurtosis, autocorrelation."""
    log_returns = np.log(df["close"] / df["close"].shift(1))

    for period in [10, 20, 50]:
        # Rolling z-score of close price
        rolling_mean = df["close"].rolling(window=period).mean()
        rolling_std = df["close"].rolling(window=period).std()
        df[f"close_zscore_{period}"] = (df["close"] - rolling_mean) / rolling_std.replace(0, np.nan)

        # Rolling skew and kurtosis of returns
        df[f"return_skew_{period}"] = log_returns.rolling(window=period).skew()
        df[f"return_kurtosis_{period}"] = log_returns.rolling(window=period).kurt()

        # Rolling autocorrelation
        df[f"return_autocorr_{period}"] = (
            log_returns.rolling(window=period)
            .apply(lambda x: x.autocorr() if len(x) > 1 else np.nan)
        )

    # Serial correlation features
    for lag in [1, 2, 3, 5]:
        df[f"return_lag_{lag}"] = log_returns.shift(lag)
        df[f"close_lag_{lag}"] = df["close"].shift(lag)

    return df


def _add_price_pattern_features(df: pd.DataFrame) -> pd.DataFrame:
    """Candlestick patterns and price action features."""
    # Body and shadows
    df["body"] = df["close"] - df["open"]
    df["body_abs"] = np.abs(df["body"])
    df["upper_shadow"] = df["high"] - df[["open", "close"]].max(axis=1)
    df["lower_shadow"] = df[["open", "close"]].min(axis=1) - df["low"]
    df["body_pct"] = df["body_abs"] / (df["high"] - df["low"]).replace(0, np.nan)

    # Price range features
    df["range"] = df["high"] - df["low"]
    df["range_pct"] = df["range"] / df["close"] * 100
    df["gap"] = df["open"] - df["close"].shift(1)
    df["gap_pct"] = df["gap"] / df["close"].shift(1) * 100

    # Consecutive up/down days
    df["up_day"] = (df["close"] > df["open"]).astype(int)
    df["consecutive_up"] = df["up_day"] * (df["up_day"].groupby((df["up_day"] != df["up_day"].shift()).cumsum()).cumsum())
    df["consecutive_down"] = (1 - df["up_day"]) * ((1 - df["up_day"]).groupby(((1 - df["up_day"]) != (1 - df["up_day"]).shift()).cumsum()).cumsum())

    return df


def get_feature_columns(df: pd.DataFrame) -> List[str]:
    """Get list of feature column names (exclude OHLCV and targets)."""
    exclude = {"open", "high", "low", "close", "volume"}
    targets = {"target_1d", "target_5d", "target_20d"}
    return [c for c in df.columns if c not in exclude and c not in targets]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Test with synthetic data
    from data.fetcher import fetch_ohlcv

    df = fetch_ohlcv("VNM", start="2023-01-01", end="2023-12-31")
    df_feat = add_all_features(df)

    features = get_feature_columns(df_feat)
    print(f"Total features: {len(features)}")
    print(f"Feature names: {features[:10]}...")
    print(f"\nShape: {df_feat.shape}")
    print(f"\nSample:\n{df_feat[features[:5]].head()}")