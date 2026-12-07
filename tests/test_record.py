import json
from pathlib import Path

from niabench.llm.base import LLMResponse
from niabench.llm.record import REASONING_FILE, REPLY_FILE, RUN_FILE, save_run

MESSAGES = [{"role": "user", "content": "Find x with x*x = 49."}]


def test_saves_reply_reasoning_and_full_record(tmp_path):
    response = LLMResponse(text="x = 7", model="m", latency_s=1.5, reasoning="try 7: 49. done",
                           finish_reason="stop", usage={"completion_tokens": 12})
    folder = save_run(tmp_path / "run1", MESSAGES, response, provider="deepseek",
                      prompt="full_model/naive_v1", benchmark=Path("b/000001"), temperature=None)
    assert (folder / REPLY_FILE).read_text() == "x = 7"
    assert (folder / REASONING_FILE).read_text() == "try 7: 49. done"
    record = json.loads((folder / RUN_FILE).read_text())
    assert record["request"]["messages"] == MESSAGES
    assert record["request"]["benchmark"] == "b/000001"
    assert record["request"]["provider"] == "deepseek"
    assert record["response"]["reasoning"] == "try 7: 49. done"
    assert record["response"]["usage"] == {"completion_tokens": 12}


def test_no_reasoning_file_when_provider_returns_none(tmp_path):
    folder = save_run(tmp_path, MESSAGES, LLMResponse(text="x = 7", model="m", latency_s=0.1))
    assert not (folder / REASONING_FILE).exists()
    assert json.loads((folder / RUN_FILE).read_text())["response"]["reasoning"] is None
