import json
from types import SimpleNamespace
from unittest.mock import Mock

from evaluation.benchmark import record_generation


def test_zero_gpu_quota_saves_work_and_resume_skips_completed_rows(tmp_path):
    cases = [{"id": str(i), "question": f"Question {i}", "expected_section_ids": [], "checks": []} for i in range(3)]
    rows = [{"id": case["id"]} for case in cases]
    rankings = {case["id"]: {"auto": []} for case in cases}
    args = SimpleNamespace(strategy="auto", code_only=False, ollama_url="", profile="beta", output=tmp_path / "report.json")
    result = {"cases": rows}
    answer = {"generation": {"answer": "Answer", "citations": [], "insufficient_evidence": False}}
    session = Mock()
    session.submit.side_effect = [Mock(result=Mock(return_value=answer)), Mock(result=Mock(side_effect=RuntimeError(
        "You have exceeded your free ZeroGPU quota.")),)]

    record_generation(args, cases, rows, rankings, session, result)
    saved = json.loads(args.output.read_text(encoding="utf-8"))
    assert saved["generation_status"] == "quota"
    assert saved["cases"][0]["generation"]["answer"] == "Answer"
    assert saved["cases"][1]["generation"]["failure_kind"] == "quota"
    assert "generation" not in saved["cases"][2]

    resumed = Mock()
    resumed.submit.return_value.result.return_value = answer
    record_generation(args, cases, saved["cases"], rankings, resumed, saved)
    assert resumed.submit.call_count == 2
    assert resumed.submit.call_args_list[0].args[0] == "Question 1"
    assert json.loads(args.output.read_text(encoding="utf-8"))["generation_status"] == "completed"
