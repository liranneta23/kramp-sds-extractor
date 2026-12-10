from types import SimpleNamespace

from sds_extractor.llm import build_user_message, parse_tool_answer


def make_response(tool_input: dict) -> SimpleNamespace:
    return SimpleNamespace(content=[SimpleNamespace(type="tool_use", name="record_fields", input=tool_input)])


def test_valid_tool_answer_is_parsed():
    answer = {"trade_name": "A", "revision_date": "01/02/2026", "hazard_codes": ["H225"]}
    fields = parse_tool_answer(make_response(answer))
    assert fields.trade_name == "A" and fields.hazard_codes == ["H225"]


def test_missing_fields_default_to_empty():
    fields = parse_tool_answer(make_response({}))
    assert fields.trade_name is None and fields.hazard_codes == []


def test_answer_with_the_wrong_type_is_invalid():
    assert parse_tool_answer(make_response({"hazard_codes": "H225"})) is None


def test_unexpected_field_is_invalid():
    assert parse_tool_answer(make_response({"trade_name": "A", "extra": "x"})) is None


def test_message_to_the_model_has_no_personal_data():
    message = build_user_message("Herzien op: 14.01.2026", "Handelsnaam : X info@a.nl", "H225 Tel: 020-1234567")
    assert "info@a.nl" not in message and "1234567" not in message
    assert "[EMAIL]" in message and "[PHONE]" in message


def test_answer_without_the_tool_call_is_invalid():
    assert parse_tool_answer(SimpleNamespace(content=[SimpleNamespace(type="text", text="H225")])) is None
