"""Score our trained job-detail tagger (app/services/job_tagger.py).

1. Unseen synthetic messages: sentence patterns AND names never used in
   training. Precision = tagged spans that are right; recall = expected spans
   found.
2. Hand-written messages: our rules alone vs rules + model, for job title,
   work location and hiring party. NEW_MESSAGES were written after the rules
   and were not used to tune either.

Run from backend/:  python -m scripts.evaluate_job_tagger
"""

from app.services import job_tagger
from app.services.job_tagger_data import test_set
from app.services.own_extractor import read
from scripts.evaluate_own_extractor import CASES, TODAY

FIELDS = ["job_title", "work_location", "hiring_party"]

NEW_MESSAGES = [
    ("Bro esok free tak? Tolong jaga kaunter kat Sunway Pyramid 12-8pm, RM100, makan tengah"
     " hari ada", {"job_title": "Jaga kaunter", "work_location": "Sunway Pyramid"}),
    ("We need 3 ushers for a launch event at KLCC Convention Centre on Saturday, 5pm to 11pm,"
     " RM150 each, paid within 7 days",
     {"job_title": "ushers", "work_location": "KLCC Convention Centre"}),
    ("Kak, Ahad ni nak minta tolong babysit 5 jam di rumah saya Setia Alam, RM20 sejam",
     {"job_title": "Babysit", "work_location": "Setia Alam"}),
    ("Part-time cleaner, office at Menara ABC, Mon-Fri 7am-10am, RM1,200 a month, EPF included",
     {"job_title": "Cleaner", "work_location": "Menara ABC"}),
    ("Dear Hafiz, translation job Malay to English, 20 pages, RM300 total, pay by DuitNow",
     {"job_title": "translation"}),
    ("Ada job event Sabtu, nanti PM saya", {}),
    ("Promoter susu di Aeon Bukit Tinggi, 10 pagi - 10 malam, RM120/hari, pakai baju putih",
     {"job_title": "Promoter", "work_location": "Aeon Bukit Tinggi"}),
    ("Perlukan segera juruteknik aircond untuk Harmoni Services di Kuantan, RM150 sehari",
     {"job_title": "juruteknik aircond", "work_location": "Kuantan",
      "hiring_party": "Harmoni Services"}),
]  # fmt: skip

# Written after the model's last change, with answers fixed before it was run.
FRESH_MESSAGES = [
    ("Assalamualaikum, Teguh Logistics perlukan 4 orang loader di gudang Shah Alam, RM90"
     " sehari", {"hiring_party": "Teguh Logistics", "job_title": "loader",
                 "work_location": "Shah Alam"}),
    ("Sesiapa berminat jadi pengawal keselamatan malam di Taman Bukit Indah, RM2,000 sebulan",
     {"job_title": "pengawal keselamatan", "work_location": "Taman Bukit Indah"}),
    ("Hi Danial, can you be our stage manager for the annual dinner at Berjaya Times Square?"
     " RM400", {"job_title": "stage manager", "work_location": "Berjaya Times Square"}),
    ("Kedai Bunga Melur cari florist assistant, Sabtu ni, 9pg-6ptg, RM80",
     {"hiring_party": "Kedai Bunga Melur", "job_title": "florist assistant"}),
    ("Need 2 crew for roadshow this weekend at Sunway Velocity, RM110/day",
     {"job_title": "crew", "work_location": "Sunway Velocity"}),
    ("Ada kerja angkat kotak kat Bangi esok, RM70",
     {"job_title": "angkat kotak", "work_location": "Bangi"}),
    ("Bina Jaya Construction needs a site helper at Rawang, RM100 per day",
     {"hiring_party": "Bina Jaya Construction", "job_title": "site helper",
      "work_location": "Rawang"}),
    ("Tolong saya jaga kedai runcit sekejap petang ni, RM30", {"job_title": "jaga kedai"}),
    ("Urgent: tutor Sejarah SPM, online, RM50 sejam", {"job_title": "tutor"}),
    ("Mak cik nak minta tolong masak untuk tahlil Jumaat ni kat rumah, RM150",
     {"job_title": "masak"}),
]  # fmt: skip


def _gold(pairs: list) -> set:
    found, current = [], None
    for word, tag in pairs:
        if tag.startswith("I-") and current:
            current[1].append(word)
            continue
        if current:
            found.append((current[0], " ".join(current[1])))
            current = None
        if tag.startswith("B-"):
            current = [tag[2:], [word]]
    if current:
        found.append((current[0], " ".join(current[1])))
    return set(found)


def unseen_scores() -> tuple[float, float]:
    right = wrong = missed = 0
    for pairs in test_set():
        text = " ".join(w for w, _ in pairs)
        expected = _gold(pairs)
        got = {
            (label, phrase)
            for label, phrase, margin in job_tagger.spans(text)
            if margin >= job_tagger.MIN_MARGIN
        }
        right += len(expected & got)
        wrong += len(got - expected)
        missed += len(expected - got)
    return right / max(right + wrong, 1), right / max(right + missed, 1)


def compare(messages: list) -> dict:
    """{"rules": (right, wrong), "rules + model": (right, wrong)} over FIELDS."""
    out = {}
    for name, use_model in (("rules", False), ("rules + model", True)):
        right = wrong = 0
        for text, expected in messages:
            got = read(text, TODAY, use_model=use_model)
            for field in FIELDS:
                want, have = expected.get(field, ""), got.get(field) or ""
                if have and have.lower() == want.lower():
                    right += 1
                elif have:
                    wrong += 1
        out[name] = (right, wrong)
    return out


if __name__ == "__main__":
    precision, recall = unseen_scores()
    print(f"Unseen synthetic messages: precision {precision:.0%}, recall {recall:.0%}")
    for label, messages in (
        ("Hand-written (24)", CASES),
        ("Second set (8)", NEW_MESSAGES),
        ("Fresh, never seen (10)", FRESH_MESSAGES),
    ):
        print(f"\n{label}: right / wrong for title, place, hiring party")
        for name, (right, wrong) in compare(messages).items():
            print(f"  {name:14} {right:3} right  {wrong:3} wrong")
