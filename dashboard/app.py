"""Alias de compatibilidad: ``streamlit run dashboard/app.py`` sigue funcionando.

El dashboard vive ahora en ``src/presentation/streamlit_app.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.presentation.streamlit_app import main  # noqa: E402

main()
