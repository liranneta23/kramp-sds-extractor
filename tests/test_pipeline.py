import json

from sds_extractor.pipeline import write_results
from sds_extractor.schema import ExtractionRecord


def make_record(name: str, needs_review: bool) -> ExtractionRecord:
    return ExtractionRecord(source_file=name, needs_review=needs_review, pipeline_version="test")


def test_files_are_written_and_only_flagged_records_go_to_needs_review(tmp_path):
    records = [make_record("a.pdf", False), make_record("b.pdf", True)]
    write_results(records, tmp_path)
    everything = json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))
    flagged = json.loads((tmp_path / "needs_review.json").read_text(encoding="utf-8"))
    assert [(r["source_file"], r["needs_review"]) for r in everything] == [("a.pdf", False), ("b.pdf", True)]
    assert [r["source_file"] for r in flagged] == ["b.pdf"]


def test_needs_review_file_is_written_empty_when_nothing_is_flagged(tmp_path):
    write_results([make_record("a.pdf", False)], tmp_path)
    assert json.loads((tmp_path / "needs_review.json").read_text(encoding="utf-8")) == []
