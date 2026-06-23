from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from spam_core.models import (
    CsvExportConfig,
    ExportConfig,
    IncludeExportConfig,
    OntologyConfig,
    SettingsConfig,
    SourcesConfig,
    SysmlExportConfig,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"


def load_yaml(path: str | Path) -> dict[str, Any]:
    resolved = resolve_project_path(path)
    with resolved.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {resolved}")
    return data


def resolve_project_path(path: str | Path) -> Path:
    resolved = Path(path)
    return resolved if resolved.is_absolute() else PROJECT_ROOT / resolved


def load_settings(path: str | Path = CONFIG_DIR / "settings.yaml") -> SettingsConfig:
    return SettingsConfig.model_validate(load_yaml(path))


def load_ontology(path: str | Path = CONFIG_DIR / "ontology.yaml") -> OntologyConfig:
    return OntologyConfig.model_validate(load_yaml(path))


def load_sources(path: str | Path = CONFIG_DIR / "sources.yaml") -> SourcesConfig:
    return SourcesConfig.model_validate(load_yaml(path))


def load_export_config(path: str | Path) -> ExportConfig:
    resolved = resolve_project_path(path)
    data = load_yaml(resolved)
    data["file_name"] = resolved.name
    data["file_path"] = str(resolved)
    export_format = data.get("format")
    if export_format == "csv":
        return CsvExportConfig.model_validate(data)
    if export_format in {"json", "jsonl"}:
        return IncludeExportConfig.model_validate(data)
    if export_format == "sysml":
        return SysmlExportConfig.model_validate(data)
    raise ValueError(f"Unsupported export format: {export_format}")


def discover_export_configs(exports_dir: str | Path = CONFIG_DIR / "exports") -> list[ExportConfig]:
    resolved = resolve_project_path(exports_dir)
    if not resolved.exists():
        return []
    return [load_export_config(path) for path in sorted(resolved.glob("*.yaml"))]
