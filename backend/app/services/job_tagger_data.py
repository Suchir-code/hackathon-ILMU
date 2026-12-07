"""Synthetic training data for our job-detail tagger (job_tagger.py).

Messages are generated from sentence patterns filled with job titles, places
and business names. Some patterns and some names are kept aside for TESTING
only, so the score shows how the model copes with wording and names it never
saw. All examples are made up; no real chats are used.
"""

import random
import re

# Patterns: {job} {loc} {org} are labelled; {day} {day_en} {time} {pay} are not.
TRAIN_PATTERNS = [
    "{org} perlukan {job} di {loc} {day}, {time}, {pay}",
    "Hi, kami cari {job} untuk event kat {loc}, {pay}",
    "{job} needed at {loc} this {day_en}, {pay}",
    "Looking for a {job} in {loc}, {pay}",
    "Boleh tak jadi {job} kat {loc} {day}? Upah {pay}",
    "Ada kerja {job} di {loc}, {time}, gaji {pay}",
    "{org} is hiring a part-time {job} at {loc}, {pay}",
    "Kerja kosong: {job}, lokasi {loc}, {pay}",
    "Nak cari {job} untuk {org} dekat {loc}, {pay}",
    "We are {org}, looking for a {job} at our outlet in {loc}, {pay}",
    "Urgent! {job} diperlukan di {loc} {day}, {pay}",
    "Sape free {day}? Jadi {job} kat {loc}, {pay}",
    "Tolong jadi {job} untuk majlis di {loc}, {pay}",
    "Vacancy: {job} at {org}, {loc}. Pay {pay}",
    "{org} cari {job}, {time}, {pay}, tempat {loc}",
    "Part time {job} @ {loc}, {pay}",
    "Need a {job} for a wedding at {loc} on {day_en}, {pay}",
    "Jawatan {job} di {org}, {loc}, gaji {pay}",
    "Hai, saya dari {org}. Kami perlukan {job} di {loc} {day}",
    "Can you help as {job} at {loc}? {pay}",
    "Kerja sebagai {job} kat {loc}, {time}",
    "{job} wanted, {loc} area, {pay}",
    "Job: {job} | Venue: {loc} | Pay: {pay}",
    "{day} ada slot {job} di {loc}, bayaran {pay}",
    "Salam, {org} nak ambil {job} {day}, {time}, {pay}",
    "Ada sesiapa boleh buat kerja {job}? {pay}, {day}",
    "{org} sedang mencari {job} di {loc}",
    "Kami dari {org}, perlu {job} untuk {day} di {loc}",
    "Interested to be a {job}? {org}, {loc}, {pay}",
    "Hello, {org} here. We need a {job} in {loc} {day_en}",
    "Ada job {job} untuk {org}, tempat kat {loc}, {pay}",
    "{loc} - {org} perlukan {job}, {pay}",
    "Kerja part time {job} di {loc} dengan {org}, {time}",
    "Mencari {job} segera di kawasan {loc}, {pay}",
    "{job} for {org} event at {loc}, {time}, {pay}",
    "Sesiapa nak jadi {job} untuk {org}? {loc}, {pay}",
    # Real chats also mention the occasion, a head count and greetings: not labelled.
    "Perlu {num} orang {job} untuk {thing} di {loc}, {pay}",
    "We need {num} {job} for a {thing} at {loc} on {day_en}",
    "Hi {person}, {job} untuk {thing} {day}, {pay}",
    "Dear {person}, {org} needs a {job} at {loc}",
    "{job} untuk {thing} {day}, {pay}",
    "Tolong jadi {job} untuk {thing} kat {loc}, {time}",
    "Ada {thing} {day}, perlu {job}, {pay}",
    "Salam {person}, {org} ada {thing} {day_en}, cari {num} {job}",
    "{num} {job} needed for {thing}, {pay}, {time}",
    "Ada kerja {day}, nanti saya bagitau, {pay}",
]
TEST_PATTERNS = [
    "Bro, {org} tengah cari {job} kat {loc}, {pay}",
    "Anyone interested to work as {job} in {loc}? {pay}",
    "Perlukan segera {job} untuk {org} di {loc}",
    "{loc}: {job} needed {day_en}, {pay}",
    "Minggu ni {org} perlukan {job} sekitar {loc}, {pay}",
    "Hiring {job} for {org} at {loc}, {time}",
]

TRAIN_VALUES = {
    "job": [
        "jaga booth",
        "promoter",
        "usher",
        "waiter",
        "barista",
        "cashier",
        "rider",
        "driver",
        "tutor",
        "photographer",
        "cleaner",
        "kitchen helper",
        "pembantu kedai",
        "tukang masak",
        "event crew",
        "admin assistant",
        "data entry clerk",
        "receptionist",
        "security guard",
        "juruwang",
        "setup crew",
        "sales assistant",
        "babysitter",
        "despatch",
        "jurugambar",
        "pembantu dapur",
        "crew kenduri",
        "MC",
        "dishwasher",
        "runner",
    ],
    "loc": [
        "Ipoh",
        "Shah Alam",
        "Mid Valley",
        "Bangsar",
        "Cheras",
        "Puchong",
        "Subang Jaya",
        "Kajang",
        "Seremban",
        "Klang",
        "Johor Bahru",
        "Petaling Jaya",
        "Bukit Jalil",
        "Dewan Seri Kembangan",
        "Pavilion KL",
        "Kota Bharu",
        "Georgetown",
        "Setapak",
        "IOI City Mall",
        "Taman Melawati",
        "Bandar Baru Bangi",
        "KLCC",
    ],
    "org": [
        "Faiz Events",
        "Kedai Roti Ani",
        "ABC Trading Sdn Bhd",
        "Kafe Sri Melati",
        "Bintang Catering",
        "Lim Bakery",
        "Studio Kita",
        "Mega Services",
        "Restoran Selera Kampung",
        "Gemilang Enterprise",
        "Syarikat Maju Jaya",
        "Butik Aisyah",
    ],
}
TEST_VALUES = {
    "job": [
        "penyambut tetamu",
        "juruteknik",
        "tukang kebun",
        "steward",
        "packer",
        "storekeeper",
        "emcee",
        "pemandu lori",
        "tukang jahit",
        "lifeguard",
    ],
    "loc": [
        "Kuantan",
        "Melaka Sentral",
        "Sunway Pyramid",
        "Alor Setar",
        "Cyberjaya",
        "Wangsa Maju",
        "Dewan Merdeka",
        "Kota Kinabalu",
        "Nilai",
        "Aeon Tebrau",
    ],
    "org": [
        "Harmoni Events",
        "Kedai Runcit Pak Ali",
        "Nusantara Resources Sdn Bhd",
        "Cahaya Studio",
        "Teratai Catering",
        "Restoran Nasi Lemak Kak Yah",
    ],
}
FILLERS = {
    "day": ["Sabtu ni", "Ahad ni", "esok", "Jumaat ini", "lusa", "minggu depan"],
    "day_en": ["Saturday", "Sunday", "Friday", "weekend"],
    "time": ["10 pagi - 6 petang", "9am-5pm", "8 pagi sampai 2 petang", "2pm-10pm", "7.00-15.00"],
    "pay": ["RM80", "RM120 sehari", "RM15 sejam", "RM100 cash", "RM1,500 sebulan",
            "RM90 per day", "RM60"],
    "num": ["2", "3", "5", "10", "dua", "tiga"],
    "thing": ["kenduri", "majlis kahwin", "kedai roti", "event syarikat", "launch event",
              "birthday party", "open house", "pameran", "jualan murah", "makan malam",
              "annual dinner", "roadshow"],
    "person": ["Aina", "Faiz", "Mei Ling", "Ravi", "Kak Ros", "Encik Hamid", "bro", "semua"],
}  # fmt: skip

# Name parts for building many more training names. None of these appear in
# TEST_VALUES, so test names stay unseen.
_NAME_WORDS = [
    "Seri",
    "Indah",
    "Murni",
    "Jaya",
    "Bestari",
    "Permai",
    "Mutiara",
    "Delima",
    "Kenanga",
    "Cempaka",
    "Wawasan",
    "Damai",
    "Sentosa",
    "Mewah",
    "Bayu",
    "Suria",
    "Pelangi",
    "Anggun",
    "Mawar",
    "Lim",
    "Tan",
    "Wong",
    "Raju",
    "Kumar",
    "Siti",
    "Ahmad",
    "Mei Ling",
    "Ravi",
    "Ah Seng",
    "Zainab",
    "Hock Lee",
    "Sinar",
    "Bunga",
    "Kasih",
    "Tiara",
    "Puteri",
]
_ORG_SUFFIX = [
    "Events",
    "Catering",
    "Studio",
    "Enterprise",
    "Trading",
    "Services",
    "Sdn Bhd",
    "Resources",
    "Bakery",
    "Cafe",
    "Holdings",
    "Logistics",
    "Event Management",
]
_ORG_PREFIX = [
    "Kedai",
    "Restoran",
    "Butik",
    "Syarikat",
    "Kafe",
    "Gerai",
    "Pusat Tuisyen",
    "Kedai Makan",
    "Kedai Kek",
]
_JOB_PARTS = [("pembantu", ["kedai", "dapur", "gudang", "kafe", "butik", "am"]),
              ("tukang", ["masak", "cuci", "cat", "paip"]),
              ("pemandu", ["van", "kereta", "bas"]),
              ("", ["kitchen", "warehouse", "event", "store", "office", "admin"]),
              ]  # fmt: skip
_JOB_TAILS = ["helper", "assistant", "crew", "staff", "worker"]
_LOC_PARTS = ["Taman", "Bandar", "Dewan", "Kota", "Pasar", "Desa", "Kampung", "Plaza"]


def _built_values(rng: random.Random) -> dict:
    def name() -> str:
        return " ".join(rng.sample(_NAME_WORDS, rng.choice([1, 1, 2])))

    orgs = [f"{name()} {rng.choice(_ORG_SUFFIX)}" for _ in range(60)]
    orgs += [f"{rng.choice(_ORG_PREFIX)} {name()}" for _ in range(40)]
    jobs = []
    for head, tails in _JOB_PARTS:
        for tail in tails:
            jobs += [f"{head} {tail}"] if head else [f"{tail} {t}" for t in _JOB_TAILS]
    locs = [f"{rng.choice(_LOC_PARTS)} {name()}" for _ in range(40)]
    locs += [f"{name()} {rng.choice(['Mall', 'Square', 'Utama', 'Sentral', 'Jaya'])}"
             for _ in range(20)]  # fmt: skip
    return {
        "job": TRAIN_VALUES["job"] + jobs,
        "loc": TRAIN_VALUES["loc"] + locs,
        "org": TRAIN_VALUES["org"] + orgs,
    }


LABELS = {"job": "JOB", "loc": "LOC", "org": "ORG"}
_SLOT = re.compile(r"\{(\w+)\}")
_TOKEN = re.compile(r"\w+(?:[-'’.]\w+)*|[^\w\s]")


def _fill(pattern: str, values: dict, rng: random.Random) -> list[tuple[str, str]]:
    """One labelled message as (token, tag) pairs, with B-/I- tags for slots."""
    pairs: list[tuple[str, str]] = []
    pos = 0
    for match in _SLOT.finditer(pattern):
        pairs += [(t, "O") for t in _TOKEN.findall(pattern[pos : match.start()])]
        slot = match.group(1)
        words = _TOKEN.findall(rng.choice(values[slot] if slot in values else FILLERS[slot]))
        label = LABELS.get(slot)
        for i, word in enumerate(words):
            pairs.append((word, "O" if label is None else ("B-" if i == 0 else "I-") + label))
        pos = match.end()
    pairs += [(t, "O") for t in _TOKEN.findall(pattern[pos:])]
    if rng.random() < 0.2:  # many people type in lower case
        pairs = [(t.lower(), tag) for t, tag in pairs]
    return pairs


def generate(patterns: list[str], values: dict, per_pattern: int, seed: int) -> list:
    rng = random.Random(seed)
    return [_fill(p, values, rng) for p in patterns for _ in range(per_pattern)]


def training_set() -> list:
    return generate(TRAIN_PATTERNS, _built_values(random.Random(0)), per_pattern=25, seed=1)


def test_set() -> list:
    """Patterns AND names the model never saw in training."""
    return generate(TEST_PATTERNS, TEST_VALUES, per_pattern=20, seed=2)
