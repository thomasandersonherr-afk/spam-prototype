# SPAM Prototype

Synthetic unclassified prototype for SPAM: Sourcing, Property, API, and Mapping Manager.

## Goal

Demonstrate a workflow where structured and unstructured sources update a mock object database through governed candidate review, then export object data to CSV, JSON, SysML-style text, and GRIM-ready JSONL.

## Architecture

Synthetic Sources -> Pipelines -> Candidate Review -> Mock Intelbook Store -> Config-Driven Exports

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
