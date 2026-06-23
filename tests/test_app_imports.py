import importlib


def test_streamlit_app_imports_successfully() -> None:
    module = importlib.import_module("app.streamlit_app")

    assert module.PAGES[0] == "Dashboard"


def test_streamlit_backend_dependencies_import() -> None:
    module_names = [
        "spam_core.config_loader",
        "spam_core.adapters.mock_intelbook",
        "spam_core.exports.csv_exporter",
        "spam_core.exports.json_exporter",
        "spam_core.exports.sysml_exporter",
        "spam_core.exports.grim_exporter",
        "spam_core.pipelines.structured_ingest",
        "spam_core.pipelines.unstructured_ingest",
        "spam_core.pipelines.candidate_review",
    ]

    for module_name in module_names:
        assert importlib.import_module(module_name)
