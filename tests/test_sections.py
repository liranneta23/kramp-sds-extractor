from sds_extractor.sections import find_section

DOCUMENT = """1.1. Productidentificatie
Handelsnaam : Test Product
1.2. Gebruik
2.1. Indeling
H999 Made-up code in 2.1
2.2. Etiketteringselementen
H225 Licht ontvlambaar
2.3. Andere gevaren
3. Samenstelling
H888 Made-up code in section 3
"""


def test_section_stops_at_the_end_heading():
    section = find_section(DOCUMENT, "2.2", "2.3")
    assert "H225" in section
    assert "H999" not in section and "H888" not in section


def test_heading_with_bullet_and_without_trailing_dot():
    text = " 2.2 Etiketteringselementen\nH225 Test\n 2.3 Andere gevaren\n"
    assert "H225" in find_section(text, "2.2", "2.3")


def test_section_can_cross_a_page_break():
    text = "2.2. Etiketteringselementen\nH225 Test\n(Vervolg op blz. 2)\nAanvullende gegevens\nH319 Test\n2.3. Andere gevaren"
    section = find_section(text, "2.2", "2.3")
    assert "H225" in section and "H319" in section


def test_missing_section_returns_none():
    assert find_section("1.1. Alleen sectie een\n1.2. Gebruik\n", "2.2", "2.3") is None


def test_only_the_first_occurrence_of_a_heading_counts():
    text = "1.1. Productidentificatie\nHandelsnaam : Echt\n1.2. Gebruik\n1.1 Handelsnaam Gewijzigd\n"
    section = find_section(text, "1.1", "1.2")
    assert "Echt" in section and "Gewijzigd" not in section


def test_bare_number_is_not_a_heading():
    text = "2.2. Etiketteringselementen\nH225 Test\n63.0\nH319 Test\n2.3. Andere gevaren\n"
    assert "H319" in find_section(text, "2.2", "2.3")


def test_missing_end_heading_stops_at_the_next_heading():
    text = "2.2. Etiketteringselementen\nH225 Test\n3.1 Stoffen\nH888 elders\n"
    section = find_section(text, "2.2", "2.3")
    assert "H225" in section and "H888" not in section
