"""Alias de compatibilidad para los notebooks (``from src.modeling import ...``).

La implementación vive ahora en ``src/application/services/modeling_engine.py``.
"""

from src.application.services.modeling_engine import (  # noqa: F401
    RANDOM_STATE,
    ExperimentResult,
    PanelTimeSeriesSplit,
    build_preprocessor,
    evaluate_by_department,
    evaluate_predictions,
    extract_linear_coefficients,
    get_feature_names,
    run_regression_benchmark,
    temporal_train_test_split,
)

__all__ = [
    "RANDOM_STATE",
    "ExperimentResult",
    "PanelTimeSeriesSplit",
    "build_preprocessor",
    "evaluate_by_department",
    "evaluate_predictions",
    "extract_linear_coefficients",
    "get_feature_names",
    "run_regression_benchmark",
    "temporal_train_test_split",
]
