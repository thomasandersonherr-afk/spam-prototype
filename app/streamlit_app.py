from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import streamlit as st

from app.ui_components import (
    apply_global_style,
    badge,
    callout,
    card,
    metric_card,
    object_summary_card,
    page_header,
    pipeline_strip,
    report_viewer,
    section_header,
)
from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.config_loader import (
    PROJECT_ROOT,
    discover_export_configs,
    load_export_config,
    load_ontology,
    load_settings,
)
from spam_core.exports.csv_exporter import export_csv
from spam_core.exports.grim_exporter import export_grim_jsonl
from spam_core.exports.json_exporter import export_json
from spam_core.exports.sysml_exporter import export_sysml, sysml_mapping_coverage
from spam_core.models import (
    AuditEvent,
    CandidateOntologyProperty,
    CandidateStatus,
    CandidateType,
    CsvExportConfig,
    IncludeExportConfig,
    PropertyStatus,
    PropertyValueType,
    Relationship,
    ReviewDecision,
    ReviewDecisionStatus,
    SysmlExportConfig,
)
from spam_core.pipelines.candidate_review import apply_review_decision
from spam_core.pipelines.structured_ingest import run_structured_ingest
from spam_core.pipelines.unstructured_ingest import run_unstructured_ingest_candidate_only


PAGES = [
    "Dashboard",
    "Object Explorer",
    "Structured Ingest",
    "Unstructured Report Review",
    "Ontology Manager",
    "Export Manager",
    "SysML Mapping",
    "Audit Log",
]

PAGE_SUBTITLES = {
    "Dashboard": "Executive workflow overview for synthetic source ingestion, review, storage, and export readiness.",
    "Object Explorer": "Search, inspect, and safely update governed synthetic objects.",
    "Structured Ingest": "Source connector view for deterministic mock MEPED articles.",
    "Unstructured Report Review": "Analyst review queue for report-derived candidate updates.",
    "Ontology Manager": "Governed ontology inspection and candidate property proposals.",
    "Export Manager": "Data product catalog for customer and interoperability outputs.",
    "SysML Mapping": "Mapping coverage from SPAM objects and ontology properties to SysML output.",
    "Audit Log": "Local history for ingest, review, manual edits, ontology proposals, and exports.",
}

NAV_SECTIONS = {
    "Overview": ["Dashboard", "Object Explorer"],
    "Ingest & Review": ["Structured Ingest", "Unstructured Report Review"],
    "Governance": ["Ontology Manager", "SysML Mapping"],
    "Outputs": ["Export Manager", "Audit Log"],
}


def main() -> None:
    st.set_page_config(page_title="SPAM Prototype", layout="wide")
    apply_global_style()
    settings = load_settings()
    ontology = load_ontology()
    store = MockIntelbookAdapter(_resolve(settings.app.database_path))

    page = render_sidebar()

    page_header(page, PAGE_SUBTITLES.get(page, "Synthetic unclassified workflow prototype."))

    if page == "Dashboard":
        render_dashboard(store, ontology)
    elif page == "Object Explorer":
        render_object_explorer(store, ontology)
    elif page == "Structured Ingest":
        render_structured_ingest(store)
    elif page == "Unstructured Report Review":
        render_unstructured_review(store, ontology)
    elif page == "Ontology Manager":
        render_ontology_manager(store, ontology)
    elif page == "Export Manager":
        render_export_manager(store)
    elif page == "SysML Mapping":
        render_sysml_mapping(ontology)
    elif page == "Audit Log":
        render_audit_log(store)


def render_sidebar() -> str:
    if "current_page" not in st.session_state:
        st.session_state.current_page = "Dashboard"

    st.sidebar.markdown(
        """
        <div class="spam-sidebar-brand">
          <div class="spam-sidebar-title">SPAM</div>
          <div class="spam-sidebar-subtitle">Sourcing, Property, API &amp; Mapping Manager</div>
          <div class="spam-env-pill">LOCAL / SYNTHETIC / UNCLASSIFIED DEMO</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for section, pages in NAV_SECTIONS.items():
        st.sidebar.markdown(f'<div class="spam-sidebar-section">{section}</div>', unsafe_allow_html=True)
        for page in pages:
            selected = page == st.session_state.current_page
            label = f"> {page}" if selected else page
            if st.sidebar.button(label, key=f"nav-{page}", use_container_width=True):
                st.session_state.current_page = page

    st.sidebar.divider()
    st.sidebar.caption("No external services. Mock adapters only.")
    return st.session_state.current_page


def render_dashboard(store: MockIntelbookAdapter, ontology) -> None:
    objects = store.list_objects()
    candidates = store.list_candidates(CandidateStatus.PENDING)
    export_configs = discover_export_configs()
    relationships = store.list_relationships()
    audit_events = store.list_audit_events()
    approved_properties = [
        item for item in ontology.properties.values() if item.status == PropertyStatus.APPROVED
    ]
    settings = load_settings()
    reports_dir = _resolve(settings.paths.mock_reports)

    cols = st.columns(6)
    metric_card(cols[0], "Objects", len(objects), "Mock Intelbook records", "info")
    metric_card(cols[1], "Pending Candidates", len(candidates), "Awaiting review", "warning" if candidates else "success")
    metric_card(cols[2], "Approved Properties", len(approved_properties), "Ontology fields", "success")
    metric_card(cols[3], "Relationships", len(relationships), "Stored links", "info")
    metric_card(cols[4], "Export Configs", len(export_configs), "Output products", "info")
    metric_card(cols[5], "Audit Events", len(audit_events), "Local history", "info")

    section_header("Workflow Pipeline", "Synthetic source data moves through review before reaching export products.")
    pipeline_strip(["Sources", "Extraction", "Candidate Review", "Object Store", "Export Consumers"])

    activity_col, health_col, next_col = st.columns([1.25, 1, 1])
    with activity_col:
        section_header("Recent Activity", "Latest local events recorded by the prototype.")
        if audit_events:
            for event in audit_events[:5]:
                card(
                    event.summary,
                    meta=f"{event.timestamp} | {event.actor}",
                    badges=[badge(event.event_type, "info")],
                )
        else:
            callout("No audit events yet. Run ingest or generate candidates to populate activity.", "warning")

    with health_col:
        section_header("System Health", "Local dependency and configuration readiness.")
        health_items = [
            ("Config loaded", True),
            ("SQLite store connected", True),
            ("Mock reports available", reports_dir.exists() and any(reports_dir.glob("*.txt"))),
            ("Export configs available", len(export_configs) > 0),
        ]
        for label, ok in health_items:
            card(label, "Ready" if ok else "Needs attention", badges=[badge("OK" if ok else "WARN", "success" if ok else "warning")])

    with next_col:
        section_header("Next Actions", "Suggested flow for a clean demo.")
        actions = [
            "Run structured ingest",
            "Generate candidates from reports",
            "Review pending candidates",
            "Export data package",
        ]
        for index, action in enumerate(actions, start=1):
            card(f"{index}. {action}", "Use the sidebar to open the relevant workflow page.")


def render_object_explorer(store: MockIntelbookAdapter, ontology) -> None:
    section_header("Object Index", "Search and inspect synthetic objects without opening raw database records.")
    objects = store.list_objects()
    if not objects:
        callout("No objects are available yet. Run structured ingest first.", "warning")
        return

    object_types = sorted({obj.type for obj in objects})
    filter_cols = st.columns([1, 2])
    selected_type = filter_cols[0].selectbox("Object type", ["All", *object_types], label_visibility="collapsed")
    search_text = filter_cols[1].text_input("Search", placeholder="Search by ID, name, or property value", label_visibility="collapsed")

    filtered = [
        obj
        for obj in objects
        if (selected_type == "All" or obj.type == selected_type)
        and _matches_search(obj, search_text)
    ]

    rows = [_object_row(obj, ontology) for obj in filtered]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    if not filtered:
        callout("No objects match the current filters.", "warning")
        return

    selected_id = st.selectbox("Select object", [obj.id for obj in filtered])
    obj = next(item for item in filtered if item.id == selected_id)
    relationships = [
        rel
        for rel in store.list_relationships()
        if rel.source_object_id == obj.id or rel.target_object_id == obj.id
    ]

    summary_tab, properties_tab, relationships_tab, sources_tab, raw_tab = st.tabs(
        ["Summary", "Properties", "Relationships", "Source Assertions", "Raw JSON"]
    )
    with summary_tab:
        object_summary_card(
            obj.name,
            obj.id,
            obj.type,
            obj.updated_at,
            len(obj.source_assertions),
            len(relationships),
        )
    with properties_tab:
        st.dataframe(
            pd.DataFrame(_property_rows(obj, ontology)),
            use_container_width=True,
            hide_index=True,
        )
    with relationships_tab:
        if relationships:
            for rel in relationships:
                card(
                    f"{rel.source_object_id} -> {rel.type} -> {rel.target_object_id}",
                    f"Confidence: {rel.confidence:.0%} | Source: {rel.source_id}",
                    badges=[badge(rel.type, "info")],
                )
        else:
            callout("No relationships are currently stored for this object.", "warning")
    with sources_tab:
        st.dataframe(
            pd.DataFrame([item.model_dump(mode="json") for item in obj.source_assertions]),
            use_container_width=True,
            hide_index=True,
        )
    with raw_tab:
        with st.expander("Show raw object JSON"):
            st.json(obj.model_dump(mode="json"))

    section_header("Manual Edit", "Controlled prototype admin action. Writes audit history and source assertion metadata.")
    callout("Use this only for demo corrections. It does not bypass audit logging.", "warning")
    approved_properties = [
        name
        for name in ontology.object_types[obj.type].allowed_properties
        if ontology.properties[name].status == PropertyStatus.APPROVED
    ]
    with st.form(f"manual-edit-{obj.id}"):
        property_name = st.selectbox(
            "Approved property",
            approved_properties,
            format_func=lambda name: ontology.properties[name].display_name,
        )
        raw_value = st.text_input("New value", value=str(obj.properties.get(property_name, "")))
        reason = st.text_area("Source / reason note", value="Manual prototype update.")
        submitted = st.form_submit_button("Save update")
    if submitted:
        try:
            value = _parse_property_value(raw_value, ontology.properties[property_name].value_type)
            store.update_property(
                object_id=obj.id,
                property_name=property_name,
                value=value,
                source_name="MANUAL_EDIT",
                source_id="manual_edit",
                evidence_span=reason,
                confidence=None,
                reviewer="local_user",
                note=reason,
            )
            callout("Manual update saved.", "success")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def render_structured_ingest(store: MockIntelbookAdapter) -> None:
    settings = load_settings()
    articles_dir = _resolve(settings.paths.mock_meped_articles)
    section_header("MEPED Mock Connector", "Load synthetic structured article files into the local mock Intelbook store.")
    callout("This simulates a trusted structured source adapter. It maps data dictionary IDs through config/ontology.yaml.", "info")

    if not articles_dir.exists():
        callout(f"Mock article folder is missing: {articles_dir}", "warning")
        return
    files = sorted(articles_dir.glob("*.json"))
    source_rows = []
    for path in files:
        article = _load_json_file(path)
        source_rows.append(
            {
                "Filename": path.name,
                "Article ID": article.get("article_id", ""),
                "System name": article.get("system_name", ""),
                "Object type": article.get("object_type", ""),
                "Mapped property count": len(article.get("data", {})),
            }
        )

    cols = st.columns(2)
    for index, row in enumerate(source_rows):
        with cols[index % 2]:
            card(
                row["Filename"],
                f"{row['System name']} | {row['Mapped property count']} mapped properties",
                meta=f"Article: {row['Article ID']}",
                badges=[badge(row["Object type"], "info")],
            )

    if st.button("Run structured ingest", type="primary"):
        results = run_structured_ingest(store=store)
        callout(f"Loaded {len(results)} mock article(s) into the object store.", "success")
        result_cols = st.columns(2)
        for index, result in enumerate(results):
            with result_cols[index % 2]:
                card(
                    result.object_name,
                    f"{result.properties_ingested} properties ingested",
                    meta=f"{result.source_id} -> {result.object_id}",
                    badges=[badge(result.object_type, "info")],
                )
        st.dataframe(pd.DataFrame([item.__dict__ for item in results]), use_container_width=True, hide_index=True)

    callout("Open Object Explorer to view ingested objects.", "info")


def render_unstructured_review(store: MockIntelbookAdapter, ontology) -> None:
    settings = load_settings()
    reports_dir = _resolve(settings.paths.mock_reports)
    section_header("Analyst Report Queue", "Generate deterministic mock candidates from synthetic reports, then approve or deny them.")

    if not reports_dir.exists():
        callout(f"Mock report folder is missing: {reports_dir}", "warning")
        return
    report_paths = sorted(reports_dir.glob("*.txt"))
    report_rows = [
        {"Report": path.name, "Preview": path.read_text(encoding="utf-8-sig").splitlines()[-1]}
        for path in report_paths
    ]
    if not report_paths:
        callout("No synthetic report files were found.", "warning")
        return

    report_col, viewer_col = st.columns([0.85, 1.4])
    with report_col:
        section_header("Reports", "Select one report to extract deterministic candidates.")
        st.dataframe(pd.DataFrame(report_rows), use_container_width=True, hide_index=True)
        for path in report_paths:
            card(
                path.name,
                path.read_text(encoding="utf-8-sig").splitlines()[-1],
                badges=[badge("TXT", "muted")],
            )
        selected_report = st.selectbox("Select report", [path.name for path in report_paths])

    selected_path = next(path for path in report_paths if path.name == selected_report)
    report_text = selected_path.read_text(encoding="utf-8-sig")
    with viewer_col:
        section_header("Report Viewer", selected_report)
        report_viewer(report_text)

    if st.button("Generate candidate updates", type="primary"):
        existing_pending_ids = {
            candidate.candidate_id
            for candidate in store.list_candidates(CandidateStatus.PENDING)
            if candidate.source_id == selected_report
        }
        candidates = run_unstructured_ingest_candidate_only(store=store, report_file=selected_report)
        created_or_existing_ids = {candidate.candidate_id for candidate in candidates}
        store.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="candidate_generation",
                summary=f"Generated {len(candidates)} mock candidate(s) from {selected_report}",
                details={"candidate_ids": [candidate.candidate_id for candidate in candidates]},
            )
        )
        if created_or_existing_ids and created_or_existing_ids <= existing_pending_ids:
            callout("Pending candidates for this report already exist; no duplicates were created.", "warning")
        else:
            callout(f"Generated {len(candidates)} candidate update(s).", "success")

    section_header("Candidate Review Queue", "Pending candidates are editable; reviewed candidates remain visible for traceability.")
    candidates = store.list_candidates()
    if not candidates:
        callout("No candidates have been generated yet.", "warning")
        return

    objects = store.list_objects()
    object_by_id = {obj.id: obj for obj in objects}
    object_ids = list(object_by_id)
    relationship_types = list(ontology.relationships)

    for candidate in candidates:
        with st.container(border=True):
            status_label = candidate.status.value.title()
            subdued = candidate.status != CandidateStatus.PENDING
            card(
                candidate.candidate_id,
                f"{candidate.evidence_span}",
                meta=f"Source: {candidate.source_id}",
                badges=[
                    badge(candidate.status.value),
                    badge(candidate.candidate_type.value, "info"),
                    badge("CONFLICT", "warning") if candidate.conflict else "",
                ],
                subdued=subdued,
                conflict=candidate.conflict,
            )
            cols = st.columns([2, 2, 2, 1])
            cols[0].write(f"**Target:** {candidate.object_name}")
            cols[1].write(f"**Change:** {_candidate_change(candidate)}")
            cols[2].write(f"**Source:** {candidate.source_id}")
            cols[3].markdown(badge(f"{candidate.confidence:.0%}", "info"), unsafe_allow_html=True)
            property_name = next(iter(candidate.proposed_properties), "")
            current_value = None
            if candidate.object_id and candidate.object_id in object_by_id and property_name:
                current_value = object_by_id[candidate.object_id].properties.get(property_name)
            if current_value is not None:
                st.write(f"**Current value:** {current_value}")
            elif candidate.existing_value is not None:
                st.write(f"**Current value:** {candidate.existing_value}")
            if candidate.conflict:
                callout("Conflict with an existing structured value.", "warning")
            callout(f"Evidence: {candidate.evidence_span}", "info")
            st.caption(f"Recommended action: {candidate.recommended_action}")

            if candidate.status == CandidateStatus.PENDING:
                with st.form(f"review-{candidate.candidate_id}"):
                    notes = st.text_area("Reviewer notes", value=candidate.reviewer_notes)
                    confidence = candidate.confidence
                    proposed_properties = candidate.proposed_properties
                    relationship = candidate.proposed_relationship

                    if candidate.candidate_type == CandidateType.PROPERTY_UPDATE:
                        property_name = next(iter(candidate.proposed_properties))
                        definition = ontology.properties[property_name]
                        raw_value = st.text_input(
                            "Proposed value",
                            value=str(candidate.proposed_properties[property_name]),
                        )
                        confidence = st.slider(
                            "Confidence",
                            min_value=0.0,
                            max_value=1.0,
                            value=float(candidate.confidence),
                            step=0.01,
                        )
                        try:
                            proposed_value = _parse_property_value(raw_value, definition.value_type)
                            proposed_properties = {property_name: proposed_value}
                        except ValueError:
                            proposed_properties = candidate.proposed_properties
                    else:
                        if not object_ids:
                            st.warning("Load objects before approving relationship candidates.")
                            st.form_submit_button("Approve", disabled=True)
                            st.form_submit_button("Deny", disabled=True)
                            continue
                        existing_relationship = candidate.proposed_relationship
                        default_type = existing_relationship.type if existing_relationship else relationship_types[0]
                        relationship_type = st.selectbox(
                            "Relationship type",
                            relationship_types,
                            index=relationship_types.index(default_type) if default_type in relationship_types else 0,
                        )
                        source_default = (
                            existing_relationship.source_object_id
                            if existing_relationship and existing_relationship.source_object_id in object_by_id
                            else candidate.object_id
                        )
                        target_default = (
                            existing_relationship.target_object_id
                            if existing_relationship and existing_relationship.target_object_id in object_by_id
                            else object_ids[0]
                        )
                        source_id = st.selectbox(
                            "Source object",
                            object_ids,
                            index=object_ids.index(source_default) if source_default in object_ids else 0,
                        )
                        target_id = st.selectbox(
                            "Target object",
                            object_ids,
                            index=object_ids.index(target_default) if target_default in object_ids else 0,
                        )
                        source_obj = object_by_id[source_id]
                        target_obj = object_by_id[target_id]
                        relationship = Relationship(
                            id=f"rel:{source_id}:{relationship_type}:{target_id}",
                            type=relationship_type,
                            source_object_id=source_id,
                            source_object_type=source_obj.type,
                            target_object_id=target_id,
                            target_object_type=target_obj.type,
                            source_id=candidate.source_id,
                            confidence=candidate.confidence,
                        )

                    action_cols = st.columns([1, 1, 4])
                    approve = action_cols[0].form_submit_button("Approve")
                    deny = action_cols[1].form_submit_button("Deny")

                if approve:
                    try:
                        store.approve_candidate(
                            candidate.candidate_id,
                            reviewer="local_user",
                            notes=notes,
                            proposed_properties=proposed_properties,
                            confidence=confidence,
                            relationship=relationship,
                        )
                        st.success("Candidate approved.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
                if deny:
                    store.deny_candidate(candidate.candidate_id, reviewer="local_user", notes=notes)
                    callout("Candidate denied.", "success")
                    st.rerun()


def render_ontology_manager(store: MockIntelbookAdapter, ontology) -> None:
    callout("Ontology changes are proposed here but do not directly mutate ontology.yaml in this demo.", "info")
    object_tab, property_tab, relationship_tab, candidate_tab = st.tabs(
        ["Object Types", "Properties", "Relationships", "Candidate Properties"]
    )

    with object_tab:
        section_header("Object Types", "Configured object classes and their allowed property sets.")
        rows = [
            {
                "Object type": name,
                "Description": definition.description,
                "Allowed properties": ", ".join(definition.allowed_properties),
            }
            for name, definition in ontology.object_types.items()
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with property_tab:
        section_header("Properties", "Approved and candidate fields from config/ontology.yaml.")
        rows = [
            {
                "Property name": name,
                "Display name": definition.display_name,
                "Data dictionary ID": definition.data_dictionary_id,
                "Value type": definition.value_type.value,
                "Unit": definition.unit or "",
                "Status": definition.status.value,
                "Aliases": ", ".join(definition.aliases),
            }
            for name, definition in ontology.properties.items()
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        candidate_properties = [
            name for name, definition in ontology.properties.items() if definition.status == PropertyStatus.CANDIDATE
        ]
        if candidate_properties:
            callout(f"Candidate ontology properties: {', '.join(candidate_properties)}", "warning")
        status_cols = st.columns(3)
        metric_card(status_cols[0], "Total Properties", len(ontology.properties), "Configured fields", "info")
        metric_card(status_cols[1], "Approved", len([p for p in ontology.properties.values() if p.status == PropertyStatus.APPROVED]), "Ready for use", "success")
        metric_card(status_cols[2], "Candidate", len(candidate_properties), "Needs governance", "warning")

    with relationship_tab:
        section_header("Relationships", "Allowed directional links between object types.")
        rows = [
            {
                "Relationship": name,
                "Description": definition.description,
                "Allowed sources": ", ".join(definition.allowed_source_types),
                "Allowed targets": ", ".join(definition.allowed_target_types),
            }
            for name, definition in ontology.relationships.items()
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    with candidate_tab:
        section_header("Candidate Property Workflow", "Submit proposed ontology fields into SQLite-backed demo governance.")
        with st.form("propose-property"):
            property_name = st.text_input("Property name")
            display_name = st.text_input("Display name")
            object_type = st.selectbox("Object type", list(ontology.object_types))
            value_type = st.selectbox("Value type", [item.value for item in PropertyValueType])
            unit = st.text_input("Unit")
            reason = st.text_area("Reason")
            submitted = st.form_submit_button("Save proposed property")
        if submitted:
            if not property_name.strip() or not display_name.strip() or not reason.strip():
                st.error("Property name, display name, and reason are required.")
            else:
                candidate = CandidateOntologyProperty(
                    candidate_id=f"ontology:{property_name.strip().lower().replace(' ', '_')}",
                    property_name=property_name.strip(),
                    display_name=display_name.strip(),
                    object_type=object_type,
                    value_type=PropertyValueType(value_type),
                    unit=unit.strip(),
                    reason=reason.strip(),
                )
                store.create_candidate_ontology_property(candidate)
                callout("Ontology property proposal saved.", "success")
                st.rerun()

        ontology_candidates = store.list_candidate_ontology_properties()
        if ontology_candidates:
            for candidate in ontology_candidates:
                with st.container(border=True):
                    card(
                        candidate.property_name,
                        candidate.reason,
                        meta=f"{candidate.display_name} | {candidate.object_type} | {candidate.value_type.value}",
                        badges=[badge(candidate.status.value), badge("ontology", "info")],
                        subdued=candidate.status != CandidateStatus.PENDING,
                    )
                    if candidate.status == CandidateStatus.PENDING:
                        cols = st.columns([1, 1, 4])
                        if cols[0].button("Approve proposal", key=f"approve-ontology-{candidate.candidate_id}"):
                            store.update_candidate_ontology_property_status(
                                candidate.candidate_id,
                                CandidateStatus.APPROVED,
                                "Stub approval recorded for demo.",
                            )
                            st.rerun()
                        if cols[1].button("Deny proposal", key=f"deny-ontology-{candidate.candidate_id}"):
                            store.update_candidate_ontology_property_status(
                                candidate.candidate_id,
                                CandidateStatus.DENIED,
                                "Denied in demo workflow.",
                            )
                            st.rerun()
        else:
            callout("No candidate ontology properties have been proposed yet.", "warning")


def render_export_manager(store: MockIntelbookAdapter) -> None:
    section_header("Output Catalog", "Run config-driven data products from the local mock Intelbook store.")
    configs = discover_export_configs()
    if not configs:
        callout("No export config YAML files were found.", "warning")
        return

    for config in configs:
        with st.container(border=True):
            output_path = _output_path_for_config(config)
            card(
                config.export_id,
                config.description,
                meta=f"Destination: {output_path}",
                badges=[badge(config.format.upper(), "info"), badge(", ".join(config.object_types), "muted")],
            )
            if st.button(f"Run {config.export_id}", key=f"run-export-{config.export_id}"):
                output = _run_export(config, store)
                timestamp = datetime.now(timezone.utc).isoformat()
                store.add_audit_event(
                    AuditEvent(
                        event_id=f"audit:{uuid4()}",
                        event_type="export_run",
                        summary=f"Ran export {config.export_id}",
                        details={
                            "export_id": config.export_id,
                            "format": config.format,
                            "output_path": str(output),
                            "timestamp": timestamp,
                        },
                    )
                )
                callout(f"Export written to {output} at {timestamp}. Audit event recorded.", "success")
                if isinstance(config, CsvExportConfig):
                    st.dataframe(pd.read_csv(output), use_container_width=True, hide_index=True)
                else:
                    with st.expander("Preview output"):
                        st.code(output.read_text(encoding="utf-8")[:4000])


def render_sysml_mapping(ontology) -> None:
    section_header("Mapping Coverage", "SysML output is generated from approved mapping config.")
    config = load_export_config("config/exports/sysml_basic.yaml")
    if not isinstance(config, SysmlExportConfig):
        st.error("SysML mapping config did not load as a SysML export config.")
        return

    pipeline_strip(["Intelbook Object", "SPAM Mapping Config", "SysML Output"])
    coverage = sysml_mapping_coverage(ontology, config)
    metric_cols = st.columns(3)
    metric_card(metric_cols[0], "Mapped Approved Properties", len(coverage["mapped"]), "Ready for SysML", "success")
    metric_card(metric_cols[1], "Unmapped Approved Properties", len(coverage["unmapped"]), "Needs mapping", "warning" if coverage["unmapped"] else "success")
    metric_card(metric_cols[2], "Object Mappings", len(config.object_mappings), "Configured object types", "info")

    section_header("Object Mappings", "Object type to SysML construct mapping.")
    st.dataframe(
        pd.DataFrame(
            [
                {"Object type": name, **mapping.model_dump()}
                for name, mapping in config.object_mappings.items()
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    section_header("Property Mappings", "Ontology property to SysML attribute mapping.")
    st.dataframe(
        pd.DataFrame(
            [
                {"Property": name, **mapping.model_dump()}
                for name, mapping in config.property_mappings.items()
            ]
        ),
        use_container_width=True,
        hide_index=True,
    )

    coverage_rows = [
        {"Property": name, "Mapping status": "Mapped"} for name in coverage["mapped"]
    ] + [{"Property": name, "Mapping status": "Unmapped"} for name in coverage["unmapped"]]
    section_header("Approved Ontology Coverage", "Only approved ontology properties are counted in coverage warnings.")
    st.dataframe(pd.DataFrame(coverage_rows), use_container_width=True, hide_index=True)
    if coverage["unmapped"]:
        callout(f"Approved ontology properties not mapped to SysML: {', '.join(coverage['unmapped'])}", "warning")


def render_audit_log(store: MockIntelbookAdapter) -> None:
    section_header("Audit Events", "Local history for ingest, review, manual edits, ontology proposals, and exports.")
    events = store.list_audit_events()
    if not events:
        callout("No audit events have been recorded yet.", "warning")
        return
    event_types = sorted({event.event_type for event in events})
    selected_type = st.selectbox("Filter by event type", ["All", *event_types])
    filtered_events = [
        event for event in events if selected_type == "All" or event.event_type == selected_type
    ]
    rows = [
        {
            "Timestamp": event.timestamp,
            "Event type": event.event_type,
            "Actor": event.actor,
            "Summary": event.summary,
        }
        for event in filtered_events
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    for event in filtered_events[:20]:
        card(
            event.summary,
            meta=f"{event.timestamp} | actor={event.actor}",
            badges=[badge(event.event_type, "info")],
        )
        with st.expander(f"Details JSON - {event.event_id}"):
            st.json(event.details)


def _export_button(column, label: str, config_path: str, store: MockIntelbookAdapter) -> None:
    if not column.button(label, use_container_width=True):
        return
    config = load_export_config(config_path)
    output = _run_export(config, store)
    store.add_audit_event(
        AuditEvent(
            event_id=f"audit:{uuid4()}",
            event_type="export_run",
            summary=f"Ran export {config.export_id}",
            details={"export_id": config.export_id, "format": config.format, "output_path": str(output)},
        )
    )
    st.success(f"Wrote export to {output}")
    if isinstance(config, CsvExportConfig):
        st.dataframe(pd.read_csv(output), use_container_width=True, hide_index=True)
    else:
        with st.expander("Preview output"):
            st.code(output.read_text(encoding="utf-8")[:4000])


def _run_export(config, store: MockIntelbookAdapter) -> Path:
    if isinstance(config, CsvExportConfig):
        return export_csv(config, store, _output_path_for_config(config))
    if isinstance(config, SysmlExportConfig):
        return export_sysml(config, store, _output_path_for_config(config))
    if isinstance(config, IncludeExportConfig) and config.format == "json":
        return export_json(config, store, _output_path_for_config(config))
    if isinstance(config, IncludeExportConfig) and config.format == "jsonl":
        return export_grim_jsonl(config, store, _output_path_for_config(config))
    raise ValueError(f"Unsupported export config: {config}")


def _output_path_for_config(config) -> Path:
    if isinstance(config, CsvExportConfig):
        return _resolve(f"outputs/csv/{config.export_id}.csv")
    if isinstance(config, SysmlExportConfig):
        return _resolve(f"outputs/sysml/{config.export_id}.sysml")
    if isinstance(config, IncludeExportConfig) and config.format == "json":
        return _resolve(f"outputs/json/{config.export_id}.json")
    if isinstance(config, IncludeExportConfig) and config.format == "jsonl":
        return _resolve(f"outputs/grim/{config.export_id}.jsonl")
    return _resolve(f"outputs/{config.export_id}.{config.format}")


def _object_row(obj, ontology) -> dict[str, object]:
    row = {
        "Object ID": obj.id,
        "Name": obj.name,
        "Type": obj.type,
        "Last updated": obj.updated_at,
    }
    for property_name in ontology.object_types[obj.type].allowed_properties[:5]:
        display_name = ontology.properties[property_name].display_name
        row[display_name] = obj.properties.get(property_name, "")
    return row


def _property_rows(obj, ontology) -> list[dict[str, object]]:
    rows = []
    latest_assertion = obj.source_assertions[-1] if obj.source_assertions else None
    for property_name, value in obj.properties.items():
        definition = ontology.properties[property_name]
        rows.append(
            {
                "Property": definition.display_name,
                "Value": value,
                "Unit": definition.unit or "",
                "Status": definition.status.value,
                "Source/Evidence": _source_evidence(latest_assertion),
            }
        )
    return rows


def _source_evidence(assertion) -> str:
    if assertion is None:
        return ""
    pieces = [assertion.source_id]
    if assertion.evidence_span:
        pieces.append(assertion.evidence_span)
    if assertion.confidence is not None:
        pieces.append(f"{assertion.confidence:.0%}")
    return " | ".join(pieces)


def _matches_search(obj, search_text: str) -> bool:
    if not search_text:
        return True
    haystack = " ".join(
        [
            obj.id,
            obj.name,
            obj.type,
            *[str(value) for value in obj.properties.values()],
        ]
    ).lower()
    return search_text.lower() in haystack


def _candidate_type_label(candidate) -> str:
    if candidate.candidate_type == CandidateType.RELATIONSHIP:
        return "Relationship candidate"
    return "Property update candidate"


def _candidate_change(candidate) -> str:
    if candidate.candidate_type == CandidateType.RELATIONSHIP and candidate.proposed_relationship:
        rel = candidate.proposed_relationship
        return f"{rel.source_object_id} {rel.type} {rel.target_object_id}"
    return ", ".join(f"{key} = {value}" for key, value in candidate.proposed_properties.items())


def _parse_property_value(raw_value: str, value_type: PropertyValueType):
    if value_type == PropertyValueType.INTEGER:
        return int(raw_value)
    if value_type == PropertyValueType.NUMBER:
        return float(raw_value)
    if value_type == PropertyValueType.BOOLEAN:
        lowered = raw_value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
        raise ValueError("Boolean values must be true/false, yes/no, or 1/0.")
    return raw_value


def _load_json_file(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as file:
        data = json.load(file)
    return data if isinstance(data, dict) else {}


def _resolve(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


if __name__ == "__main__":
    main()
