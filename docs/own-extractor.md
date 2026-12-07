# Our own job-detail extractor

`backend/app/services/own_extractor.py` reads job details with fixed rules, on our own server, with
no AI. It is rule-based, not a trained model.

| Reads | Examples |
|---|---|
| Pay and unit | `RM120 sehari`, `RM9 per hour`, `RM1,800 sebulan`, `150 ringgit` |
| Working hours | `10 pagi sampai 6 petang`, `10am-6pm`, `10.00-18.00` |
| Date | `Jumaat ni`, `this Friday`, `esok`, `lusa` |
| Payment method and date | `cash`, `bank in`, `bayar hari sama` |
| Job title | common short jobs: `jaga booth`, promoter, usher, rider, barista... |
| Place | `kat Ipoh`, `di Shah Alam`, `at Mid Valley` |
| Names | greeting (`Hi Aina`) and signature (`- Encik Faiz`) |

## How it is used

- Pay, hours and clear dates **override** the AI. Title, place and names only **fill blanks** the
  AI left.
- When ILMU is unavailable, the user still gets what our reader found.
- With `OWN_EXTRACTOR_FIRST=true` in Render, ILMU is **skipped** when our reader finds the title,
  place, pay and a date or time. Off by default.

## Score

16 hand-written messages, `python -m scripts.evaluate_own_extractor` from `backend/`:

- 71 values right, 0 wrong, 0 missed of those expected
- 7 of 16 messages complete enough to skip ILMU

The rules were written while looking at these examples, so this shows what they cover, not
real-world accuracy. Unusual wording falls back to ILMU.
