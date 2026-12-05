"""Check stored job_submissions.normalised_text for unmasked sensitive data.

Not part of pytest — run manually:

    cd backend
    python scripts/check_masking.py

Reads every row's normalised_text with the service-role client and reports
how many contain:
  * an IC-like pattern (12 digits in 6-2-4 grouping, dashed or not)
  * a 13-17 digit run (potential bank/card numbers)

Prints COUNTS and row ids only — never the stored text itself, so the report
is safe to paste anywhere. A non-zero count means masking failed for that
row and the row should be reviewed and re-masked or deleted.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.db import get_supabase  # noqa: E402

IC_LIKE = re.compile(r"\b\d{6}-?\d{2}-?\d{4}\b")
LONG_DIGIT_RUN = re.compile(r"\b\d{13,17}\b")

BATCH = 1000


def main() -> int:
    sb = get_supabase()
    ic_hits: list[str] = []
    digit_hits: list[str] = []
    scanned = 0

    offset = 0
    while True:
        response = (
            sb.table("job_submissions")
            .select("id, normalised_text")
            .order("created_at")
            .range(offset, offset + BATCH - 1)
            .execute()
        )
        rows = response.data or []
        if not rows:
            break
        for row in rows:
            text = row.get("normalised_text") or ""
            if IC_LIKE.search(text):
                ic_hits.append(row["id"])
            if LONG_DIGIT_RUN.search(text):
                digit_hits.append(row["id"])
        scanned += len(rows)
        if len(rows) < BATCH:
            break
        offset += BATCH

    print(f"rows scanned: {scanned}")
    print(f"rows with an unmasked IC-like pattern: {len(ic_hits)}")
    print(f"rows with a 13-17 digit run: {len(digit_hits)}")
    if ic_hits:
        print(f"  ic-like row ids: {', '.join(ic_hits)}")
    if digit_hits:
        print(f"  digit-run row ids: {', '.join(digit_hits)}")
    if ic_hits or digit_hits:
        print("REVIEW NEEDED: masking appears to have failed for the rows above.")
        return 1
    print("OK: no unmasked IC-like patterns or long digit runs found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
