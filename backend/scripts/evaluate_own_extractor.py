"""Score our own extractor (app/services/own_extractor.py) field by field.

The messages and expected answers are hand-written examples, not real chats,
so this shows what the rules cover, not real-world accuracy.

Run from backend/:  python -m scripts.evaluate_own_extractor
"""

from datetime import date

from app.services.own_extractor import is_complete, read

TODAY = date(2026, 12, 8)  # a Tuesday

# (message, expected fields). Fields left out are expected to stay empty.
CASES = [
    ("Jumaat ni boleh jaga booth kat Ipoh? Upah RM85.",
     {"job_title": "Jaga booth", "work_location": "Ipoh", "work_date": "2026-12-11",
      "payment_amount": "85.00"}),
    ("Hi Aina, Sabtu ni jaga booth kat Ipoh 10am-6pm, upah RM120 sehari, bayar cash hari sama."
     " - Encik Faiz",
     {"job_title": "Jaga booth", "work_location": "Ipoh", "worker_name": "Aina",
      "hiring_party": "Encik Faiz", "work_date": "2026-12-12", "start_time": "10:00",
      "end_time": "18:00", "payment_amount": "120.00", "payment_unit": "day",
      "payment_method": "cash", "payment_deadline": "2026-12-12"}),
    ("Promoter needed at Mid Valley, Saturday, RM90 per day",
     {"job_title": "Promoter", "work_location": "Mid Valley", "payment_amount": "90.00",
      "payment_unit": "day"}),
    ("Kami perlukan pembantu kedai di Shah Alam, 2 petang sampai 10 malam, gaji RM60 sehari",
     {"job_title": "Pembantu kedai", "work_location": "Shah Alam", "start_time": "14:00",
      "end_time": "22:00", "payment_amount": "60.00", "payment_unit": "day"}),
    ("Looking for a part time barista in Subang, RM9 per hour",
     {"job_title": "Barista", "work_location": "Subang", "payment_amount": "9.00",
      "payment_unit": "hour"}),
    ("Esok boleh tolong angkat barang di Puchong? RM100 cash",
     {"job_title": "Angkat barang", "work_location": "Puchong", "work_date": "2026-12-09",
      "payment_amount": "100.00", "payment_method": "cash"}),
    ("Usher for concert at Bukit Jalil, RM110 per show - Kak Mira",
     {"job_title": "Usher", "work_location": "Bukit Jalil", "payment_amount": "110.00",
      "hiring_party": "Kak Mira"}),
    ("Cari rider hantar kek area Shah Alam, RM8 setiap trip",
     {"job_title": "Rider", "payment_amount": "8.00", "payment_unit": "job"}),
    ("Waiter diperlukan untuk kenduri di Kajang, Ahad ni, RM70",
     {"job_title": "Waiter", "work_location": "Kajang", "work_date": "2026-12-13",
      "payment_amount": "70.00"}),
    ("Tuition Matematik untuk anak Form 2, RM45 sejam",
     {"job_title": "Tuition", "payment_amount": "45.00", "payment_unit": "hour"}),
    ("Photographer for graduation at UiTM Shah Alam, 9am-1pm, RM350 bank in",
     {"job_title": "Photographer", "work_location": "UiTM Shah Alam", "start_time": "09:00",
      "end_time": "13:00", "payment_amount": "350.00", "payment_method": "bank_transfer"}),
    ("Cuci rumah lepas renovation di Cheras, 4 jam, upah RM80",
     {"job_title": "Cuci rumah", "work_location": "Cheras", "working_duration": "4 hours",
      "payment_amount": "80.00"}),
    ("Event crew diperlukan Sabtu ni di Dewan Seri Kembangan, 8am-6pm, RM120",
     {"job_title": "Event crew", "work_location": "Dewan Seri Kembangan",
      "work_date": "2026-12-12", "start_time": "08:00", "end_time": "18:00",
      "payment_amount": "120.00"}),
    ("Boleh ganti shift saya di kedai buku Khamis ni? Gaji RM55",
     {"work_date": "2026-12-10", "payment_amount": "55.00"}),
    ("Need someone to help at our stall tomorrow, RM70",
     {"work_date": "2026-12-09", "payment_amount": "70.00"}),
    ("Cashier untuk kedai roti di Ipoh, 6 hari seminggu, RM1,800 sebulan",
     {"job_title": "Cashier", "work_location": "Ipoh", "payment_amount": "1800.00",
      "payment_unit": "month"}),
    # Added later, written in different styles from the first set.
    ("Faiz Events perlukan setup crew di Seremban Ahad ni, 7 pagi - 3 petang, RM100,"
     " makan disediakan",
     {"job_title": "Setup crew", "work_location": "Seremban", "hiring_party": "Faiz Events",
      "work_date": "2026-12-13", "start_time": "07:00", "end_time": "15:00",
      "payment_amount": "100.00", "benefits": "makan disediakan"}),
    ("Kitchen helper needed at our cafe in Bangsar, 4 hours, RM60, wear black shirt",
     {"job_title": "Kitchen helper", "work_location": "Bangsar", "working_duration": "4 hours",
      "payment_amount": "60.00", "responsibilities": "wear black shirt"}),
    ("Rider untuk Kedai Roti Ani, motor sendiri, RM80 sehari plus minyak ditanggung",
     {"job_title": "Rider", "hiring_party": "Kedai Roti Ani", "payment_amount": "80.00",
      "payment_unit": "day", "responsibilities": "motor sendiri",
      "benefits": "minyak ditanggung"}),
    ("salam, nk cari org tlg packing barang kat gudang Klang esok, 9pg-5ptg, rm75",
     {"job_title": "Packing", "work_location": "Klang", "work_date": "2026-12-09",
      "start_time": "09:00", "end_time": "17:00", "payment_amount": "75.00"}),
    ("Can you MC our company dinner this Friday at Hilton KL? Budget RM500, bank transfer",
     {"job_title": "MC", "work_location": "Hilton KL", "work_date": "2026-12-11",
      "payment_amount": "500.00", "payment_method": "bank_transfer"}),
    ("Perlukan tukang masak untuk kenduri Sabtu ini, bayaran RM250 tunai",
     {"job_title": "Tukang masak", "work_date": "2026-12-12", "payment_amount": "250.00",
      "payment_method": "cash"}),
    ("Lifeguard at the condo pool weekends, RM15 sejam, EPF and SOCSO",
     {"job_title": "Lifeguard", "payment_amount": "15.00", "payment_unit": "hour",
      "benefits": "EPF, SOCSO"}),
    ("Ada kerja part time minggu depan, nanti saya bagitau detail",
     {}),
]

FIELDS = ["job_title", "work_location", "hiring_party", "worker_name", "work_date",
          "start_time", "end_time", "working_duration", "payment_amount", "payment_unit",
          "payment_method", "payment_deadline", "benefits", "responsibilities"]  # fmt: skip


def _as_text(value) -> str:
    if value is None:
        return ""
    text = value.strftime("%H:%M") if hasattr(value, "strftime") and ":" in str(value) else value
    return str(text)


def evaluate() -> tuple[dict, dict, int]:
    """Per field: (right, wrong, missed); plus how many results are complete."""
    right = dict.fromkeys(FIELDS, 0)
    wrong = dict.fromkeys(FIELDS, 0)
    missed = dict.fromkeys(FIELDS, 0)
    complete = 0
    for text, expected in CASES:
        got = read(text, TODAY)
        complete += is_complete(got)
        for name in FIELDS:
            want, have = expected.get(name, ""), _as_text(got.get(name))
            if want and have == want:
                right[name] += 1
            elif have and have != want:
                wrong[name] += 1
            elif want:
                missed[name] += 1
    return {"right": right, "wrong": wrong, "missed": missed}, {}, complete


if __name__ == "__main__":
    scores, _, complete = evaluate()
    print(f"{'field':18} right  wrong  missed")
    for name in FIELDS:
        print(
            f"{name:18} {scores['right'][name]:5}  {scores['wrong'][name]:5}  "
            f"{scores['missed'][name]:6}"
        )
    total_wrong = sum(scores["wrong"].values())
    total_right = sum(scores["right"].values())
    print(f"\nvalues right: {total_right}, wrong: {total_wrong}")
    print(f"complete enough to skip the AI: {complete}/{len(CASES)} messages")
