# Our own job-detail extractor

`backend/app/services/own_extractor.py` reads job details with fixed rules, on our own server, with
no AI. Mostly fixed rules, plus a small model we trained ourselves for job title, place and
hiring business (see below).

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

ILMU reads every new message. This reader runs beside it as a check, not a replacement:

- Pay, hours and clear dates **override** the AI. Everything else (title, place, names,
  business, benefits, duties, duration) only **fills blanks** the AI left.
- When ILMU is unavailable, the user still gets what our reader found.
- `OWN_EXTRACTOR_FIRST=true` would skip ILMU when our reader finds the title, place, pay and a
  date or time. It is **off**, and we keep it off: ILMU understands wording our rules and tagger
  miss, such as "masak untuk tahlil" or "Klang ke Penang".

## Score

24 hand-written messages, `python -m scripts.evaluate_own_extractor` from `backend/`:

- 110 values right, 0 wrong, 0 missed of those expected
- 10 of 24 messages complete enough to skip ILMU

The rules were written while looking at these examples, so this shows what they cover, not
real-world accuracy. On 8 new messages written afterwards and not used for tuning, it read about
three quarters of the expected values with none wrong. It missed plurals (`ushers`), bare
English days (`on Saturday`), routes (`Klang ke Penang`) and uncommon job titles. Anything it
misses is left for ILMU.

## Our trained tagger (job title, place, hiring business)

`backend/app/services/job_tagger.py` is a small machine-learning model we wrote and trained
ourselves: an averaged perceptron that labels each word of a message as part of a job title, a
work place, a hiring business, or none. It looks at the word and the words around it, so it can
recognise titles and places it has never seen ("Perlukan segera juruteknik untuk Harmoni Events
di Kuantan").

- **Training data:** about 1,150 made-up messages in Malay, English and Manglish, generated from
  sentence patterns and name parts (`job_tagger_data.py`). No real chats.
- **Training:** about 2 seconds when the server starts, on our own server. No outside service or
  library.
- **Used last:** only for a field our rules missed, only when it is confident, and (in the AI
  path) only where ILMU left it blank.

Score (`python -m scripts.evaluate_job_tagger` from `backend/`):

| Test | Rules alone | Rules + model |
|---|---|---|
| Synthetic messages with patterns and names never used in training | | 97% of its answers right, finds 47% |
| 24 hand-written messages | 41 right, 0 wrong | 41 right, 0 wrong |
| 8 later messages | 10 right, 0 wrong | 11 right, 0 wrong |
| 10 fresh messages, answers fixed before the model was run | 10 right, 1 wrong | 13 right, 1 wrong |

Being honest about it: the first version, trained on cleaner messages, added wrong answers on
realistic messages. We added head counts, occasions and greetings to the training data and set
a high confidence level, after looking at the first two hand-written sets. The fresh set was
written afterwards and not tuned on. The one wrong answer there comes from the rules ("Helper"
for "site helper"). This is a prototype trained on synthetic data; real chats would be the next
step.
