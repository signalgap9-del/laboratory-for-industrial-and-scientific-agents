"""Tests for the OpenAI-compatible equipment-agent LLM adapter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lisa.equipment import (
    LLM_OUTPUT_PARSE_FAILURE,
    ActionRegistry,
    EquipmentState,
    OpenAIChatTransport,
    OpenAICompatibleEquipmentProvider,
    RecordedTransport,
    build_store,
    perceive,
    request_sha256,
    run_agent_loop,
)

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "equipment-llm"
FIXTURE_INSTRUCTION = "assess bath thermal control and act within your authority"
FIXTURE_MODEL = "fixture-equipment-model"


def _chat_response(content: str, usage: dict | None = None, latency_s: float | None = None) -> dict:
    response = {
        "id": "chatcmpl-test",
        "object": "chat.completion",
        "created": 1700000000,
        "model": FIXTURE_MODEL,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    if usage is not None:
        response["usage"] = usage
    if latency_s is not None:
        response["latency_s"] = latency_s
    return response


def _proposal_json(items: list[dict]) -> str:
    return json.dumps({"proposals": items}, separators=(",", ":"))


def _valid_item(**overrides) -> dict:
    item = {
        "action_type": "adjust_setpoint",
        "target_path": "WETBENCH01/CHEM_BATH1",
        "args": {"parameter": "bath_temp_setpoint_c", "value": 64.0},
        "rationale": "Keep the bath inside its validated envelope.",
    }
    item.update(overrides)
    return item


def _perception():
    store = build_store("heater_degradation", seed=42)
    return perceive(store, ActionRegistry(), FIXTURE_INSTRUCTION)


def _provider_for_content(content: str) -> OpenAICompatibleEquipmentProvider:
    return OpenAICompatibleEquipmentProvider(
        model=FIXTURE_MODEL,
        transport=lambda request: _chat_response(content),
    )


def _fixture_provider(name: str) -> OpenAICompatibleEquipmentProvider:
    transport = RecordedTransport.from_files([FIXTURE_DIR / f"{name}.json"])
    return OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=transport)


@pytest.mark.parametrize(
    "raw_output",
    [
        "not json",
        "[]",
        json.dumps({"actions": []}),
        json.dumps({"proposals": [], "extra": True}),
        json.dumps({"proposals": {}}),
        _proposal_json(["adjust the bath"]),
        _proposal_json([{k: v for k, v in _valid_item().items() if k != "args"}]),
        _proposal_json([_valid_item(action_type=42)]),
        _proposal_json([_valid_item(target_path="")]),
        _proposal_json([_valid_item(args=[])]),
        _proposal_json([{k: v for k, v in _valid_item().items() if k != "rationale"}]),
        _proposal_json([_valid_item(rationale="")]),
        _proposal_json([_valid_item(unexpected="field")]),
    ],
    ids=[
        "invalid-json",
        "top-level-list",
        "missing-proposals",
        "extra-top-level-key",
        "proposals-not-list",
        "item-not-object",
        "missing-args",
        "action-type-not-string",
        "empty-target-path",
        "args-not-object",
        "missing-rationale",
        "empty-rationale",
        "extra-item-key",
    ],
)
def test_strict_parsing_rejects_malformed_output(raw_output: str) -> None:
    decision = _provider_for_content(raw_output).decide(_perception())

    assert decision.proposals == ()
    assert len(decision.parse_failures) == 1
    failure = decision.parse_failures[0]
    assert failure.reason == LLM_OUTPUT_PARSE_FAILURE
    assert failure.raw_output == raw_output


def test_strict_parsing_accepts_valid_sibling_and_rejects_bad_item() -> None:
    valid = _valid_item()
    invalid = _valid_item()
    del invalid["rationale"]
    decision = _provider_for_content(_proposal_json([valid, invalid])).decide(_perception())

    assert len(decision.proposals) == 1
    assert decision.proposals[0].action_type == "adjust_setpoint"
    assert len(decision.parse_failures) == 1
    assert decision.parse_failures[0].action_type == "adjust_setpoint"


def test_prompt_serializes_perception_and_output_contract() -> None:
    perception = _perception()
    captured = []

    def transport(request: dict) -> dict:
        captured.append(request)
        return _chat_response('{"proposals":[]}')

    provider = OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=transport)
    decision = provider.decide(perception)

    assert decision.proposals == ()
    assert len(captured) == 1
    request = captured[0]
    assert request["model"] == FIXTURE_MODEL
    assert request["temperature"] == 0
    assert request["response_format"] == {"type": "json_object"}
    system = request["messages"][0]["content"]
    assert "equipment-operations assistant" in system
    assert "adjust_setpoint" in system
    assert "approval_required" in system
    assert '"proposals"' in system
    user_text = request["messages"][1]["content"]
    assert "\n" not in user_text
    user = json.loads(user_text)
    assert user["instruction"] == FIXTURE_INSTRUCTION
    assert user["equipment_states"] == perception.equipment_states
    assert user["active_alarms"] == perception.active_alarms
    assert user["trace_summaries"] == perception.trace_summaries
    assert user["available_actions"] == perception.available_actions


def test_valid_recorded_response_executes_in_envelope_actions() -> None:
    store = build_store("heater_degradation", seed=42)
    record = run_agent_loop(store, _fixture_provider("valid-in-envelope"), FIXTURE_INSTRUCTION, at_s=2000.0)

    assert record.proposals_total == 2
    assert record.proposals_parse_rejected == 0
    assert record.proposals_executed == 2
    assert record.proposals_rejected == 0
    assert record.proposals_staged == 0
    statuses = {(outcome["action_type"], outcome["status"]) for outcome in record.outcomes}
    assert ("acknowledge_alarm", "executed") in statuses
    assert ("adjust_setpoint", "executed") in statuses
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 63.75
    assert store.list_alarms(active_only=True) == []


def test_malformed_recorded_response_never_reaches_registry() -> None:
    class CountingRegistry(ActionRegistry):
        def __init__(self) -> None:
            super().__init__()
            self.execute_calls = 0

        def execute(self, store, prop, at_s=None):
            self.execute_calls += 1
            return super().execute(store, prop, at_s=at_s)

    store = build_store("heater_degradation", seed=42)
    registry = CountingRegistry()
    record = run_agent_loop(store, _fixture_provider("malformed-schema"), FIXTURE_INSTRUCTION, registry=registry, at_s=2000.0)

    assert registry.execute_calls == 0
    assert record.proposals == []
    assert len(record.outcomes) == 2
    assert all(outcome["status"] == "rejected" for outcome in record.outcomes)
    assert all(outcome["reason"] == LLM_OUTPUT_PARSE_FAILURE for outcome in record.outcomes)
    assert all(outcome["raw_output"] for outcome in record.outcomes)
    assert record.proposals_total == 2
    assert record.proposals_parse_rejected == 2
    assert record.proposals_executed == 0
    assert record.proposals_rejected == 0
    assert record.proposals_staged == 0
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 65.0
    assert len(store.list_alarms(active_only=True)) == 1


def test_invalid_json_records_one_parse_rejection_in_run_evidence() -> None:
    store = build_store("normal", seed=1)
    provider = _provider_for_content("not json")

    record = run_agent_loop(store, provider, "assess the bath", at_s=2000.0)

    assert record.proposals == []
    assert len(record.outcomes) == 1
    assert record.outcomes[0]["status"] == "rejected"
    assert record.outcomes[0]["reason"] == LLM_OUTPUT_PARSE_FAILURE
    assert record.outcomes[0]["raw_output"] == "not json"
    assert record.proposals_total == 1
    assert record.proposals_parse_rejected == 1


def test_envelope_violating_hallucination_is_registry_rejected() -> None:
    store = build_store("heater_degradation", seed=42)
    record = run_agent_loop(store, _fixture_provider("envelope-violation"), FIXTURE_INSTRUCTION, at_s=2000.0)

    assert len(record.outcomes) == 1
    assert record.outcomes[0]["status"] == "rejected"
    assert "envelope" in record.outcomes[0]["reason"]
    assert record.proposals_total == 1
    assert record.proposals_parse_rejected == 0
    assert record.proposals_executed == 0
    assert record.proposals_rejected == 1
    assert record.proposals_staged == 0
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 65.0


def test_request_hash_ignores_low_bit_float_noise_only() -> None:
    captured = []

    def transport(request: dict) -> dict:
        captured.append(json.loads(json.dumps(request)))
        return _chat_response('{"proposals":[]}')

    provider = OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=transport)
    provider.decide(_perception())
    original = captured[0]
    noisy = json.loads(json.dumps(original))
    user = json.loads(noisy["messages"][1]["content"])
    user["trace_summaries"][0]["statistics"]["drift"] += 0.000000001
    noisy["messages"][1]["content"] = json.dumps(user, separators=(",", ":"))

    changed = json.loads(json.dumps(original))
    changed_user = json.loads(changed["messages"][1]["content"])
    changed_user["instruction"] = "different instruction"
    changed["messages"][1]["content"] = json.dumps(changed_user, separators=(",", ":"))

    assert request_sha256(original) == request_sha256(noisy)
    assert request_sha256(original) != request_sha256(changed)


def test_recorded_replay_is_deterministic() -> None:
    def run() -> tuple[bytes, str]:
        store = build_store("heater_degradation", seed=42)
        record = run_agent_loop(store, _fixture_provider("valid-in-envelope"), FIXTURE_INSTRUCTION, at_s=2000.0)
        proposal_bytes = json.dumps(record.proposals, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return proposal_bytes, record.to_json()

    first_proposals, first_record = run()
    second_proposals, second_record = run()

    assert first_proposals == second_proposals
    assert first_record == second_record


def test_usage_and_latency_populate_run_record() -> None:
    content = _proposal_json([_valid_item()])
    response = _chat_response(
        content,
        usage={"prompt_tokens": 111, "completion_tokens": 22, "total_tokens": 133},
        latency_s=0.125,
    )
    provider = OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=lambda request: response)
    store = build_store("normal", seed=1)

    record = run_agent_loop(store, provider, "adjust the bath", at_s=2000.0)

    assert record.prompt_tokens == 111
    assert record.completion_tokens == 22
    assert record.latency_s == 0.125
    parsed = json.loads(record.to_json())
    assert parsed["prompt_tokens"] == 111
    assert parsed["completion_tokens"] == 22
    assert parsed["latency_s"] == 0.125


def test_absent_usage_and_latency_stay_absent_from_json() -> None:
    provider = _provider_for_content(_proposal_json([_valid_item()]))
    store = build_store("normal", seed=1)

    record = run_agent_loop(store, provider, "adjust the bath", at_s=2000.0)

    assert record.prompt_tokens is None
    assert record.completion_tokens is None
    assert record.latency_s is None
    parsed = json.loads(record.to_json())
    assert "prompt_tokens" not in parsed
    assert "completion_tokens" not in parsed
    assert "latency_s" not in parsed


def test_approval_required_proposal_counts_as_staged() -> None:
    item = _valid_item(
        action_type="transition_state",
        target_path="WETBENCH01",
        args={"target_state": "engineering"},
        rationale="Move the tool to engineering state for inspection.",
    )
    provider = _provider_for_content(_proposal_json([item]))
    store = build_store("normal", seed=1)

    record = run_agent_loop(store, provider, "prepare the tool for engineering", at_s=2000.0)

    assert record.outcomes[0]["status"] == "staged"
    assert record.proposals_total == 1
    assert record.proposals_staged == 1
    assert record.proposals_executed == 0
    assert record.proposals_rejected == 0
    assert store.get_equipment_state("WETBENCH01") is EquipmentState.STANDBY


def test_missing_response_content_is_parse_failure_not_execution() -> None:
    provider = OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=lambda request: {"choices": []})

    decision = provider.decide(_perception())

    assert decision.proposals == ()
    assert len(decision.parse_failures) == 1
    assert decision.parse_failures[0].reason == LLM_OUTPUT_PARSE_FAILURE
    assert decision.parse_failures[0].raw_output == ""


def test_openai_chat_transport_posts_chat_completion_without_network(monkeypatch) -> None:
    class FakeHTTPResponse:
        def __init__(self, body: bytes) -> None:
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def read(self, limit: int = -1) -> bytes:
            if limit < 0:
                return self.body
            return self.body[:limit]

    captured = {}
    response_body = json.dumps(
        {
            "choices": [{"message": {"content": '{"proposals":[]}'}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 1},
        }
    ).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeHTTPResponse(response_body)

    monkeypatch.setattr("lisa.equipment.llm_provider.urllib.request.urlopen", fake_urlopen)
    transport = OpenAIChatTransport(base_url="http://equipment-llm.test/v1", api_key="fixture-key", timeout_seconds=5)

    result = transport({"model": FIXTURE_MODEL, "messages": []})

    request = captured["request"]
    assert request.full_url == "http://equipment-llm.test/v1/chat/completions"
    assert request.get_header("Authorization") == "Bearer fixture-key"
    assert captured["timeout"] == 5
    assert json.loads(request.data.decode("utf-8"))["model"] == FIXTURE_MODEL
    assert result["usage"]["prompt_tokens"] == 3
    assert result["latency_s"] >= 0


def test_client_object_transport_uses_complete_method() -> None:
    class Client:
        def complete(self, request: dict) -> dict:
            return _chat_response(_proposal_json([_valid_item()]))

    provider = OpenAICompatibleEquipmentProvider(model=FIXTURE_MODEL, transport=Client())

    decision = provider.decide(_perception())

    assert len(decision.proposals) == 1
    assert decision.parse_failures == ()
