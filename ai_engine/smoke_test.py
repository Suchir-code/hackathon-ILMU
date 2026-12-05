"""Opt-in live connectivity check: ``python -m ai_engine.smoke_test``."""

import time

from ai_engine.config import get_settings
from ai_engine.exceptions import ProviderError
from ai_engine.providers.ilmu import IlmuProvider


def main() -> int:
    """Send a synthetic prompt and report sanitized connection status."""
    settings = get_settings()
    if settings.provider != "ilmu":
        print("Set AI_ENGINE_PROVIDER=ilmu to run the live connectivity check.")
        return 2
    try:
        provider = IlmuProvider(settings)
        started = time.perf_counter()
        result = provider.extract_job_information(
            "Synthetic test only: A helper is needed on 20 Dec 2026 for one day, RM100 cash."
        )
        elapsed = time.perf_counter() - started
    except ProviderError as exc:
        print(f"ILMU connectivity check failed: {exc}")
        return 1
    print(f"ILMU connectivity check succeeded; model={provider.model}; duration={elapsed:.2f}s")
    print(f"Validated JobFields: {len(result.model_fields_set)} fields returned.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
