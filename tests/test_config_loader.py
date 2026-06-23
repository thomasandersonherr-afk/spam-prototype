from pathlib import Path

from spam_core.config_loader import (
    discover_export_configs,
    load_export_config,
    load_ontology,
    load_settings,
    load_sources,
)
from spam_core.models import CsvExportConfig, ExportConfigBase


def test_load_core_configs() -> None:
    settings = load_settings()
    ontology = load_ontology()
    sources = load_sources()

    assert settings.app.name == "SPAM Prototype"
    assert "Radar" in ontology.object_types
    assert ontology.property_name_for_dictionary_id("RTRD-001") == "rf_band"
    assert sources.sources["MEPED"].adapter == "mock_meped"


def test_load_csv_export_config() -> None:
    config = load_export_config(Path("config/exports/customer_a_csv.yaml"))

    assert isinstance(config, CsvExportConfig)
    assert config.export_id == "customer_a_radar_csv"
    assert config.file_name == "customer_a_csv.yaml"
    assert config.file_path.endswith("config\\exports\\customer_a_csv.yaml") or config.file_path.endswith(
        "config/exports/customer_a_csv.yaml"
    )
    assert [field.column_name for field in config.fields] == [
        "Object ID",
        "System Name",
        "Object Type",
        "RF Band",
        "Polarization",
        "Max Range KM",
    ]


def test_discover_export_configs() -> None:
    configs = discover_export_configs()

    assert len(configs) == 4
    assert {config.export_id for config in configs} == {
        "customer_a_radar_csv",
        "customer_b_object_json",
        "grim_jsonl",
        "sysml_basic_threat_model",
    }
    assert all(isinstance(config, ExportConfigBase) for config in configs)
    assert all(config.format for config in configs)
    assert all(config.description for config in configs)
    assert all(config.object_types for config in configs)
    assert all(config.file_name.endswith(".yaml") for config in configs)
    assert all(config.file_path for config in configs)
