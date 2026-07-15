# 📈 AI Quantitative Research Module

**Dành cho JD2: AI Quantitative Researcher Intern**

Module này chứng minh kiến thức về:
- Time Series Forecasting với PyTorch LSTM
- Backtesting trading strategies
- Feature Engineering từ OHLCV data
- Portfolio Optimization & Risk Management

---

## 📂 Cấu trúc

```
quant-research/
├── data/
│   └── fetcher.py              # Lấy OHLCV data từ Yahoo Finance / CSV
├── features/
│   └── technical.py            # 50+ technical indicators (RSI, MACD, BB...)
├── models/
│   ├── lstm_model.py           # LSTM/GRU time series model (PyTorch)
│   └── ensemble.py             # XGBoost + LSTM ensemble strategy
├── backtesting/
│   ├── engine.py               # Backtesting engine với walk-forward
│   └── metrics.py              # Sharpe, Sortino, Max DD, Calmar
├── evaluate.py                 # Entry point: train → backtest → report
├── requirements.txt            # Dependencies
└── notebooks/
    └── demo.ipynb              # Demo notebook
```

---

## 🚀 Quick Start

```bash
cd quant-research
pip install -r requirements.txt
python evaluate.py --ticker VNM --start 2020-01-01 --end 2023-12-31
```

---

## 📊 Key Metrics Produced

| Metric | Mục đích |
|--------|----------|
| Sharpe Ratio | Risk-adjusted return |
| Max Drawdown | Worst peak-to-trough loss |
| Calmar Ratio | Return / Max DD |
| Win Rate | % profitable trades |
| Profit Factor | Gross profit / gross loss |
| MAPE | Mean Absolute Percentage Error (forecast) |