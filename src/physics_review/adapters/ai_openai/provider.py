import hashlib
import json
from collections.abc import Callable
from typing import Any

from physics_review.contracts.formalization import FormalizationCandidateSet, FormalizationRequest
from physics_review.contracts.review import Candidate, CandidateRequest
from physics_review.domain.candidates import CandidateValidationRules


class OpenAICompatibleCandidateProvider:
    def __init__(
        self,
        client: Any,
        *,
        provider_name: str,
        model: str,
        adapter_version: str = "0.1.0",
        response_ref_writer: Callable[[str], str] | None = None,
    ) -> None:
        if not provider_name.strip():
            raise ValueError("provider_name must not be blank")
        self._client = client
        self._provider_name = provider_name
        self._model = model
        self._adapter_version = adapter_version
        self._response_ref_writer = response_ref_writer

    @property
    def enabled(self) -> bool:
        return True

    def propose(self, request: CandidateRequest) -> list[Candidate]:
        prompt = self._build_prompt(request)
        response = self._request(prompt)
        raw_response = self._extract_text(response)
        response_ref = self._response_ref(response, raw_response)
        candidates = self._parse_candidates(raw_response)
        enriched = [
            candidate.model_copy(
                update={
                    "provider_name": self._provider_name,
                    "model_name": self._model,
                    "prompt_version": request.prompt_version,
                    "raw_response_ref": response_ref,
                    "status": "candidate",
                }
            )
            for candidate in candidates
        ]
        return CandidateValidationRules().validate(request, enriched)

    def _request(self, prompt: str) -> Any:
        chat = getattr(self._client, "chat", None)
        completions = getattr(chat, "completions", None)
        if completions is not None and hasattr(completions, "create"):
            return completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )
        responses = getattr(self._client, "responses", None)
        if responses is not None and hasattr(responses, "create"):
            return responses.create(
                model=self._model,
                instructions=self._system_prompt(),
                input=prompt,
                text={"format": {"type": "json_object"}},
            )
        raise TypeError("injected OpenAI client has neither chat.completions nor responses")

    @staticmethod
    def _system_prompt() -> str:
        return (
            "Return only strict JSON with exactly one top-level key named candidates. "
            "Each candidate must use the supplied object IDs and source spans. "
            "Do not rewrite, correct, or restate any source formula. "
            "Do not claim that anything is verified or proved."
        )

    @classmethod
    def _build_prompt(cls, request: CandidateRequest) -> str:
        allowed_kinds = [item.value for item in request.requested_kinds]
        payload = {
            "document_id": request.document_id,
            "prompt_version": request.prompt_version,
            "requested_kinds": allowed_kinds,
            "source_excerpts": [item.model_dump(mode="json") for item in request.excerpts],
            "formula_registry": [
                {
                    "id": item.id,
                    "document_id": item.document_id,
                    "latex_raw": item.latex_raw,
                }
                for item in request.formula_records
            ],
            "known_conditions": [item.model_dump(mode="json") for item in request.known_conditions],
            "known_object_ids": request.known_object_ids,
            "output_schema": {
                "candidates": [
                    {
                        "id": "CANDIDATE-ID",
                        "kind": "condition|dependency|structure|ambiguity|missing-effect",
                        "source_spans": ["an exact span object from a supplied excerpt"],
                        "referenced_object_ids": ["known object ID"],
                        "statement": "an unverified review candidate",
                        "formal_options": ["optional formal alternative"],
                        "affected_object_ids": ["known object ID"],
                        "confidence_note": "optional note",
                        "status": "candidate",
                    }
                ]
            },
        }
        return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _extract_text(response: Any) -> str:
        output_text = getattr(response, "output_text", None)
        if isinstance(output_text, str) and output_text:
            return output_text
        choices = getattr(response, "choices", None)
        if not choices:
            raise ValueError("AI_EMPTY_RESPONSE: no response content was returned")
        message = getattr(choices[0], "message", None)
        content = getattr(message, "content", None)
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                text = getattr(item, "text", None)
                if text is None and isinstance(item, dict):
                    text = item.get("text")
                if not isinstance(text, str):
                    raise ValueError("AI_INVALID_CONTENT: response content is not text")
                parts.append(text)
            return "".join(parts)
        raise ValueError("AI_EMPTY_RESPONSE: response content is not text")

    def _response_ref(self, response: Any, raw_response: str) -> str:
        if self._response_ref_writer is not None:
            return self._response_ref_writer(raw_response)
        response_id = getattr(response, "id", None)
        if isinstance(response_id, str) and response_id:
            return f"{self._provider_name}-response:{response_id}"
        digest = hashlib.sha256(raw_response.encode("utf-8")).hexdigest()
        return f"sha256:{digest}"

    @staticmethod
    def _parse_candidates(raw_response: str) -> list[Candidate]:
        try:
            payload = json.loads(raw_response)
        except json.JSONDecodeError as exc:
            raise ValueError(f"AI_INVALID_JSON: {exc.msg}") from exc
        if not isinstance(payload, dict) or set(payload) != {"candidates"}:
            raise ValueError("AI_INVALID_SCHEMA: top-level JSON must contain only candidates")
        raw_candidates = payload["candidates"]
        if not isinstance(raw_candidates, list):
            raise ValueError("AI_INVALID_SCHEMA: candidates must be a list")
        allowed_fields = {
            "id",
            "kind",
            "source_spans",
            "referenced_object_ids",
            "statement",
            "formal_options",
            "affected_object_ids",
            "confidence_note",
            "status",
        }
        parsed: list[Candidate] = []
        for index, raw_candidate in enumerate(raw_candidates):
            if not isinstance(raw_candidate, dict):
                raise ValueError(f"AI_INVALID_SCHEMA: candidate {index} must be an object")
            unknown = set(raw_candidate) - allowed_fields
            if unknown:
                raise ValueError(
                    f"AI_INVALID_SCHEMA: candidate {index} has unknown fields: {', '.join(sorted(unknown))}"
                )
            status = raw_candidate.get("status", "candidate")
            if status != "candidate":
                raise ValueError(f"AI_CLAIMS_VERIFICATION: candidate {index} has status {status!r}")
            try:
                parsed.append(Candidate.model_validate({**raw_candidate, "status": "candidate"}))
            except ValueError as exc:
                raise ValueError(f"AI_INVALID_CANDIDATE: candidate {index}: {exc}") from exc
        if len({candidate.id for candidate in parsed}) != len(parsed):
            raise ValueError("AI_DUPLICATE_CANDIDATE_ID")
        return parsed


class OpenAICandidateProvider(OpenAICompatibleCandidateProvider):
    """OpenAI-specific convenience adapter for the OpenAI-compatible protocol."""

    def __init__(
        self,
        client: Any,
        *,
        model: str,
        adapter_version: str = "0.1.0",
        response_ref_writer: Callable[[str], str] | None = None,
    ) -> None:
        super().__init__(
            client,
            provider_name="openai",
            model=model,
            adapter_version=adapter_version,
            response_ref_writer=response_ref_writer,
        )


class DeepSeekCandidateProvider(OpenAICompatibleCandidateProvider):
    def __init__(
        self,
        client: Any,
        *,
        model: str = "deepseek-v4-flash",
        adapter_version: str = "0.1.0",
        response_ref_writer: Callable[[str], str] | None = None,
    ) -> None:
        super().__init__(
            client,
            provider_name="deepseek",
            model=model,
            adapter_version=adapter_version,
            response_ref_writer=response_ref_writer,
        )


class OpenAICompatibleFormalizationProvider:
    def __init__(
        self,
        client: Any,
        *,
        provider_name: str,
        model: str,
        response_ref_writer: Callable[[str], str] | None = None,
    ) -> None:
        self._client = client
        self._provider_name = provider_name
        self._model = model
        self._response_ref_writer = response_ref_writer

    @property
    def enabled(self) -> bool:
        return True

    def propose(self, request: FormalizationRequest) -> FormalizationCandidateSet:
        response = self._request(self._build_prompt(request))
        raw = OpenAICompatibleCandidateProvider._extract_text(response)
        response_ref = self._response_ref(response, raw)
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"AI_INVALID_JSON: {exc.msg}") from exc
        if not isinstance(payload, dict):
            raise ValueError("AI_INVALID_SCHEMA: formalization response must be an object")
        if set(payload) == {"formalization"}:
            payload = payload["formalization"]
        if not isinstance(payload, dict):
            raise ValueError("AI_INVALID_SCHEMA: formalization must be an object")
        ir_version = payload.get("ir_version")
        if ir_version is None:
            raise ValueError("AI_IR_VERSION_REQUIRED path=$.ir_version")
        if ir_version not in {"math-ir-v2", "logic-ir-v1"}:
            raise ValueError(f"AI_UNSUPPORTED_IR_VERSION path=$.ir_version: {ir_version}")
        if ir_version != request.ir_version:
            raise ValueError(
                f"AI_IR_VERSION_MISMATCH path=$.ir_version: expected {request.ir_version}"
            )
        if ir_version == "math-ir-v2":
            self._validate_math_ir_v2_payload(payload)
        if any(
            key in payload
            for key in {
                "latex_raw",
                "formula_text",
                "formula_sha256",
                "proof_status",
                "human_decision",
                "annotations",
            }
        ):
            raise ValueError("AI_FORBIDDEN_PROGRAM_FIELDS")
        enriched = {
            **payload,
            "document_id": request.document_id,
            "source_index_version": request.source_index_version,
            "prompt_version": request.prompt_version,
            "provider": self._provider_name,
            "model": self._model,
            "raw_response_ref": response_ref,
        }
        try:
            return FormalizationCandidateSet.model_validate(enriched)
        except ValueError as exc:
            raise ValueError(f"AI_INVALID_FORMALIZATION: {exc}") from exc

    @staticmethod
    def _validate_math_ir_v2_payload(payload: dict[str, Any]) -> None:
        required = {
            "ir_version",
            "logic_blocks",
            "symbol_interpretations",
            "math_expressions",
            "conditions",
            "formal_propositions",
            "diagnostics",
        }
        for field in sorted(required - set(payload)):
            raise ValueError(f"AI_MATH_IR_FIELD_REQUIRED path=$.{field}")

        def walk(value: Any, path: str) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    key_path = f"{path}.{key}"
                    if key.lower() in {
                        "lean",
                        "lean_source",
                        "lean_code",
                        "proof_text",
                        "arbitrary_lean",
                    }:
                        raise ValueError(f"AI_FORBIDDEN_LEAN_SOURCE path={key_path}")
                    walk(child, key_path)
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    walk(child, f"{path}[{index}]")

        walk(payload, "$")
        for index, item in enumerate(payload["symbol_interpretations"]):
            if not isinstance(item, dict) or item.get("type_ir") is None:
                raise ValueError(
                    f"AI_MATH_IR_FIELD_REQUIRED path=$.symbol_interpretations[{index}].type_ir"
                )
            if item.get("dimension_ir") is None:
                raise ValueError(
                    f"AI_MATH_IR_FIELD_REQUIRED path=$.symbol_interpretations[{index}].dimension_ir"
                )
        for field in ("math_expressions", "conditions", "formal_propositions"):
            values = payload[field]
            if not isinstance(values, list):
                raise ValueError(f"AI_INVALID_SCHEMA path=$.{field}: expected array")
        for index, item in enumerate(payload["math_expressions"]):
            if not isinstance(item, dict) or not isinstance(item.get("math_ir"), dict):
                raise ValueError(
                    f"AI_MATH_IR_STRUCTURED_REQUIRED path=$.math_expressions[{index}].math_ir"
                )
        for index, item in enumerate(payload["conditions"]):
            if not isinstance(item, dict) or not isinstance(item.get("predicate_ir"), dict):
                raise ValueError(
                    f"AI_MATH_IR_STRUCTURED_REQUIRED path=$.conditions[{index}].predicate_ir"
                )
        for index, item in enumerate(payload["formal_propositions"]):
            if not isinstance(item, dict) or not isinstance(item.get("formal_ir"), dict):
                raise ValueError(
                    f"AI_MATH_IR_STRUCTURED_REQUIRED path=$.formal_propositions[{index}].formal_ir"
                )

    def _request(self, prompt: str) -> Any:
        chat = getattr(self._client, "chat", None)
        completions = getattr(chat, "completions", None)
        if completions is not None and hasattr(completions, "create"):
            return completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )
        responses = getattr(self._client, "responses", None)
        if responses is not None and hasattr(responses, "create"):
            return responses.create(
                model=self._model,
                instructions=self._system_prompt(),
                input=prompt,
                text={"format": {"type": "json_object"}},
            )
        raise TypeError("injected OpenAI client has neither chat.completions nor responses")

    @staticmethod
    def _system_prompt() -> str:
        return (
            "Return one JSON formalization candidate set with ir_version explicitly set to the "
            "version requested by the server. New requests use math-ir-v2. The required "
            "top-level fields are ir_version, logic_blocks, "
            "symbol_interpretations, math_expressions, conditions, formal_propositions, and "
            "diagnostics. Put every mathematical item in the structured math-ir-v2 nodes; do not "
            "use prose as a substitute for math_ir, type_ir, dimension_ir, predicate_ir, or "
            "formal_ir. Use only source_object_id/source_object_ids and formula_id/formula-id "
            "references supplied by the server. Never emit arbitrary Lean source, tactics, "
            "sorry, admit, axiom, proof status, or human decisions, and never claim proved. "
            "Unknown symbols, nodes, fields, or references must be rejected by validation. "
            "logic-ir-v1 is accepted only when explicitly selected; it is never a default and "
            "math-ir-v2 failure must not be converted to a logic-ir-v1 proposition skeleton. "
            "When retry feedback is supplied, preserve each stable error code and IR path."
        )

    @staticmethod
    def _build_prompt(request: FormalizationRequest) -> str:
        return json.dumps(
            {
                "document_id": request.document_id,
                "source_index_version": request.source_index_version,
                "prompt_version": request.prompt_version,
                "ir_version": request.ir_version,
                "normalized_text": request.normalized_text,
                "source_objects": request.source_objects,
                "formula_registry": request.formula_registry,
                "requested_logic_kinds": [item.value for item in request.requested_logic_kinds],
                "diagnostic_feedback": request.diagnostic_feedback,
                "output_schema": {
                    "candidate_set_id": "CSET-ID",
                    "ir_version": request.ir_version,
                    "logic_blocks": [],
                    "symbol_interpretations": [],
                    "math_expressions": [],
                    "conditions": [],
                    "formal_propositions": [],
                    "diagnostics": [],
                },
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )

    def _response_ref(self, response: Any, raw: str) -> str:
        if self._response_ref_writer is not None:
            return self._response_ref_writer(raw)
        response_id = getattr(response, "id", None)
        if isinstance(response_id, str) and response_id:
            return f"{self._provider_name}-response:{response_id}"
        return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


class DeepSeekFormalizationProvider(OpenAICompatibleFormalizationProvider):
    def __init__(
        self,
        client: Any,
        *,
        model: str = "deepseek-v4-flash",
        response_ref_writer: Callable[[str], str] | None = None,
    ) -> None:
        super().__init__(
            client,
            provider_name="deepseek",
            model=model,
            response_ref_writer=response_ref_writer,
        )
