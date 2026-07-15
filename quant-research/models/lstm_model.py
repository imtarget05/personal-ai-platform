"""
LSTM/GRU Time Series Model (PyTorch)
-------------------------------------
Mô hình dự báo chuỗi thời gian sử dụng LSTM hoặc GRU.

Chứng minh:
- Hands-on PyTorch experience
- Deep learning for time series
- Feature engineering + hyperparameter tuning
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset, TensorDataset

logger = logging.getLogger(__name__)


class TimeSeriesDataset(Dataset):
    """Create sliding window sequences from time series data."""

    def __init__(
        self,
        features: np.ndarray,
        targets: np.ndarray,
        seq_length: int = 20,
    ):
        self.seq_length = seq_length
        self.features = torch.FloatTensor(features)
        self.targets = torch.FloatTensor(targets)

    def __len__(self):
        return max(0, len(self.features) - self.seq_length)

    def __getitem__(self, idx):
        x = self.features[idx : idx + self.seq_length]
        y = self.targets[idx + self.seq_length]
        return x, y


class LSTMPredictor(nn.Module):
    """
    LSTM-based time series predictor with configurable architecture.

    Architecture:
        Input → LSTM layers → Dropout → Dense → Output
    """

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int = 128,
        num_layers: int = 2,
        dropout: float = 0.2,
        output_dim: int = 1,
        use_gru: bool = False,
    ):
        super().__init__()
        self.hidden_dim = hidden_dim
        self.num_layers = num_layers
        self.use_gru = use_gru

        rnn_cls = nn.GRU if use_gru else nn.LSTM
        self.rnn = rnn_cls(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0,
        )

        self.dropout = nn.Dropout(dropout)
        self.fc = nn.Linear(hidden_dim, hidden_dim // 2)
        self.relu = nn.ReLU()
        self.output = nn.Linear(hidden_dim // 2, output_dim)

    def forward(self, x):
        # x shape: (batch, seq_len, input_dim)
        rnn_out, _ = self.rnn(x)
        # Take the last timestep output
        last_out = rnn_out[:, -1, :]
        out = self.dropout(last_out)
        out = self.relu(self.fc(out))
        out = self.output(out)
        return out.squeeze(-1)


def create_sequences(
    df: pd.DataFrame,
    feature_cols: List[str],
    target_col: str = "target_1d",
    seq_length: int = 20,
    train_ratio: float = 0.8,
    batch_size: int = 64,
) -> Tuple[DataLoader, DataLoader, Dict]:
    """
    Create train/test DataLoaders from DataFrame.

    Returns:
        train_loader, test_loader, info_dict
    """
    features = df[feature_cols].values
    targets = df[target_col].values

    # Standardize features
    feat_mean = np.nanmean(features, axis=0)
    feat_std = np.nanstd(features, axis=0)
    feat_std[feat_std == 0] = 1.0
    features = (features - feat_mean) / feat_std

    # Standardize targets
    target_mean = np.nanmean(targets)
    target_std = np.nanstd(targets)
    if target_std == 0:
        target_std = 1.0
    targets = (targets - target_mean) / target_std

    # Split chronologically
    split_idx = int(len(features) * train_ratio)

    train_dataset = TimeSeriesDataset(
        features[:split_idx], targets[:split_idx], seq_length
    )
    test_dataset = TimeSeriesDataset(
        features[split_idx:], targets[split_idx:], seq_length
    )

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)

    info = {
        "feature_mean": feat_mean,
        "feature_std": feat_std,
        "target_mean": target_mean,
        "target_std": target_std,
        "train_samples": len(train_dataset),
        "test_samples": len(test_dataset),
        "input_dim": len(feature_cols),
    }

    logger.info(
        f"Created sequences: {len(train_dataset)} train / {len(test_dataset)} test"
    )
    return train_loader, test_loader, info


def train_model(
    model: nn.Module,
    train_loader: DataLoader,
    val_loader: Optional[DataLoader] = None,
    epochs: int = 50,
    lr: float = 0.001,
    patience: int = 10,
    device: str = "cpu",
) -> Dict:
    """
    Train the LSTM model with early stopping.

    Args:
        model: PyTorch model
        train_loader: Training data
        val_loader: Validation data (optional)
        epochs: Max epochs
        lr: Learning rate
        patience: Early stopping patience
        device: 'cpu' or 'cuda'

    Returns:
        Training history dict
    """
    model = model.to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.MSELoss()

    history = {"train_loss": [], "val_loss": []}
    best_val_loss = float("inf")
    patience_counter = 0

    for epoch in range(epochs):
        # Training
        model.train()
        train_losses = []
        for batch_x, batch_y in train_loader:
            batch_x = batch_x.to(device)
            batch_y = batch_y.to(device)

            optimizer.zero_grad()
            predictions = model(batch_x)
            loss = criterion(predictions, batch_y)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            train_losses.append(loss.item())

        avg_train_loss = np.mean(train_losses)
        history["train_loss"].append(avg_train_loss)

        # Validation
        if val_loader:
            model.eval()
            val_losses = []
            with torch.no_grad():
                for batch_x, batch_y in val_loader:
                    batch_x = batch_x.to(device)
                    batch_y = batch_y.to(device)
                    predictions = model(batch_x)
                    loss = criterion(predictions, batch_y)
                    val_losses.append(loss.item())

            avg_val_loss = np.mean(val_losses)
            history["val_loss"].append(avg_val_loss)

            # Early stopping
            if avg_val_loss < best_val_loss:
                best_val_loss = avg_val_loss
                patience_counter = 0
            else:
                patience_counter += 1
                if patience_counter >= patience:
                    logger.info(f"Early stopping at epoch {epoch}")
                    break

        if (epoch + 1) % 10 == 0:
            logger.info(
                f"Epoch {epoch+1}/{epochs} - "
                f"train_loss: {avg_train_loss:.6f}"
                + (f" val_loss: {avg_val_loss:.6f}" if val_loader else "")
            )

    return history


def predict(
    model: nn.Module,
    loader: DataLoader,
    info: Dict,
    device: str = "cpu",
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Generate predictions and inverse-transform to original scale.

    Returns:
        (predictions, actuals) as numpy arrays in original scale
    """
    model.eval()
    model = model.to(device)

    all_preds = []
    all_actuals = []

    with torch.no_grad():
        for batch_x, batch_y in loader:
            batch_x = batch_x.to(device)
            predictions = model(batch_x)
            all_preds.extend(predictions.cpu().numpy())
            all_actuals.extend(batch_y.numpy())

    # Inverse transform
    preds = np.array(all_preds) * info["target_std"] + info["target_mean"]
    actuals = np.array(all_actuals) * info["target_std"] + info["target_mean"]

    return preds, actuals


def calculate_metrics(
    predictions: np.ndarray,
    actuals: np.ndarray,
) -> Dict:
    """
    Calculate regression metrics.

    Returns:
        Dict with MAPE, RMSE, MAE, R2, Directional Accuracy
    """
    # Remove NaN pairs
    valid = ~(np.isnan(predictions) | np.isnan(actuals))
    preds = predictions[valid]
    actual = actuals[valid]

    if len(preds) == 0:
        return {"error": "No valid predictions"}

    # MAPE (Mean Absolute Percentage Error)
    mape = np.mean(np.abs((actual - preds) / (np.abs(actual) + 1e-8))) * 100

    # RMSE (Root Mean Squared Error)
    rmse = np.sqrt(np.mean((actual - preds) ** 2))

    # MAE (Mean Absolute Error)
    mae = np.mean(np.abs(actual - preds))

    # R² Score
    ss_res = np.sum((actual - preds) ** 2)
    ss_tot = np.sum((actual - np.mean(actual)) ** 2)
    r2 = 1 - (ss_res / (ss_tot + 1e-8))

    # Directional Accuracy (for trading)
    direction_actual = np.sign(actual)
    direction_pred = np.sign(preds)
    directional_accuracy = np.mean(direction_actual == direction_pred) * 100

    return {
        "mape": round(mape, 2),
        "rmse": round(rmse, 4),
        "mae": round(mae, 4),
        "r2": round(r2, 4),
        "directional_accuracy": round(directional_accuracy, 2),
        "n_samples": int(len(preds)),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Quick test
    from data.fetcher import fetch_ohlcv
    from features.technical import add_all_features, get_feature_columns

    df = fetch_ohlcv("VNM", start="2022-01-01", end="2023-12-31")
    df_feat = add_all_features(df)

    feature_cols = get_feature_columns(df_feat)[:20]  # Use subset for speed
    train_loader, test_loader, info = create_sequences(
        df_feat, feature_cols, target_col="target_1d", seq_length=20
    )

    model = LSTMPredictor(
        input_dim=info["input_dim"],
        hidden_dim=64,
        num_layers=2,
        dropout=0.2,
        use_gru=False,
    )

    history = train_model(model, train_loader, epochs=30, device="cpu")
    preds, actuals = predict(model, test_loader, info)

    metrics = calculate_metrics(preds, actuals)
    print(f"\nModel Metrics:")
    for k, v in metrics.items():
        print(f"  {k}: {v}")