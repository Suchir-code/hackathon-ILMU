"""Opt-in live evaluation against synthetic agreement-change cases."""

import argparse
import json
from pathlib import Path

from ai_engine.config import get_settings
from ai_engine.exceptions import ProviderError
from ai_engine.providers import get_provider
from ai_engine.schemas import JobFields

_DATASET = Path(__file__).parent / "evaluations" / "agreement_change_cases.json"
_FIELDS = tuple(JobFields.model_fields)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="confirm that this command may send synthetic cases to ILMU",
    )
    parser.add_argument("--limit", type=int, default=5, help="number of cases to submit")
    parser.add_argument(
        "--diagnose",
        action="store_true",
        help="show value-free response-shape diagnostics for a failing synthetic case",
    )
    args = parser.parse_args()
    if not args.live:
        parser.error("live requests are opt-in; pass --live to continue")

    dataset = json.loads(_DATASET.read_text(encoding="utf-8"))
    cases = dataset["cases"]
    if not 1 <= args.limit <= len(cases):
        parser.error(f"--limit must be between 1 and {len(cases)}")
    settings = get_settings()
    if settings.provider != "ilmu":
        parser.error("set AI_ENGINE_PROVIDER=ilmu and configure runtime credentials first")

    agreement = JobFields.model_validate(dataset["agreement"])
    selected = cases[: args.limit]
    matches = 0
    try:
        provider = get_provider(require_real=True)
    except ProviderError as exc:
        parser.error(f"provider configuration failed ({type(exc).__name__})")
    print(f"Evaluating {len(selected)} synthetic cases with configured model {settings.model}.")
    for case in selected:
        try:
            result = provider.extract_proposed_changes(
                agreement,
                case["message"],
                today=dataset["reference_date"],
                diagnostic=args.diagnose,
            )
        except ProviderError as exc:
            print(f"{case['id']}: provider failure ({type(exc).__name__}); evaluation stopped.")
            if args.diagnose:
                print(str(exc))
            return 2

        result_payload = result.as_backend_payload()
        agreement_payload = agreement.as_backend_payload()
        actual = {
            field: result_payload[field]
            for field in _FIELDS
            if field not in {"source_quotes", "uncertain_fields"}
            and result_payload[field] is not None
            and result_payload[field] != agreement_payload[field]
        }
        expected = case["expected_fields"]
        expected_ambiguous = set(case["expected_ambiguous_fields"])
        passed = actual == expected and set(result.uncertain_fields) == expected_ambiguous
        matches += int(passed)
        print(f"{case['id']}: {'PASS' if passed else 'MISMATCH'}")

    print(f"Exact case match: {matches}/{len(selected)}")
    print("This synthetic smoke evaluation is not a validated accuracy benchmark.")
    return 0 if matches == len(selected) else 1


if __name__ == "__main__":
    raise SystemExit(main())
