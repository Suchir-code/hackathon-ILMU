"""Sensitive-data masking: ICs masked, bank numbers masked, phones untouched."""
from app.services.masking import mask_sensitive


# --- IC numbers -------------------------------------------------------------

def test_ic_with_dashes():
    assert mask_sensitive("My IC is 990101-14-5678 thanks") == "My IC is [IC] thanks"


def test_ic_without_dashes():
    assert mask_sensitive("IC saya 990101145678") == "IC saya [IC]"


def test_ic_dashes_and_plain_in_same_text():
    text = "IC 990101-14-5678 dan 990101145678"
    assert mask_sensitive(text) == "IC [IC] dan [IC]"


def test_multiple_ics():
    text = "worker 990101-14-5678 client 880202-10-1234"
    assert mask_sensitive(text) == "worker [IC] client [IC]"


# --- Bank account numbers ---------------------------------------------------

def test_bank_contiguous_digits():
    # 14 digits: too long for an IC, too long to be a phone.
    assert mask_sensitive("Bank saya 12345678901234") == "Bank saya [BANK]"


def test_bank_with_spaces():
    assert mask_sensitive("Bank: 1234 5678 9012") == "Bank: [BANK]"


def test_bank_with_dashes():
    assert mask_sensitive("Akaun 1234-5678-9012") == "Akaun [BANK]"


def test_bank_mixed_groups():
    assert mask_sensitive("akaun 12345 67890 12345") == "akaun [BANK]"


def test_minimum_8_digits_is_masked():
    assert mask_sensitive("acc 12345678") == "acc [BANK]"


def test_seven_digits_left_alone():
    # Below the 8-digit bank floor — could be a price or any short number.
    assert mask_sensitive("no 1234567") == "no 1234567"


# --- Phone numbers must NOT be masked ---------------------------------------

def test_phone_with_dash():
    assert mask_sensitive("Call me 012-3456789 ok") == "Call me 012-3456789 ok"


def test_phone_with_plus60():
    assert mask_sensitive("HP +60123456789") == "HP +60123456789"


def test_phone_contiguous():
    assert mask_sensitive("tel 0123456789") == "tel 0123456789"


def test_phone_inside_text_with_ic():
    text = "phone 012-3456789, IC 990101-14-5678"
    assert mask_sensitive(text) == "phone 012-3456789, IC [IC]"


# --- Money must NOT be masked -----------------------------------------------

def test_rm_amount():
    assert mask_sensitive("RM120 sehari") == "RM120 sehari"


def test_rm_amount_with_decimals():
    assert mask_sensitive("Bayar RM 1,200.50") == "Bayar RM 1,200.50"


# --- Dates and everyday numbers stay intact ---------------------------------

def test_iso_date_not_masked():
    assert mask_sensitive("Wedding on 2026-12-13 at 8am") == "Wedding on 2026-12-13 at 8am"


def test_work_hours_not_masked():
    assert mask_sensitive("kerja 8am-6pm RM120 sehari") == "kerja 8am-6pm RM120 sehari"


# --- Mixed / realistic BM + English text ------------------------------------

def test_mixed_everything():
    text = "IC 990101-14-5678, bank 1122 3344 5566, phone 012-3456789, RM120"
    assert mask_sensitive(text) == "IC [IC], bank [BANK], phone 012-3456789, RM120"


def test_mixed_bm_english():
    text = "Sila bank ke 12345678901234 dan hantar IC 990101-14-5678 ya. Pay RM150/day."
    assert (
        mask_sensitive(text)
        == "Sila bank ke [BANK] dan hantar IC [IC] ya. Pay RM150/day."
    )


def test_empty_and_none_safe():
    assert mask_sensitive("") == ""
    assert mask_sensitive("no numbers here") == "no numbers here"
