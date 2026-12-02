"""Regenerate the JSON Schema files in contracts/schemas/ from the Pydantic models.

Run from backend/:
    python scripts/export_schemas.py

The generated files are the machine-readable contract shared with the frontend
and AI teammates; docs/api-contract.md is the human-readable version.
"""
import json
import sys
from pathlib import Path

# Make "app" importable when running from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.schemas.agreements import (  # noqa: E402
    AgreementSummary,
    AgreementVersionSummary,
    CreateAgreementRequest,
    UpdateDraftRequest,
)
from app.schemas.job import JobCard, JobFields, RiskAssessment  # noqa: E402
from app.schemas.jobs import AnalyseJobRequest, AnalyseJobResponse  # noqa: E402

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "contracts" / "schemas"

TARGETS = [
    (JobFields, "job_fields.schema.json"),
    (JobCard, "job_card.schema.json"),
    (RiskAssessment, "risk_assessment.schema.json"),
    (AnalyseJobRequest, "job_analyse_request.schema.json"),
    (AnalyseJobResponse, "job_analyse_response.schema.json"),
    (CreateAgreementRequest, "agreement_create_request.schema.json"),
    (AgreementSummary, "agreement_summary.schema.json"),
    (AgreementVersionSummary, "agreement_version_summary.schema.json"),
    (UpdateDraftRequest, "agreement_update_draft_request.schema.json"),
]


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for model, filename in TARGETS:
        schema = model.model_json_schema()
        path = OUTPUT_DIR / filename
        path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path}")
    print("done.")


if __name__ == "__main__":
    main()
