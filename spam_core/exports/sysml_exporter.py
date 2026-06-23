from __future__ import annotations

from pathlib import Path

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import OntologyConfig, PropertyStatus, SysmlExportConfig


def export_sysml(
    config: SysmlExportConfig,
    store: MockIntelbookAdapter,
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    lines = [f"package {config.package_name} {{"]
    for obj in store.list_objects(config.object_types):
        mapping = config.object_mappings.get(obj.type)
        type_name = mapping.sysml_type_name if mapping else obj.type
        lines.append(f"  part def {obj.name.replace(' ', '_')} : {type_name} {{")
        for property_name, value in obj.properties.items():
            property_mapping = config.property_mappings.get(property_name)
            if property_mapping is None:
                continue
            lines.append(f"    attribute {property_mapping.sysml_name} = {value!r};")
        lines.append("  }")
    lines.append("}")

    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return output


def sysml_mapping_coverage(
    ontology: OntologyConfig,
    config: SysmlExportConfig,
) -> dict[str, list[str]]:
    approved_properties = {
        name
        for name, definition in ontology.properties.items()
        if definition.status == PropertyStatus.APPROVED
    }
    mapped = set(config.property_mappings)
    return {
        "mapped": sorted(approved_properties & mapped),
        "unmapped": sorted(approved_properties - mapped),
    }
