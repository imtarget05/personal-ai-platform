"""
Ensemble Strategy Model
-----------------------
Kết hợp XGBoost regime classification + LSTM return prediction.

Chứng minh:
- Ensemble methods (ML/DL combination)
- Model evaluation & comparison
- Feature importance analysis
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def train_xgboost_classifier(
    df: pd.DataFrame,
    feature_cols: List[str],
    test_size: float = 0.2,
) -> Dict:
    """
    Train XGBoost classifier for market regime detection (Up/Down/Flat).

    Args:
        df: DataFrame with features and target_1d
        feature_cols: Feature column names
        test_size: Proportion for test set

    Returns:
        Dict with model, metrics, feature_importance
    """
    try:
        import xgboost as xgb
        from sklearn.metrics import accuracy_score, classification_report

        # Create regime labels from returns
        df = df.copy()
        df["regime"] = pd.cut(
            df["target_1d"],
            bins=[-np.inf, -0.005, 0.005, np.inf],
            labels=[0, 1, 2],  # 0=down, 1=flat, 2=up
        ).astype(int)

        # Remove NaN
        valid = df[feature_cols + ["regime"]].dropna()

        X = valid[feature_cols].values
        y = valid["regime"].values

        # Chronological split
        split_idx = int(len(X) * (1 - test_size))
        X_train, X_test = X[:split_idx], X[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]

        # Handle class imbalance
        class_weights = dict(zip(*np.unique(y_train, return_counts=True)))
        max_count = max(class_weights.values())
        scale_pos_weight = {
            k: max_count / v for k, v in class_weights.items()
        }

        model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            eval_metric="mlogloss",
            early_stopping_rounds=10,
        )

        model.fit(
            X_train,
            y_train,
            eval_set=[(X_test, y_test)],
            verbose=False,
        )

        y_pred = model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)

        # Feature importance
        importance = pd.DataFrame(
            {"feature": feature_cols, "importance": model.feature_importances_}
        ).sort_values("importance", ascending=False)

        report = classification_report(y_test, y_pred, output_dict=True)

        logger.info(
            f"XGBoost accuracy: {accuracy:.2%} "
            f"(n_train={len(X_train)}, n_test={len(X_test)})"
        )

        return {
            "model": model,
            "accuracy": round(accuracy, 4),
            "classification_report": report,
            "feature_importance": importance.head(20),
            "n_features": len(feature_cols),
        }

    except ImportError:
        logger.warning("xgboost not installed. Skipping ensemble training.")
        return {"error": "xgboost not installed"}
    except Exception as e:
        logger.error(f"XGBoost training failed: {e}")
        return {"error": str(e)}


def ensemble_predict(
    lstm_preds: np.ndarray,
    xgb_regime_probs: np.ndarray,
    regime_map: Optional[Dict] = None,
) -> np.ndarray:
    """
    Combine LSTM predictions with XGBoost regime probabilities.

    Strategy:
        - If regime=down (0): Reduce position size / apply negative bias
        - If regime=flat (1): Reduce magnitude
        - If regime=up (2): Full conviction

    Args:
        lstm_preds: LSTM return predictions
        xgb_regime_probs: XGBoost regime probabilities (n_samples x 3)

    Returns:
        Adjusted return predictions
    """
    if regime_map is None:
        regime_map = {0: 0.5, 1: 0.3, 2: 1.0}  # down, flat, up conviction

    adjusted = np.zeros_like(lstm_preds)

    for i in range(len(lstm_preds)):
        if i < len(xgb_regime_probs):
            # Weighted average by regime conviction
            probs = xgb_regime_probs[i]
            conviction = sum(
                regime_map[j] * probs[j] for j in range(len(probs))
            )
            adjusted[i] = lstm_preds[i] * conviction
        else:
            adjusted[i] = lstm_preds[i]

    return adjusted


def evaluate_ensemble(
    lstm_preds: np.ndarray,
    ensemble_preds: np.ndarray,
    actuals: np.ndarray,
) -> Dict:
    """
    Compare LSTM-only vs Ensemble performance.

    Returns:
        Dict with comparison metrics
    """
    from models.lstm_model import calculate_metrics

    lstm_metrics = calculate_metrics(lstm_preds, actuals)
    ensemble_metrics = calculate_metrics(ensemble_preds, actuals)

    return {
        "lstm_only": lstm_metrics,
        "ensemble": ensemble_metrics,
        "improvement": {
            "mape_change": round(
                lstm_metrics.get("mape", 0) - ensemble_metrics.get("mape", 0), 2
            ),
            "directional_accuracy_change": round(
                ensemble_metrics.get("directional_accuracy", 0)
                - lstm_metrics.get("directional_accuracy", 0),
                2,
            ),
        },
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    from data.fetcher import fetch_ohlcv
    from features.technical import add_all_features, get_feature_columns

    df = fetch_ohlcv("VNM", start="2022-01-01", end="2023-12-31")
    df_feat = add_all_features(df)

    feature_cols = get_feature_columns(df_feat)[:20]
    result = train_xgboost_classifier(df_feat, feature_cols)

    if "accuracy" in result:
        print(f"\nXGBoost Regime Classification:")
        print(f"  Accuracy: {result['accuracy']:.2%}")
        print(f"\nTop 10 Features:")
        print(result["feature_importance"].head(10).to_string(index=False))