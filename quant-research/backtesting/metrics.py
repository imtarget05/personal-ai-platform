"""
Performance Metrics for Trading Strategies
-------------------------------------------
Sharpe ratio, Sortino ratio, Max Drawdown, Calmar ratio, Win rate, Profit factor.
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, Optional

logger = logging.getLogger(__name__)


def calculate_all_metrics(returns: pd.Series) -> Dict:
    """
    Calculate comprehensive performance metrics from a returns series.

    Args:
        returns: Series of daily returns (decimal, not percentage)

    Returns:
        Dict with all metrics
    """
    returns = returns.dropna()

    if len(returns) < 5:
        return {"error": "Insufficient data points"}

    # Basic stats
    total_return = (1 + returns).prod() - 1
    n_days = len(returns)
    n_years = n_days / 252

    # Annualized metrics
    annualized_return = (1 + total_return) ** (1 / n_years) - 1 if n_years > 0 else 0
    annualized_vol = returns.std() * np.sqrt(252)

    # Risk-free rate (assume 4% annual = 0.04)
    rf_annual = 0.04
    rf_daily = rf_annual / 252

    # ── Sharpe Ratio ────────────────────────────────────────────────
    excess_returns = returns - rf_daily
    sharpe = (excess_returns.mean() / returns.std() * np.sqrt(252)) if returns.std() > 0 else 0

    # ── Sortino Ratio ────────────────────────────────────────────────
    downside_returns = returns[returns < 0]
    downside_std = downside_returns.std() * np.sqrt(252) if len(downside_returns) > 0 else 0.0001
    sortino = ((annualized_return - rf_annual) / downside_std) if downside_std > 0 else 0

    # ── Maximum Drawdown ────────────────────────────────────────────
    cumulative = (1 + returns).cumprod()
    running_max = cumulative.cummax()
    drawdown = (cumulative - running_max) / running_max
    max_drawdown = drawdown.min()
    max_drawdown_pct = abs(max_drawdown) * 100
    max_drawdown_duration = _max_drawdown_duration(drawdown)

    # ── Calmar Ratio ─────────────────────────────────────────────────
    calmar = annualized_return / abs(max_drawdown) if abs(max_drawdown) > 0 else 0
    calmar = max(calmar, -10)  # Cap extreme values

    # ── Win Rate ─────────────────────────────────────────────────────
    winning_days = (returns > 0).sum()
    total_trading_days = (returns != 0).sum()
    win_rate = winning_days / total_trading_days if total_trading_days > 0 else 0

    # ── Profit Factor ────────────────────────────────────────────────
    gross_profit = returns[returns > 0].sum()
    gross_loss = abs(returns[returns < 0].sum())
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

    # ── Average Win / Loss ───────────────────────────────────────────
    avg_win = returns[returns > 0].mean() if winning_days > 0 else 0
    avg_loss = returns[returns < 0].mean() if (total_trading_days - winning_days) > 0 else 0

    return {
        "total_return_pct": round(total_return * 100, 2),
        "annualized_return_pct": round(annualized_return * 100, 2),
        "annualized_volatility_pct": round(annualized_vol * 100, 2),
        "sharpe_ratio": round(sharpe, 3),
        "sortino_ratio": round(sortino, 3),
        "max_drawdown_pct": round(max_drawdown_pct, 2),
        "max_drawdown_duration_days": max_drawdown_duration,
        "calmar_ratio": round(calmar, 3),
        "win_rate_pct": round(win_rate * 100, 2),
        "profit_factor": round(profit_factor, 3),
        "avg_win_pct": round(avg_win * 100, 3),
        "avg_loss_pct": round(avg_loss * 100, 3),
        "n_trading_days": int(total_trading_days),
        "n_winning_days": int(winning_days),
    }


def _max_drawdown_duration(drawdown_series: pd.Series) -> int:
    """Calculate the longest drawdown period in days."""
    is_in_drawdown = drawdown_series < 0
    if not is_in_drawdown.any():
        return 0

    # Find the longest consecutive drawdown period
    drawdown_groups = (is_in_drawdown != is_in_drawdown.shift()).cumsum()
    drawdown_lengths = is_in_drawdown.groupby(drawdown_groups).sum()

    return int(drawdown_lengths.max()) if len(drawdown_lengths) > 0 else 0


def calculate_rolling_sharpe(
    returns: pd.Series,
    window: int = 63,
) -> pd.Series:
    """Calculate rolling Sharpe ratio over a window."""
    rolling_mean = returns.rolling(window=window).mean() * 252
    rolling_std = returns.rolling(window=window).std() * np.sqrt(252)
    rolling_sharpe = rolling_mean / rolling_std.replace(0, np.nan)
    return rolling_sharpe


def compare_strategies(
    strategy_returns: Dict[str, pd.Series],
) -> pd.DataFrame:
    """
    Compare multiple strategies side-by-side.

    Args:
        strategy_returns: Dict of {strategy_name: returns_series}

    Returns:
        DataFrame with metrics for each strategy
    """
    results = []
    for name, returns in strategy_returns.items():
        metrics = calculate_all_metrics(returns)
        metrics["strategy"] = name
        results.append(metrics)

    df = pd.DataFrame(results)
    df.set_index("strategy", inplace=True)
    return df


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Test with random returns
    np.random.seed(42)
    random_returns = pd.Series(
        np.random.normal(0.0005, 0.015, 1000), name="random_strategy"
    )
    buy_hold_returns = pd.Series(
        np.random.normal(0.0008, 0.012, 1000), name="buy_and_hold"
    )

    comparison = compare_strategies({
        "random": random_returns,
        "buy_hold": buy_hold_returns,
    })

    print("\nStrategy Comparison:")
    print(comparison.round(3).to_string())