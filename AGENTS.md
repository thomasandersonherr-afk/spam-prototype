# SPAM Prototype Agent Instructions

This is a synthetic, unclassified home prototype for SPAM: Sourcing, Property, API, and Mapping Manager.

## Rules

- Do not use classified data, real endpoint names, real system names, or real source text.
- Do not hardcode API keys, passwords, tokens, or endpoint URLs.
- Use config files under `/config` instead of hardcoded constants.
- Use Pydantic models for validating objects, properties, relationships, candidates, and export configs.
- Keep business logic inside `spam_core/`.
- Keep Streamlit UI code inside `app/`.
- Keep API/database integrations behind adapter classes.
- Mock MEPED, Intelbook, and LLM behavior unless explicitly told to build a real adapter.
- The unstructured ingest pipeline must create candidate updates only. It must not directly update the object store.
- Approved candidate updates may update the mock Intelbook store.
- Exporters should be config-driven.
- Add pytest tests for new behavior.
- Prefer simple, readable code over clever code.
