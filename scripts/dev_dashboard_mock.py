"""Lanza el dashboard con un MongoDB simulado en memoria (solo desarrollo).

Sirve para revisar la interfaz sin un servidor MongoDB: la carga inicial lee los
Excel de ``data/raw`` como en una base vacía. Los datos se pierden al detenerlo.

    pip install -r requirements-dev.txt
    streamlit run scripts/dev_dashboard_mock.py --server.port 8765

No usar en producción: ``docker compose up`` o ``streamlit run src/presentation/streamlit_app.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mongomock  # noqa: E402
from mongomock.collection import BulkOperationBuilder  # noqa: E402

import src.infrastructure.database.mongodb.client as mongo_client  # noqa: E402

if not getattr(mongo_client.MongoConnection, "_mock_patched", False):
    # mongomock no acepta el argumento ``sort`` que envían las versiones recientes de pymongo.
    _orig_add_update = BulkOperationBuilder.add_update
    BulkOperationBuilder.add_update = lambda self, *a, sort=None, **k: _orig_add_update(self, *a, **k)

    _shared_client = mongomock.MongoClient(tz_aware=True)
    _orig_init = mongo_client.MongoConnection.__init__

    def _init_with_mock(self, settings, client=None):  # type: ignore[no-untyped-def]
        _orig_init(self, settings, client=client or _shared_client)

    mongo_client.MongoConnection.__init__ = _init_with_mock
    mongo_client.MongoConnection._mock_patched = True

from src.presentation.streamlit_app import main  # noqa: E402

main()
