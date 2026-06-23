import csv
from pathlib import Path

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.config_loader import load_export_config
from spam_core.exports.csv_exporter import export_csv
from spam_core.exports.sysml_exporter import sysml_mapping_coverage
from spam_core.models import CsvExportConfig
from spam_core.config_loader import load_ontology
from spam_core.pipelines.structured_ingest import run_structured_ingest
from spam_core.pipelines.unstructured_ingest import run_unstructured_ingest_candidate_only


def test_customer_a_csv_export_uses_configured_fields() -> None:
    output_path = Path("outputs/tests/customer_a.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    config = load_export_config("config/exports/customer_a_csv.yaml")
    assert isinstance(config, CsvExportConfig)

    export_csv(config, store, output_path)

    with output_path.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert rows[0].keys() == {
        "Object ID",
        "System Name",
        "Object Type",
        "RF Band",
        "Polarization",
        "Max Range KM",
    }
    assert {row["RF Band"] for row in rows} == {"E/F-band", "VHF"}


def test_sysml_mapping_coverage_detects_unmapped_approved_properties() -> None:
    ontology = load_ontology()
    config = load_export_config("config/exports/sysml_basic.yaml")

    coverage = sysml_mapping_coverage(ontology, config)

    assert "rf_band" in coverage["mapped"]
    assert "missile_type" in coverage["unmapped"]


def test_csv_export_reflects_approved_candidate_update() -> None:
    output_path = Path("outputs/tests/customer_a_after_approval.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    run_unstructured_ingest_candidate_only(store=store, report_file="report_002.txt")
    candidate = store.get_candidate("cand:report_002:flat-face-range-conflict")
    assert candidate is not None
    store.approve_candidate(candidate.candidate_id, reviewer="unit-test")
    config = load_export_config("config/exports/customer_a_csv.yaml")
    assert isinstance(config, CsvExportConfig)

    export_csv(config, store, output_path)

    with output_path.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    flat_face = next(row for row in rows if row["Object ID"] == "radar:flat-face-mock")
    assert flat_face["Max Range KM"] == "190"
