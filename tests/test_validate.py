from datetime import date

from sds_extractor.validate import validate_hazard_codes, validate_revision_date, validate_trade_name

SECTION_2_2 = (
    "2.2 Etiketteringselementen\nH225Licht ontvlambaar\nH319 Oogirritatie\n"
    "EUH066 Droge huid\nP210 Verwijderd houden"
)
TODAY = date(2026, 12, 9)


# ---- trade name ----


def test_clean_trade_name_passes():
    assert validate_trade_name("Test Product", "Handelsnaam : Test Product") == []


def test_missing_trade_name_or_section_is_a_problem():
    assert validate_trade_name(None, "Handelsnaam :") == ["trade name not found"]
    assert validate_trade_name("Test", None) == ["section 1.1 not found"]


def test_ufi_in_the_name_is_rejected():
    name = "Test Product UFI: F880-50PP-P00D-6M85"
    assert "trade name contains a UFI" in validate_trade_name(name, "Handelsnaam : " + name)


def test_name_that_is_not_in_the_section_is_rejected():
    assert validate_trade_name("Invented Name", "Handelsnaam : Real Name")


def test_multiline_and_pii_names_are_rejected():
    assert validate_trade_name("Test\nProduct", "Test\nProduct")
    assert validate_trade_name("Test info@example.com", "Test info@example.com")


def test_name_must_follow_a_trade_name_label():
    section = "1.1 Productidentificatie\nHandelsnaam : Test Product\nSynoniemen : Other Name"
    assert validate_trade_name("Test Product", section) == []
    assert validate_trade_name("Other Name", section)


def test_label_with_a_bullet_and_no_space_counts():
    assert validate_trade_name("BIS KIT", "· 1.1 Productidentificatie\n· Handelsnaam:BIS KIT") == []


# ---- revision date ----


def test_valid_date_passes():
    assert validate_revision_date("20/04/2026", "herzien op: 20.04.2026", today=TODAY) == []


def test_date_may_be_written_in_any_format_in_the_document():
    assert validate_revision_date("05/03/2025", "Revision date 5-3-2025", today=TODAY) == []


def test_date_not_written_in_the_document_is_rejected():
    assert validate_revision_date("20/04/2026", "herzien op: 21.04.2026", today=TODAY)


def test_future_date_is_rejected():
    assert validate_revision_date("01/01/2030", "herzien op: 01.01.2030", today=TODAY)


def test_date_older_than_five_years_is_rejected():
    assert validate_revision_date("01/01/2020", "herzien op: 01.01.2020", today=TODAY)
    assert validate_revision_date("01/01/2022", "herzien op: 01.01.2022", today=TODAY) == []


def test_print_date_on_the_same_line_is_not_the_revision_date():
    line = "Afdrukdatum: 08.07.2026 Versienummer 43 (vervangt versie 42) herzien op: 20.04.2026"
    assert validate_revision_date("20/04/2026", line, today=TODAY) == []
    assert validate_revision_date("08/07/2026", line, today=TODAY)


def test_issue_date_and_previous_version_date_are_not_the_revision_date():
    line = "Datum van uitgave: 22-11-2025 Datum herziening: 21-7-2026 Vervangt versie van: 7-12-2025"
    assert validate_revision_date("21/07/2026", line, today=TODAY) == []
    assert validate_revision_date("22/11/2025", line, today=TODAY)
    assert validate_revision_date("07/12/2025", line, today=TODAY)


def test_label_after_the_date_in_brackets_counts():
    line = "21-7-2026 (Datum herziening) NL (Nederlands) 1/15"
    assert validate_revision_date("21/07/2026", line, today=TODAY) == []


def test_date_without_any_revision_label_is_rejected():
    assert validate_revision_date("20/04/2026", "Datum: 20.04.2026", today=TODAY)


def test_wrong_format_and_impossible_dates_are_rejected():
    assert validate_revision_date("2026-04-20", "2026-04-20", today=TODAY)
    assert validate_revision_date("31/02/2026", "31.02.2026", today=TODAY)
    assert validate_revision_date(None, "", today=TODAY) == ["revision date not found"]


# ---- hazard codes ----


def test_codes_found_in_section_pass_even_when_glued_to_a_word():
    assert validate_hazard_codes(["H225", "H319"], SECTION_2_2) == []


def test_invented_code_from_the_model_is_rejected():
    assert "H999 does not appear in section 2.2" in validate_hazard_codes(["H225", "H319", "H999"], SECTION_2_2)


def test_missed_code_is_rejected():
    problems = validate_hazard_codes(["H225"], SECTION_2_2)
    assert any("H319" in problem for problem in problems)


def test_euh_and_p_codes_are_not_expected_and_not_accepted():
    assert validate_hazard_codes(["H225", "H319", "EUH066"], SECTION_2_2)
    assert validate_hazard_codes(["H225", "H319", "P210"], SECTION_2_2)


def test_duplicate_codes_are_rejected():
    assert validate_hazard_codes(["H225", "H225", "H319"], SECTION_2_2)


def test_suffix_in_the_text_is_matched_by_the_base_code():
    assert validate_hazard_codes(["H361"], "2.2 Etiketten\nH361f Kan de vruchtbaarheid schaden") == []


def test_missing_section_is_a_problem_but_an_empty_list_is_fine():
    assert validate_hazard_codes([], None) == ["section 2.2 not found"]
    assert validate_hazard_codes([], "2.2 Etiketten\nGevarenaanduidingen: Niet van toepassing\nEUH208 Test") == []
