"""
Portfolio Optimization Module
-------------------------------
Mean-Variance, Risk Parity, Equal Weight allocation with dynamic rebalancing.

Chứng minh cho JD2:
- Portfolio optimization techniques
- Risk management
- Market microstructure knowledge
"""

import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


def calculate_portfolio_metrics(
    weights: np.ndarray,
    cov_matrix: np.ndarray,
    annual_returns: np.ndarray,
) -> Dict:
    """Calculate portfolio metrics from weights."""
    port_return = np.dot(weights, annual_returns)
    port_vol = np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
    sharpe = port_return / port_vol if port_vol > 0 else 0
    return {
        "return": port_return,
        "volatility": port_vol,
        "sharpe": sharpe,
    }


def mean_variance_optimization(
    returns: pd.DataFrame,
    risk_free_rate: float = 0.04,
    target_return: Optional[float] = None,
) -> Dict:
    """
    Mean-Variance Optimization (Markowitz).

    Args:
        returns: DataFrame of asset returns (columns = assets)
        risk_free_rate: Annual risk-free rate
        target_return: Target portfolio return (None = max Sharpe)

    Returns:
        Dict with optimal weights and metrics
    """
    from scipy.optimize import minimize

    n_assets = returns.shape[1]
    annual_returns = returns.mean() * 252
    cov_matrix = returns.cov() * 252

    def negative_sharpe(weights):
        p_ret = np.dot(weights, annual_returns)
        p_vol = np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
        return -(p_ret - risk_free_rate) / p_vol if p_vol > 0 else 0

    def portfolio_return(weights):
        return np.dot(weights, annual_returns)

    def portfolio_vol(weights):
        return np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))

    constraints = [{"type": "eq", "fun": lambda x: np.sum(x) - 1}]
    bounds = tuple((0, 1) for _ in range(n_assets))
    initial_weights = np.array([1 / n_assets] * n_assets)

    if target_return is not None:
        # Minimize volatility for given return
        constraints.append(
            {"type": "eq", "fun": lambda x: portfolio_return(x) - target_return}
        )
        result = minimize(
            portfolio_vol, initial_weights,
            method="SLSQP", bounds=bounds, constraints=constraints
        )
    else:
        # Maximize Sharpe ratio
        result = minimize(
            negative_sharpe, initial_weights,
            method="SLSQP", bounds=bounds, constraints=constraints
        )

    optimal_weights = result.x
    metrics = calculate_portfolio_metrics(optimal_weights, cov_matrix, annual_returns)

    return {
        "weights": dict(zip(returns.columns, optimal_weights)),
        "metrics": metrics,
        "success": result.success,
    }


def risk_parity_optimization(
    returns: pd.DataFrame,
) -> Dict:
    """
    Risk Parity - equal risk contribution from each asset.

    Args:
        returns: DataFrame of asset returns

    Returns:
        Dict with risk parity weights and metrics
    """
    from scipy.optimize import minimize

    n_assets = returns.shape[1]
    cov_matrix = returns.cov() * 252
    annual_returns = returns.mean() * 252

    def risk_contribution(weights, cov):
        port_vol = np.sqrt(np.dot(weights.T, np.dot(cov, weights)))
        rc = np.dot(cov, weights) * weights / port_vol
        return rc

    def risk_parity_objective(weights):
        rc = risk_contribution(weights, cov_matrix)
        target_rc = 1.0 / n_assets
        return np.sum((rc - target_rc) ** 2)

    constraints = [{"type": "eq", "fun": lambda x: np.sum(x) - 1}]
    bounds = tuple((0, 1) for _ in range(n_assets))
    initial_weights = np.array([1 / n_assets] * n_assets)

    result = minimize(
        risk_parity_objective, initial_weights,
        method="SLSQP", bounds=bounds, constraints=constraints
    )

    optimal_weights = result.x
    metrics = calculate_portfolio_metrics(optimal_weights, cov_matrix, annual_returns)

    return {
        "weights": dict(zip(returns.columns, optimal_weights)),
        "metrics": metrics,
        "success": result.success,
    }


def equal_weight_portfolio(
    returns: pd.DataFrame,
) -> Dict:
    """Simple 1/N equal weight portfolio."""
    n_assets = returns.shape[1]
    weights = np.array([1.0 / n_assets] * n_assets)
    cov_matrix = returns.cov() * 252
    annual_returns = returns.mean() * 252
    metrics = calculate_portfolio_metrics(weights, cov_matrix, annual_returns)

    return {
        "weights": dict(zip(returns.columns, weights)),
        "metrics": metrics,
    }


def compare_allocation_strategies(
    returns: pd.DataFrame,
    tickers: Optional[List[str]] = None,
) -> pd.DataFrame:
    """
    Compare MVO, Risk Parity, and Equal Weight side-by-side.

    Returns:
        DataFrame with strategies as rows, metrics as columns
    """
    strategies = {
        "Mean-Variance (Max Sharpe)": mean_variance_optimization(returns),
        "Risk Parity": risk_parity_optimization(returns),
        "Equal Weight (1/N)": equal_weight_portfolio(returns),
    }

    results = []
    for name, result in strategies.items():
        if result.get("success", True) and "metrics" in result:
            metrics = result["metrics"]
            results.append({
                "strategy": name,
                "return_pct": round(metrics["return"] * 100, 2),
                "volatility_pct": round(metrics["volatility"] * 100, 2),
                "sharpe_ratio": round(metrics["sharpe"], 3),
                "n_assets": len(result["weights"]),
            })

    return pd.DataFrame(results)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Test with synthetic multi-asset data
    np.random.seed(42)
    n_days = 500
    n_assets = 4

    # Simulate correlated asset returns
    means = [0.0008, 0.0006, 0.0004, 0.0007]
    cov = np.array([
        [0.0002, 0.0001, 0.00005, 0.00008],
        [0.0001, 0.0003, 0.00006, 0.00009],
        [0.00005, 0.00006, 0.00015, 0.00004],
        [0.00008, 0.00009, 0.00004, 0.00025],
    ])

    returns = pd.DataFrame(
        np.random.multivariate_normal(means, cov, n_days),
        columns=["VNM", "ACB", "VIC", "HPG"],
    )

    print("📊 Portfolio Optimization Comparison\n")
    comparison = compare_allocation_strategies(returns)
    print(comparison.to_string(index=False))

    print("\nRisk Parity Weights:")
    rp = risk_parity_optimization(returns)
    for asset, weight in rp["weights"].items():
        print(f"  {asset}: {weight:.2%}")