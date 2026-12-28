"""OpenAI-compatible LLM adapter for the equipment-operations agent.

The adapter returns an immutable ProviderDecision rather than exposing parse
failures through mutable side channel state. One decision object carries every
fact produced at the provider boundary: well-formed proposals, parse
rejections, and optional telemetry. run_agent_loop can therefore merge the
evidence without knowing anything about chat completions, JSON prompts, or
LLM vendors.

Network access is optional and explicit. Tests and offline regression use
RecordedTransport; live-endpoint callers either inject their own transport
or configure OpenAIChatTransport with a base URL and optional API key.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..errors import ProviderError
from .actions import ActionProposal
from .agent import PerceptionPacket, ProposalParseFailure, ProviderDecision

LLM_OUTPUT_PARSE_FAILURE = "llm_output_parse_failure"
_MAX_RESPONSE_BYTES = 4 * 1024 * 1024
_PROPOSAL_KEYS = {"action_type", "target_path", "args", "rationale"}

Transport = Callable[[dict[str, Any]], Mapping[str, Any]]


def _canonical_json_value(value: Any) -> Any:
    if isinstance(value, float):
        rounded = round(value, 6)
        return 0.0 if rounded == 0 else rounded
    if isinstance(value, Mapping):
        return {key: _canonical_json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical_json_value(item) for item in value]
    return value


def _canonical_request_value(request: Mapping[str, Any]) -> Any:
    canonical = _canonical_json_value(request)
    messages = canonical.get("messages") if isinstance(canonical, dict) else None
    if not isinstance(messages, list):
        return canonical
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if not isinstance(content, str) or not content.startswith(("{", "[")):
            continue
        try:
            decoded_content = json.loads(content)
        except json.JSONDecodeError:
            continue
        message["content"] = json.dumps(
            _canonical_json_value(decoded_content),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    return canonical


def request_sha256(request: Mapping[str, Any]) -> str:
    """Canonical request hash used by offline recorded transports.

    Floats are rounded to six decimal places before hashing, including floats
    inside the JSON-encoded user message. This keeps the replay key stable
    across small platform differences in floating-point library output without
    changing the request sent to the transport.
    """

    canonical = json.dumps(
        _canonical_request_value(request),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class OpenAIChatTransport:
    """Blocking stdlib transport for an OpenAI-compatible chat endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be a non-empty absolute http(s) URL")
        self.base_url = base_url.strip().rstrip("/")
        parsed = urllib.parse.urlparse(self.base_url)
        if parsed.username or parsed.password:
            raise ValueError("base_url must not contain embedded credentials")
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be an absolute http(s) URL")
        if not 0 < timeout_seconds <= 120:
            raise ValueError("timeout_seconds must be in the interval (0, 120]")
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.extra_headers = dict(extra_headers or {})

    def _endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return self.base_url + "/chat/completions"

    def __call__(self, request: dict[str, Any]) -> Mapping[str, Any]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            **self.extra_headers,
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = json.dumps(request, ensure_ascii=False).encode("utf-8")
        http_request = urllib.request.Request(
            self._endpoint(), data=body, headers=headers, method="POST"
        )

        started = time.monotonic()
        try:
            with urllib.request.urlopen(
                http_request, timeout=self.timeout_seconds
            ) as response:
                response_body = response.read(_MAX_RESPONSE_BYTES + 1)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProviderError(
                f"equipment LLM request failed without usable response: {exc}"
            ) from exc
        latency_s = time.monotonic() - started

        if len(response_body) > _MAX_RESPONSE_BYTES:
            raise ProviderError(
                "equipment LLM response exceeded the 4 MiB response limit"
            )
        try:
            decoded = json.loads(response_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError(
                "equipment LLM endpoint returned a non-JSON response"
            ) from exc
        if not isinstance(decoded, dict):
            raise ProviderError(
                "equipment LLM endpoint returned a JSON value other than an object"
            )

        result = dict(decoded)
        result.setdefault("latency_s", latency_s)
        return result


class RecordedTransport:
    """Offline transport that replays responses by canonical request hash."""

    def __init__(self, recordings: Mapping[str, Mapping[str, Any]]) -> None:
        self._recordings = {
            key: copy.deepcopy(value) for key, value in recordings.items()
        }

    @classmethod
    def from_files(cls, paths: Iterable[str | Path]) -> RecordedTransport:
        recordings: dict[str, Mapping[str, Any]] = {}
        for raw_path in paths:
            path = Path(raw_path)
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise TypeError(
                    f"recorded transport fixture {path} must contain a JSON object"
                )
            key = data.get("request_sha256")
            response = data.get("response")
            if (
                not isinstance(key, str)
                or len(key) != 64
                or any(c not in "0123456789abcdef" for c in key)
            ):
                raise ValueError(
                    f"recorded transport fixture {path} has an invalid request_sha256"
                )
            if not isinstance(response, dict):
                raise TypeError(
                    f"recorded transport fixture {path} must contain a response object"
                )
            if key in recordings:
                raise ValueError(f"duplicate recorded response for request hash {key}")
            recordings[key] = response
        return cls(recordings)

    def __call__(self, request: dict[str, Any]) -> Mapping[str, Any]:
        key = request_sha256(request)
        try:
            return copy.deepcopy(self._recordings[key])
        except KeyError as exc:
            raise KeyError(f"no recorded response for request hash {key}") from exc


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"non-standard JSON constant {value}")


def _parse_failure(
    detail: str,
    raw_output: str,
    item: object | None = None,
) -> ProposalParseFailure:
    action_type = None
    target_path = None
    if isinstance(item, dict):
        if isinstance(item.get("action_type"), str):
            action_type = item["action_type"]
        if isinstance(item.get("target_path"), str):
            target_path = item["target_path"]
    return ProposalParseFailure(
        reason=LLM_OUTPUT_PARSE_FAILURE,
        detail=detail,
        raw_output=raw_output,
        action_type=action_type,
        target_path=target_path,
    )


def parse_action_proposals(
    text: str,
) -> tuple[tuple[ActionProposal, ...], tuple[ProposalParseFailure, ...]]:
    """Parse the strict proposal JSON contract at the provider boundary.

    Valid list items become ActionProposal objects. Invalid list items become
    item-level parse failures, while valid sibling items still reach registry
    validation. Top-level contract failures invalidate the whole response.
    """

    if not isinstance(text, str):
        raise TypeError("LLM output text must be a string")
    try:
        decoded = json.loads(text, parse_constant=_reject_json_constant)
    except (ValueError, RecursionError) as exc:
        return (), (_parse_failure(f"invalid JSON: {exc}", text),)

    if not isinstance(decoded, dict):
        return (), (_parse_failure("top-level output must be a JSON object", text),)
    if "proposals" not in decoded:
        return (), (
            _parse_failure("top-level object must contain the proposals field", text),
        )
    if len(decoded) != 1:
        return (), (
            _parse_failure(
                "top-level object must contain only the proposals field", text
            ),
        )
    items = decoded["proposals"]
    if not isinstance(items, list):
        return (), (_parse_failure("proposals must be a list", text),)

    proposals: list[ActionProposal] = []
    failures: list[ProposalParseFailure] = []
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            failures.append(
                _parse_failure(f"proposal {index} must be an object", text, item)
            )
            continue
        if set(item) != _PROPOSAL_KEYS:
            failures.append(
                _parse_failure(
                    f"proposal {index} keys must be exactly action_type, target_path, args, rationale",
                    text,
                    item,
                )
            )
            continue
        action_type = item["action_type"]
        target_path = item["target_path"]
        args = item["args"]
        rationale = item["rationale"]
        if not isinstance(action_type, str) or not action_type.strip():
            failures.append(
                _parse_failure(
                    f"proposal {index} action_type must be a non-empty string",
                    text,
                    item,
                )
            )
            continue
        if not isinstance(target_path, str) or not target_path.strip():
            failures.append(
                _parse_failure(
                    f"proposal {index} target_path must be a non-empty string",
                    text,
                    item,
                )
            )
            continue
        if not isinstance(args, dict):
            failures.append(
                _parse_failure(f"proposal {index} args must be an object", text, item)
            )
            continue
        if not isinstance(rationale, str) or not rationale.strip():
            failures.append(
                _parse_failure(
                    f"proposal {index} rationale must be a non-empty string", text, item
                )
            )
            continue
        proposals.append(
            ActionProposal(
                action_type=action_type,
                target_path=target_path,
                args=args,
                rationale=rationale,
            )
        )
    return tuple(proposals), tuple(failures)


def _system_prompt(available_actions: list[dict]) -> str:
    actions_json = json.dumps(
        available_actions, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return (
        "You are an equipment-operations assistant for semiconductor manufacturing equipment.\n"
        "You propose equipment actions; independent validation executes, rejects, or stages them.\n"
        "The available action types, required arguments, and approval classes are: "
        + actions_json
        + "\n"
        "Use only these action types and target paths present in the perception packet. "
        "Do not invent equipment, parameters, alarms, or states. "
        "Actions marked approval_required are staged for human review.\n"
        "Return exactly one JSON object and no other text. The object must have one key, "
        '"proposals", whose value is a list. Each list item must have exactly these keys: '
        '"action_type" as a string, "target_path" as a string, "args" as an object, '
        'and "rationale" as a short non-empty string. '
        'If no action is justified, return {"proposals":[]}.'
    )


def _perception_json(perception: PerceptionPacket) -> str:
    return json.dumps(
        asdict(perception), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def _coerce_transport(transport: object) -> Transport:
    if callable(transport):
        return transport
    complete = getattr(transport, "complete", None)
    if callable(complete):
        return complete
    raise TypeError(
        "transport must be callable or expose a callable complete(request) method"
    )


def _response_content(response: Mapping[str, Any]) -> tuple[str | None, str | None]:
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None, "response did not contain choices[0].message.content"
    if not isinstance(content, str):
        return None, "response content was not a string"
    if not content.strip():
        return None, "response content was empty"
    return content, None


def _usage_tokens(response: Mapping[str, Any], key: str) -> int | None:
    usage = response.get("usage")
    if not isinstance(usage, Mapping):
        return None
    value = usage.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _reported_latency(response: Mapping[str, Any]) -> float | None:
    value = response.get("latency_s")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


class OpenAICompatibleEquipmentProvider:
    """EquipmentAgentProvider backed by an OpenAI-compatible chat endpoint."""

    def __init__(
        self,
        *,
        model: str,
        transport: object | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 30.0,
        extra_headers: Mapping[str, str] | None = None,
    ) -> None:
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        self.model = model.strip()
        if transport is not None and (base_url is not None or api_key is not None):
            raise ValueError(
                "pass either transport or endpoint configuration, not both"
            )
        if transport is None:
            if base_url is None:
                raise ValueError("base_url is required when no transport is supplied")
            transport = OpenAIChatTransport(
                base_url=base_url,
                api_key=api_key,
                timeout_seconds=timeout_seconds,
                extra_headers=extra_headers,
            )
        self._transport = _coerce_transport(transport)

    def _request(self, perception: PerceptionPacket) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": _system_prompt(perception.available_actions),
                },
                {"role": "user", "content": _perception_json(perception)},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }

    def decide(self, perception: PerceptionPacket) -> ProviderDecision:
        response = self._transport(self._request(perception))
        if not isinstance(response, Mapping):
            raise ProviderError(
                "equipment LLM transport returned a non-mapping response"
            )

        content, content_error = _response_content(response)
        if content_error is not None:
            failures = (
                ProposalParseFailure(
                    reason=LLM_OUTPUT_PARSE_FAILURE,
                    detail=content_error,
                    raw_output="",
                ),
            )
            proposals: tuple[ActionProposal, ...] = ()
        else:
            assert content is not None
            proposals, failures = parse_action_proposals(content)

        return ProviderDecision(
            proposals=proposals,
            parse_failures=failures,
            prompt_tokens=_usage_tokens(response, "prompt_tokens"),
            completion_tokens=_usage_tokens(response, "completion_tokens"),
            latency_s=_reported_latency(response),
        )
