"""Interfaz de línea de comandos para operaciones de datos (útil en servidores y Docker).

Uso (desde la raíz del proyecto):
    python -m src.presentation.cli init              # verifica conexión y carga inicial si está vacía
    python -m src.presentation.cli sync [--mode full]
    python -m src.presentation.cli status
    python -m src.presentation.cli train             # entrena/actualiza el caché de modelos
"""

from __future__ import annotations

import argparse
import sys

from src.container import AppContainer, build_container
from src.core.exceptions import AppError


def _cmd_init(c: AppContainer, _: argparse.Namespace) -> None:
    result = c.initialize_data.execute()
    if result.initial_sync is not None:
        print(f"Carga inicial completada: {result.initial_sync.summary()}")
    print(f"Registros en MongoDB: {result.record_count}")


def _cmd_sync(c: AppContainer, args: argparse.Namespace) -> None:
    c.initialize_data.execute()  # garantiza conexión e índices
    report = c.sync_panel_data.execute(mode=args.mode, trigger="cli")
    print(f"Sincronización {report.mode}: {report.summary()} en {report.duration_seconds:.2f}s")
    print(f"Registros totales: {report.record_count} | versión de datos: {report.data_version[:12]}")
    audit = report.audit
    print(
        f"Auditoría: {int(audit['rows'])} filas, {int(audit['year_min'])}–{int(audit['year_max'])}, "
        f"conciliación TOTAL nacional diff máx = {audit['reconciliation_max_diff']:.1f} veh."
    )
    if report.exported_csv:
        print(f"CSV procesado actualizado: {report.exported_csv}")


def _cmd_status(c: AppContainer, _: argparse.Namespace) -> None:
    c.connection.ping()
    status = c.get_dataset_status.execute()
    meta = status.metadata
    print(f"Destino: {status.database_target}")
    print(f"Registros: {status.record_count}")
    if meta is None:
        print("Sin metadatos: el dataset nunca se sincronizó.")
        return
    print(f"Cobertura: {meta.year_min}–{meta.year_max} | departamentos: {len(meta.departments)}")
    print(f"Última sincronización (UTC): {meta.last_sync_at:%Y-%m-%d %H:%M:%S}")
    print(f"Fuentes modificadas desde entonces: {'sí' if status.sources_changed else 'no'}")


def _cmd_train(c: AppContainer, _: argparse.Namespace) -> None:
    c.initialize_data.execute()
    panel = c.get_panel_data.execute().frame
    benchmarks = c.modeling_service.get_benchmarks(panel)
    for key, bundle in (("A", benchmarks.exp_a), ("B", benchmarks.exp_b)):
        best = bundle.result.metrics_table.iloc[0]
        print(f"Experimento {key}: mejor modelo {best['Modelo']} (MAPE prueba {best['Test_MAPE_pct']:.2f}%)")
    print(f"Caché de modelos: {c.settings.benchmarks_cache_path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="parque-automotor", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Verifica la conexión y realiza la carga inicial si la base está vacía")
    p_sync = sub.add_parser("sync", help="Sincroniza Excel → MongoDB")
    p_sync.add_argument("--mode", choices=["incremental", "full"], default=None, help="Por defecto: DATA_SYNC_MODE")
    sub.add_parser("status", help="Muestra el estado del dataset")
    sub.add_parser("train", help="Entrena (o reutiliza) los modelos de los Experimentos A y B")
    args = parser.parse_args(argv)

    handlers = {"init": _cmd_init, "sync": _cmd_sync, "status": _cmd_status, "train": _cmd_train}
    try:
        container = build_container()
        try:
            handlers[args.command](container, args)
        finally:
            container.close()
    except AppError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
