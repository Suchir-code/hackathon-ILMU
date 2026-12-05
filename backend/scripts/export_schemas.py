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
from app.schemas.changes import (  # noqa: E402
    AnalyseChangesRequest,
    AnalyseChangesResponse,
    ChangeRecord,
    RevisionDecisionRequest,
    RevisionDecisionResponse,
)
from app.schemas.confirmations import (  # noqa: E402
    AcknowledgementRequest,
    AcknowledgementResponse,
    ConfirmActionRequest,
    ConfirmActionResponse,
    ConfirmationLinkResponse,
    ConfirmView,
)
from app.schemas.job import JobCard, JobFields, RiskAssessment  # noqa: E402
from app.schemas.jobs import (  # noqa: E402
    AnalyseJobRequest,
    AnalyseJobResponse,
    ClarificationRequest,
)
from app.schemas.payments import (  # noqa: E402
    OutstandingPayment,
    PaymentRecord,
    RecordPaymentRequest,
)
from app.schemas.profile import UpdateProfileRequest, UserProfile  # noqa: E402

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
    (ConfirmationLinkResponse, "confirmation_link.schema.json"),
    (ConfirmView, "confirm_view.schema.json"),
    (ConfirmActionRequest, "confirm_action_request.schema.json"),
    (ConfirmActionResponse, "confirm_action_response.schema.json"),
    (AcknowledgementRequest, "acknowledgement_request.schema.json"),
    (AcknowledgementResponse, "acknowledgement_response.schema.json"),
    (ClarificationRequest, "clarification_request.schema.json"),
    (PaymentRecord, "payment_record.schema.json"),
    (RecordPaymentRequest, "payment_record_request.schema.json"),
    (OutstandingPayment, "payment_outstanding.schema.json"),
    (UserProfile, "user_profile.schema.json"),
    (UpdateProfileRequest, "user_profile_update_request.schema.json"),
    (AnalyseChangesRequest, "changes_analyse_request.schema.json"),
    (AnalyseChangesResponse, "changes_analyse_response.schema.json"),
    (RevisionDecisionRequest, "revision_decision_request.schema.json"),
    (RevisionDecisionResponse, "revision_decision_response.schema.json"),
    (ChangeRecord, "change_record.schema.json"),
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
