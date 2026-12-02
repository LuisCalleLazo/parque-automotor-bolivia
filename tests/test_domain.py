from __future__ import annotations

import pandas as pd
import pytest

from src.domain.entities import PanelRecord, canonical_department
from src.domain.exceptions import DataValidationError, InvalidRecordError
from src.domain.services.panel_rules import (
    derive_panel_variables,
    panel_to_records,
    records_to_frame,
    validate_panel,
)
from src.domain.entities.department import OFFICIAL_DEPARTMENTS


def make_base(years=range(2010, 2013)) -> pd.DataFrame:
    rows = []
    for i, dept in enumerate(OFFICIAL_DEPARTMENTS):
        for j, year in enumerate(years):
            rows.append(
                {
                    "departamento": dept,
                    "anio": year,
                    "vehiculos": 1000 * (i + 1) + 100 * j,
                    "poblacion": 100_000 * (i + 1),
                    "pib_miles_usd": 50_000.0 * (i + 1) + j,
                }
            )
    return pd.DataFrame(rows)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  POTOSI ", "Potosí"), ("Pando ⁽²⁾", "Pando"), ("la paz (1)", "La Paz"), ("TOTAL", None), (None, None)],
)
def test_canonical_department(raw, expected) -> None:
    assert canonical_department(raw) == expected


def test_derive_and_validate_panel() -> None:
    panel = derive_panel_variables(make_base())
    audit = validate_panel(panel)
    assert audit["rows"] == 27
    la_paz = panel.loc[panel["departamento"] == "La Paz"].sort_values("anio")
    assert la_paz["vehiculos_lag1"].isna().sum() == 1
    assert la_paz["es_eje_troncal"].eq(1).all()
    assert panel.loc[panel["anio"] == 2011, "evento_nacionalizacion_2011"].eq(1).all()


def test_validation_reports_all_issues() -> None:
    base = make_base()
    base.loc[0, "vehiculos"] = -5
    base = base.loc[~((base["departamento"] == "Beni") & (base["anio"] == 2011))]
    with pytest.raises(DataValidationError) as exc:
        validate_panel(derive_panel_variables(base))
    joined = " ".join(exc.value.issues)
    assert "vehiculos contiene valores <= 0" in joined
    assert "Beni" in joined


def test_reconciliation_with_national_total() -> None:
    panel = derive_panel_variables(make_base())
    totals = panel.groupby("anio", as_index=False)["vehiculos"].sum().rename(columns={"vehiculos": "total_nacional_excel"})
    validate_panel(panel, totals)
    totals.loc[0, "total_nacional_excel"] += 1
    with pytest.raises(DataValidationError, match="validación"):
        validate_panel(panel, totals)


def test_record_identity_vs_content_hash() -> None:
    records = panel_to_records(derive_panel_variables(make_base()))
    a = records[1]
    b = PanelRecord.from_mapping({**a.to_dict(), "vehiculos": a.vehiculos + 1})
    assert a.natural_key == b.natural_key
    assert a.content_hash != b.content_hash
    # Ruido de coma flotante no debe considerarse un cambio.
    c = PanelRecord.from_mapping({**a.to_dict(), "pib_miles_usd": a.pib_miles_usd + 1e-12})
    assert a.content_hash == c.content_hash


def test_record_rejects_invalid_values() -> None:
    record = panel_to_records(derive_panel_variables(make_base()))[0].to_dict()
    with pytest.raises(InvalidRecordError):
        PanelRecord.from_mapping({**record, "departamento": "Atlantis"})
    with pytest.raises(InvalidRecordError):
        PanelRecord.from_mapping({**record, "poblacion": 0})


def test_records_frame_roundtrip() -> None:
    panel = derive_panel_variables(make_base())
    frame = records_to_frame(panel_to_records(panel))
    pd.testing.assert_frame_equal(frame, panel, check_dtype=False)
