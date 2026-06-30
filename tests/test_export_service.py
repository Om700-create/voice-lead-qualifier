"""
tests/test_export_service.py
------------------------------
Tests for transcript export to TXT and JSON, using a temp directory
so the real exports/ folder is untouched by the test run.
"""
import json

from src.logic.qualifier import LeadQualifierEngine
from src.services.export_service import ExportService


def _completed_engine() -> LeadQualifierEngine:
    engine = LeadQualifierEngine()
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    return engine


def test_export_txt_creates_file_with_expected_content(tmp_path):
    engine = _completed_engine()
    service = ExportService(export_dir=tmp_path)

    filename, content = service.export_txt(engine.session)
    out_path = tmp_path / filename

    assert out_path.exists()
    text = content.decode("utf-8")
    assert "HOT_LEAD" in text
    assert "Do you own your home?" in text
    assert engine.session.session_id in text


def test_export_json_creates_valid_json(tmp_path):
    engine = _completed_engine()
    service = ExportService(export_dir=tmp_path)

    filename, content = service.export_json(engine.session)
    out_path = tmp_path / filename

    assert out_path.exists()
    payload = json.loads(content.decode("utf-8"))
    assert payload["session_id"] == engine.session.session_id
    assert payload["status"] == "HOT_LEAD"
    assert payload["lead_score"] == 3
    assert isinstance(payload["lines"], list)
    assert len(payload["lines"]) > 0


def test_export_not_qualified_session(tmp_path):
    engine = LeadQualifierEngine()
    engine.submit_answer("no")
    service = ExportService(export_dir=tmp_path)

    _, txt_content = service.export_txt(engine.session)
    assert "NOT_QUALIFIED" in txt_content.decode("utf-8")
