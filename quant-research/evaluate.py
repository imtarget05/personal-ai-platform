#!/usr/bin/env python3
"""
Quant Research Evaluation Pipeline
-----------------------------------
Entry point: fetch data → engineer features → train LSTM → backtest → report.

Usage:
    python evaluate.py --ticker VNM --start 2020-01-01 --end 2023-12-31
    python evaluate.py --ticker ACB --synthetic  # Use synthetic data
"""

import argparse
import json
import logging
import sys
from typing import Dict

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


def run_pipeline(
    ticker: str = "VNM",
    start: str = "2020-01-01",
    end: str = "2023-12-31",
    use_synthetic: bool = False,
    lstm_epochs: int = 30,
    seq_length: int = 20,
) -> Dict:
    """
    Run the full quant research pipeline.

    Steps:
    1. Fetch OHLCV data
    2. Engineer 50+ technical features
    3. Train LSTM time series model
    4. Train XGBoost regime classifier
    5. Run walk-forward backtest
    6. Report metrics
    """
    logger.info(f"=== Quant Research Pipeline ===")
    logger.info(f"Ticker: {ticker} | {start} → {end}")

    # Step 1: Fetch data
    from data.fetcher import fetch_ohlcv

    df = fetch_ohlcv(ticker, start=start, end=end)
    logger.info(f"Data: {len(df)} rows, {df.index[0].date()} → {df.index[-1].date()}")

    # Step 2: Feature engineering
    from features.technical import add_all_features, get_feature_columns

    df_feat = add_all_features(df)
    feature_cols = get_feature_columns(df_feat)
    logger.info(f"Features: {len(feature_cols)} technical indicators")

    # Step 3: Train LSTM
    from models.lstm_model import (
        LSTMPredictor,
        create_sequences,
        train_model,
        predict,
        calculate_metrics as calc_lstm_metrics,
    )

    train_loader, test_loader, info = create_sequences(
        df_feat, feature_cols, target_col="target_1d", seq_length=seq_length
    )

    model = LSTMPredictor(
        input_dim=info["input_dim"],
        hidden_dim=64,
        num_layers=2,
        dropout=0.2,
        use_gru=False,
    )

    history = train_model(model, train_loader, epochs=lstm_epochs, device="cpu")
    lstm_preds, lstm_actuals = predict(model, test_loader, info)
    lstm_metrics = calc_lstm_metrics(lstm_preds, lstm_actuals)

    logger.info(f"LSTM Metrics: MAPE={lstm_metrics.get('mape')}%, "
                f"DirAcc={lstm_metrics.get('directional_accuracy')}%")

    # Step 4: XGBoost ensemble
    from models.ensemble import train_xgboost_classifier, evaluate_ensemble

    xgb_result = train_xgboost_classifier(df_feat, feature_cols)
    if "accuracy" in xgb_result:
        logger.info(f"XGBoost Regime Accuracy: {xgb_result['accuracy']:.2%}")

    # Step 5: Backtest
    from backtesting.engine import BacktestEngine, simple_moving_average_crossover

    engine = BacktestEngine(initial_capital=100_000)
    bt_result = engine.walk_forward(
        df_feat,
        simple_moving_average_crossover,
        train_window=252,
        test_window=63,
        step=63,
        fast_period=20,
        slow_period=50,
    )

    # Compile report
    report = {
        "pipeline": {
            "ticker": ticker,
            "date_range": f"{start} → {end}",
            "data_points": len(df),
            "features": len(feature_cols),
        },
        "lstm_model": lstm_metrics,
        "xgboost_regime": {
            "accuracy": xgb_result.get("accuracy", "N/A"),
            "top_features": (
                xgb_result["feature_importance"].head(5).to_dict("records")
                if "feature_importance" in xgb_result
                else []
            ),
        },
        "backtest": {
            "total_return_pct": bt_result.get("total_return_pct", "N/A"),
            "n_trades": bt_result.get("n_trades", 0),
            "n_windows": bt_result.get("n_windows", 0),
            "metrics": bt_result.get("metrics", {}),
            "avg_window_metrics": bt_result.get("avg_window_metrics", {}),
        },
    }

    return report


def main():
    parser = argparse.ArgumentParser(description="Quant Research Evaluation Pipeline")
    parser.add_argument("--ticker", default="VNM", help="Stock ticker (default: VNM)")
    parser.add_argument("--start", default="2020-01-01", help="Start date")
    parser.add_argument("--end", default=None, help="End date (default: today)")
    parser.add_argument("--synthetic", action="store_true", help="Use synthetic data")
    parser.add_argument("--epochs", type=int, default=30, help="LSTM training epochs")
    parser.add_argument("--output", help="Save report to JSON file")
    args = parser.parse_args()

    report = run_pipeline(
        ticker=args.ticker,
        start=args.start,
        end=args.end or None,
        use_synthetic=args.synthetic,
        lstm_epochs=args.epochs,
    )

    # Print report
    print("\n" + "=" * 60)
    print("📊 QUANT RESEARCH REPORT")
    print("=" * 60)

    print(f"\n📈 Pipeline: {report['pipeline']['ticker']}")
    print(f"   Data: {report['pipeline']['data_points']} points")
    print(f"   Features: {report['pipeline']['features']}")

    print(f"\n🧠 LSTM Model:")
    for k, v in report["lstm_model"].items():
        print(f"   {k}: {v}")

    print(f"\n🌲 XGBoost Regime:")
    print(f"   Accuracy: {report['xgboost_regime']['accuracy']}")

    print(f"\n💰 Backtest:")
    bt = report["backtest"]
    print(f"   Return: {bt['total_return_pct']}%")
    print(f"   Trades: {bt['n_trades']}")
    print(f"   Windows: {bt['n_windows']}")
    for k, v in bt.get("metrics", {}).items():
        print(f"   {k}: {v}")

    if args.output:
        with open(args.output, "w") as f:
            json.dump(report, f, indent=2, default=str)
        print(f"\n📄 Report saved to {args.output}")

    return report


if __name__ == "__main__":
    main()