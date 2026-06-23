from pathlib import Path

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.config_loader import PROJECT_ROOT, load_ontology
from spam_core.pipelines.structured_ingest import article_to_object, run_structured_ingest


def test_article_to_object_maps_dictionary_ids_through_ontology() -> None:
    article = {
        "article_id": "MEPED-MOCK-TEST",
        "system_name": "TEST RADAR",
        "object_type": "Radar",
        "data": {
            "RTRD-001": "VHF",
            "RTRD-002": "Horizontal",
            "RTRD-003": 123,
        },
    }

    obj = article_to_object(article, load_ontology())

    assert obj.id == "radar:test-radar"
    assert obj.properties == {
        "rf_band": "VHF",
        "polarization": "Horizontal",
        "max_range_km": 123,
    }


def test_run_structured_ingest_writes_mock_articles_to_sqlite() -> None:
    store = MockIntelbookAdapter(":memory:")

    results = run_structured_ingest(store=store)
    objects = store.list_objects()

    assert len(results) == 2
    assert {obj.name for obj in objects} == {"FLAT FACE MOCK", "SPOON REST MOCK"}
    assert all(obj.type == "Radar" for obj in objects)
    assert (PROJECT_ROOT / "data/mock_meped_articles").exists()
