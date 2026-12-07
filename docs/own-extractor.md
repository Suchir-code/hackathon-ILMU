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
| Hiring business | `Faiz Events`, `Kedai Roti Ani`, `ABC Trading Sdn Bhd` (when unsigned) |
| Benefits | `makan disediakan`, `minyak ditanggung`, `EPF`, `SOCSO` |
| What to wear or bring | `pakai baju hitam`, `wear black shirt`, `motor sendiri` |
| Working duration | `4 jam`, `5 hours` (not hourly rates like `RM9 per hour`) |

## How it is used

- Pay, hours and clear dates **override** the AI. Everything else (title, place, names,
  business, benefits, duties, duration) only **fills blanks** the AI left.
- When ILMU is unavailable, the user still gets what our reader found.
- With `OWN_EXTRACTOR_FIRST=true` in Render, ILMU is **skipped** when our reader finds the title,
  place, pay and a date or time. Off by default.

## Score

24 hand-written messages, `python -m scripts.evaluate_own_extractor` from `backend/`:

- 110 values right, 0 wrong, 0 missed of those expected
- 10 of 24 messages complete enough to skip ILMU

The rules were written while looking at these examples, so this shows what they cover, not
real-world accuracy. On 8 new messages written afterwards and not used for tuning, it read about
three quarters of the expected values with none wrong. It missed plurals (`ushers`), bare
English days (`on Saturday`), routes (`Klang ke Penang`) and uncommon job titles. Anything it
misses is left for ILMU.
