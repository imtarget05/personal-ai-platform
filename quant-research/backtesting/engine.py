"""
Backtesting Engine
------------------
Walk-forward backtesting engine with transaction cost modeling and slippage.

Chứng minh:
- Backtesting trading strategies
- Walk-forward validation
- Transaction cost & slippage modeling
"""

import logging
import numpy as np
import pandas as pd
from typing import Callable, Dict, List, Optional, Tuple

from backtesting.metrics import calculate_all_metrics

logger = logging.getLogger(__name__)


class BacktestEngine:
    """
    Walk-forward backtesting engine.

    Supports:
    - Signal-based strategies (long/short/flat)
    - Transaction costs (commission + slippage)
    - Walk-forward validation
    - Position sizing
    """

    def __init__(
        self,
        initial_capital: float = 100_000.0,
        commission_pct: float = 0.001,  # 0.1% per trade
        slippage_pct: float = 0.0005,  # 0.05% slippage
        position_size_pct: float = 0.95,  # 95% of capital per trade
    ):
        self.initial_capital = initial_capital
        self.commission_pct = commission_pct
        self.slippage_pct = slippage_pct
        self.position_size_pct = position_size_pct

    def run(
        self,
        df: pd.DataFrame,
        signal_col: str = "signal",
        price_col: str = "close",
    ) -> Dict:
        """
        Run backtest on a DataFrame with signal column.

        Args:
            df: DataFrame with price data and signal column
            signal_col: Column name for trading signals (1=long, -1=short, 0=flat)
            price_col: Column name for price

        Returns:
            Dict with equity curve, trades, and metrics
        """
        df = df.copy()
        df = df.dropna(subset=[price_col, signal_col])

        n = len(df)
        if n < 10:
            return {"error": "Insufficient data"}

        # Initialize tracking
        capital = self.initial_capital
        position = 0  # Number of shares held
        equity = np.zeros(n)
        trades = []
        daily_returns = np.zeros(n)

        for i in range(n):
            price = df[price_col].iloc[i]
            signal = df[signal_col].iloc[i]

            # Execute signal
            if i > 0 and signal != 0 and df[signal_col].iloc[i - 1] != signal:
                # Close existing position
                if position != 0:
                    trade_value = position * price
                    slippage_cost = trade_value * self.slippage_pct
                    commission = trade_value * self.commission_pct
                    capital += trade_value - slippage_cost - commission

                    trades.append({
                        "date": df.index[i],
                        "type": "close",
                        "price": price,
                        "shares": position,
                        "value": trade_value,
                        "capital": capital,
                    })
                    position = 0

                # Open new position
                if signal != 0:
                    invest_amount = capital * self.position_size_pct
                    shares = int(invest_amount / price)
                    if shares > 0:
                        trade_value = shares * price
                        slippage_cost = trade_value * self.slippage_pct
                        commission = trade_value * self.commission_pct
                        capital -= trade_value + slippage_cost + commission
                        position = shares * signal

                        trades.append({
                            "date": df.index[i],
                            "type": "open",
                            "signal": signal,
                            "price": price,
                            "shares": position,
                            "value": trade_value,
                            "capital": capital,
                        })

            # Mark to market
            equity[i] = capital + position * price
            if i > 0:
                daily_returns[i] = (equity[i] / equity[i - 1]) - 1 if equity[i - 1] > 0 else 0

        # Close any remaining position at end
        if position != 0:
            final_price = df[price_col].iloc[-1]
            trade_value = position * final_price
            slippage_cost = trade_value * self.slippage_pct
            commission = trade_value * self.commission_pct
            capital += trade_value - slippage_cost - commission
            position = 0
            equity[-1] = capital

        # Calculate metrics
        returns_series = pd.Series(daily_returns, index=df.index)
        metrics = calculate_all_metrics(returns_series)

        return {
            "equity_curve": pd.Series(equity, index=df.index),
            "returns": returns_series,
            "trades": pd.DataFrame(trades) if trades else pd.DataFrame(),
            "metrics": metrics,
            "final_capital": round(capital, 2),
            "total_return_pct": round((capital / self.initial_capital - 1) * 100, 2),
            "n_trades": len(trades) // 2,  # Each round trip = 2 trades
        }

    def walk_forward(
        self,
        df: pd.DataFrame,
        signal_generator: Callable,
        train_window: int = 252,
        test_window: int = 63,
        step: int = 21,
        **signal_kwargs,
    ) -> Dict:
        """
        Walk-forward validation.

        Args:
            df: Full DataFrame
            signal_generator: Function(df_train) -> signal_series for test period
            train_window: Training window size (days)
            test_window: Test window size (days)
            step: Step size for rolling forward
            **signal_kwargs: Additional args for signal_generator

        Returns:
            Dict with combined results and per-window metrics
        """
        n = len(df)
        results = []
        all_signals = pd.Series(0.0, index=df.index)

        for start in range(0, n - train_window - test_window, step):
            train_end = start + train_window
            test_end = train_end + test_window

            train_df = df.iloc[start:train_end]
            test_df = df.iloc[train_end:test_end]

            if len(test_df) < 10:
                continue

            # Generate signals on test period
            signals = signal_generator(train_df, test_df, **signal_kwargs)
            test_df = test_df.copy()
            test_df["signal"] = signals

            # Run backtest on this window
            result = self.run(test_df)
            result["window_start"] = test_df.index[0]
            result["window_end"] = test_df.index[-1]
            results.append(result)

            # Accumulate signals
            all_signals.iloc[train_end:test_end] = signals

        if not results:
            return {"error": "No windows processed"}

        # Run combined backtest
        df = df.copy()
        df["signal"] = all_signals
        combined = self.run(df)

        combined["window_results"] = results
        combined["n_windows"] = len(results)

        # Average metrics across windows
        avg_metrics = {}
        for key in ["sharpe_ratio", "max_drawdown_pct", "win_rate_pct", "profit_factor"]:
            values = [r["metrics"].get(key, 0) for r in results if "metrics" in r]
            if values:
                avg_metrics[f"avg_{key}"] = round(np.mean(values), 3)
                avg_metrics[f"std_{key}"] = round(np.std(values), 3)

        combined["avg_window_metrics"] = avg_metrics

        logger.info(
            f"Walk-forward: {len(results)} windows, "
            f"avg Sharpe={avg_metrics.get('avg_sharpe_ratio', 'N/A')}"
        )

        return combined


def simple_moving_average_crossover(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    fast_period: int = 20,
    slow_period: int = 50,
) -> pd.Series:
    """
    Simple MA crossover signal generator.

    Returns:
        Signal series: 1 (long), -1 (short), 0 (flat)
    """
    # Calculate MAs on combined data for continuity
    combined = pd.concat([train_df, test_df])
    fast_ma = combined["close"].rolling(window=fast_period).mean()
    slow_ma = combined["close"].rolling(window=slow_period).mean()

    # Generate signals on test portion
    test_fast = fast_ma.iloc[-len(test_df):]
    test_slow = slow_ma.iloc[-len(test_df):]

    signals = pd.Series(0.0, index=test_df.index)
    signals[test_fast > test_slow] = 1.0
    signals[test_fast < test_slow] = -1.0

    return signals


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    from data.fetcher import fetch_ohlcv

    df = fetch_ohlcv("VNM", start="2020-01-01", end="2023-12-31")

    engine = BacktestEngine(initial_capital=100_000)

    # Test simple MA crossover
    result = engine.walk_forward(
        df,
        simple_moving_average_crossover,
        train_window=252,
        test_window=63,
        step=63,
        fast_period=20,
        slow_period=50,
    )

    if "metrics" in result:
        print(f"\nBacktest Results:")
        print(f"  Total Return: {result['total_return_pct']}%")
        print(f"  Final Capital: ${result['final_capital']:,.2f}")
        print(f"  Trades: {result['n_trades']}")
        print(f"\nKey Metrics:")
        for k, v in result["metrics"].items():
            print(f"  {k}: {v}")
        print(f"\nWalk-forward windows: {result.get('n_windows', 0)}")
        print(f"Avg metrics: {result.get('avg_window_metrics', {})}")