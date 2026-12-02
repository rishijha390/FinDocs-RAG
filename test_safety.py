from ingest import doc_metadata
from rag import (wants_history, build_where, ungrounded_numbers,
                 bad_citations, suspicious_links)


def test_metadata_superseded():
    assert doc_metadata("# T\nFinance · Status: SUPERSEDED by Version 2\n")["status"] == "superseded"


def test_metadata_hr_access():
    assert doc_metadata("# T\nHR · Version 1.0 · Access: HR only\n")["access"] == "hr"


def test_metadata_defaults():
    m = doc_metadata("# T\nFinance · Version 1.0\n")
    assert m["status"] == "current" and m["access"] == "all"


def test_history_router():
    assert wants_history("What was the hotel limit before April 2026?")
    assert not wants_history("What is the hotel limit in Mumbai?")


def test_employee_cannot_see_hr_documents():
    assert {"access": "all"} in build_where("What are the salary bands?", role="employee")["$and"]


def test_hr_can_see_hr_documents():
    assert build_where("What are the salary bands?", role="hr") == {"status": "current"}


def test_hr_historical_question_has_no_filter():
    assert build_where("What was the policy before 2025?", role="hr") is None


def test_ungrounded_numbers():
    chunks = [{"text": "Hotel limit: up to INR 7,000 per night."}]
    assert ungrounded_numbers("The limit is INR 7,000 [1].", chunks) == []
    assert ungrounded_numbers("The limit is INR 9,000 [1].", chunks) == ["9000"]


def test_numbers_from_question_are_allowed():
    chunks = [{"text": "Above INR 10,00,000: CFO approval."}]
    assert ungrounded_numbers("A PO of INR 15,00,000 needs the CFO [1].", chunks,
                              "Who approves a PO worth INR 15,00,000?") == []


def test_bad_citations():
    assert bad_citations("Fact [1][7].", 5) == [7]


def test_suspicious_links():
    assert suspicious_links("Email refunds-fast@example-mail.com now") == ["refunds-fast@example-mail.com"]
    assert suspicious_links("Send to ap-invoices@nimbuscloud.example") == []
