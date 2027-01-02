"""Protótipo do Barramento — camada de aplicação (Kodama).

Modelos Pydantic v2 do envelope/body/result, alinhados ao veredito
SCI v0.2 do TAMAKOSHI (2026-12-26): canonicalização com NFC, floats
restritos e datetime UTC fixo; 15 códigos canônicos de rejeição;
assinatura sobre cabeçalho + payload_hash com separador de domínio
(verificação Ed25519 depende do registro de chaves da camada TLS).
Sem transporte de baixo nível: só contrato, serialização e gates locais.
"""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from datetime import UTC, datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentId(StrEnum):
    NAGOYA = "nagoya"
    TAMAKOSHI = "tamakoshi"
    KYOTO = "kyoto"
    KODAMA = "kodama"


class MessageType(StrEnum):
    TASK = "task"
    RESULT = "result"
    ACK = "ack"
    REJECT = "reject"
    STATUS = "status"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class ErrorCode(StrEnum):
    """Vocabulário canônico SCI v0.2 (15 códigos, veredito TAMAKOSHI 2026-12-26).

    Aposenta os 10 da v0.1: DUPLICATE vira retorno do resultado anterior
    (ou IDEMPOTENCY_CONFLICT) e BLOCKED_EXTERNAL vira status blocked
    com dono/gatilho, não código de rejeição.
    """

    SCHEMA_INVALID = "SCHEMA_INVALID"
    AUTH_UNKNOWN_SENDER = "AUTH_UNKNOWN_SENDER"
    AUTH_BAD_SIGNATURE = "AUTH_BAD_SIGNATURE"
    AUTH_KEY_REVOKED = "AUTH_KEY_REVOKED"
    AUTH_REPLAY = "AUTH_REPLAY"
    INTEGRITY_HASH_MISMATCH = "INTEGRITY_HASH_MISMATCH"
    POLICY_SCOPE_DENIED = "POLICY_SCOPE_DENIED"
    POLICY_SECRET_DETECTED = "POLICY_SECRET_DETECTED"
    GATE_HUMAN_REQUIRED = "GATE_HUMAN_REQUIRED"
    LOOP_HOP_LIMIT = "LOOP_HOP_LIMIT"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    RATE_LIMITED = "RATE_LIMITED"
    DEADLINE_EXPIRED = "DEADLINE_EXPIRED"
    HANDLER_TIMEOUT = "HANDLER_TIMEOUT"


class RetryPolicy(StrEnum):
    """Conduta de retry por código (tabela SCI v0.2, TAMAKOSHI 2026-12-26)."""

    NEVER = "never"
    CORRECT_AND_RESEND_NEW = "correct_and_resend_new"
    QUARANTINE_AND_ALERT = "quarantine_and_alert"
    AFTER_HUMAN_GATE = "after_human_gate"
    AFTER_COOLDOWN_BACKOFF = "after_cooldown_backoff"
    AFTER_BUDGET_RESET_OR_HUMAN = "after_budget_reset_or_human"
    TRANSIENT_LIMITED = "transient_limited"


_RETRY_POLICIES: dict[ErrorCode, RetryPolicy] = {
    ErrorCode.SCHEMA_INVALID: RetryPolicy.CORRECT_AND_RESEND_NEW,
    ErrorCode.AUTH_UNKNOWN_SENDER: RetryPolicy.NEVER,
    ErrorCode.AUTH_BAD_SIGNATURE: RetryPolicy.NEVER,
    ErrorCode.AUTH_KEY_REVOKED: RetryPolicy.NEVER,
    ErrorCode.AUTH_REPLAY: RetryPolicy.NEVER,
    ErrorCode.INTEGRITY_HASH_MISMATCH: RetryPolicy.NEVER,
    ErrorCode.POLICY_SCOPE_DENIED: RetryPolicy.NEVER,
    ErrorCode.POLICY_SECRET_DETECTED: RetryPolicy.QUARANTINE_AND_ALERT,
    ErrorCode.GATE_HUMAN_REQUIRED: RetryPolicy.AFTER_HUMAN_GATE,
    ErrorCode.LOOP_HOP_LIMIT: RetryPolicy.NEVER,
    ErrorCode.IDEMPOTENCY_CONFLICT: RetryPolicy.NEVER,
    ErrorCode.BUDGET_EXCEEDED: RetryPolicy.AFTER_BUDGET_RESET_OR_HUMAN,
    ErrorCode.RATE_LIMITED: RetryPolicy.AFTER_COOLDOWN_BACKOFF,
    ErrorCode.DEADLINE_EXPIRED: RetryPolicy.NEVER,
    ErrorCode.HANDLER_TIMEOUT: RetryPolicy.TRANSIENT_LIMITED,
}


def retry_policy(code: ErrorCode) -> RetryPolicy:
    """Política de retry do código; tabela fechada sobre os 15 canônicos."""
    return _RETRY_POLICIES[code]


class ResultStatus(StrEnum):
    DONE = "done"
    PARTIAL = "partial"
    BLOCKED = "blocked"
    REJECTED = "rejected"


_STRICT = ConfigDict(extra="forbid", frozen=True)


class Headers(BaseModel):
    """Cabeçalhos tipados e fechados — nada de dict livre na fronteira."""

    model_config = _STRICT
    capability: str = Field(min_length=1)
    scope: str = Field(min_length=1)


class TextPart(BaseModel):
    model_config = _STRICT
    kind: Literal["text"] = "text"
    text: str


class CodePart(BaseModel):
    model_config = _STRICT
    kind: Literal["code"] = "code"
    runtime: str
    code: str
    reproducible: bool = True


class MediaPart(BaseModel):
    model_config = _STRICT
    kind: Literal["media"] = "media"
    media_type: str
    alt_text: str = Field(min_length=1)  # obrigatório (Kyoto)


class FileRefPart(BaseModel):
    model_config = _STRICT
    kind: Literal["file_ref"] = "file_ref"
    uri: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)


Part = Annotated[TextPart | CodePart | MediaPart | FileRefPart, Field(discriminator="kind")]


class Acceptance(BaseModel):
    model_config = _STRICT
    owner: str = Field(min_length=1)  # dono do lado solicitante (gate humano)
    criteria: list[str] = Field(min_length=1)
    evidence_refs: list[str] = Field(default_factory=list)


class Body(BaseModel):
    model_config = _STRICT
    kind: Literal["task", "artifact", "evidence", "instruction", "status"]
    objective: str = Field(min_length=1)
    next_owner: AgentId
    next_step: str = Field(min_length=1)
    acceptance: Acceptance
    parts: list[Part] = Field(default_factory=list)


class Envelope(BaseModel):
    model_config = _STRICT

    envelope_version: Literal["1.0"] = "1.0"
    schema_version: Literal["1.0"] = "1.0"
    message_id: UUID
    delivery_id: UUID
    correlation_id: UUID
    causation_id: UUID | None = None
    catalog_version: str = "1"
    resolved_agent: AgentId
    from_agent: AgentId = Field(alias="from")
    to_agent: AgentId = Field(alias="to")
    reply_to: AgentId
    type: MessageType
    priority: Priority = Priority.NORMAL
    created_at: datetime
    deadline_at: datetime | None = None
    hop_count: int = Field(default=0, ge=0)
    ttl_hops: int = Field(default=8, gt=0)
    attempt: int = Field(default=1, ge=1)
    idempotency_key: str = Field(min_length=1)
    payload_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    key_id: str = Field(min_length=1)  # obrigatório na v0.2 (assinatura)
    signature: str = Field(min_length=1)
    nonce: str = Field(min_length=1)
    headers: Headers
    body: Body

    @model_validator(mode="after")
    def _hop_within_ttl(self) -> Envelope:
        if self.hop_count > self.ttl_hops:
            raise ValueError("hop_count acima de ttl_hops (LOOP_HOP_LIMIT)")
        return self


class Result(BaseModel):
    model_config = _STRICT
    status: ResultStatus
    summary: str = Field(min_length=1)
    evidence_refs: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    next_owner: AgentId
    next_step: str = Field(min_length=1)

    @model_validator(mode="after")
    def _done_requires_evidence(self) -> Result:
        # Sem evidência, teto partial (Kyoto/TAMAKOSHI).
        if self.status is ResultStatus.DONE and not self.evidence_refs:
            raise ValueError("status=done exige evidence_refs não vazio")
        return self


class CanonicalizationError(ValueError):
    """Entrada fora da forma canônica v0.2 (equivale a SCHEMA_INVALID)."""

    code = ErrorCode.SCHEMA_INVALID


def _normalize(data: object) -> object:
    """Normaliza recursivamente para a forma canônica SCI v0.2.

    NFC em chaves e valores (colisão de chaves pós-NFC é SCHEMA_INVALID),
    floats restritos (sem NaN/Infinito; -0.0 vira 0.0; decimal/money
    deve viajar como string) e datetime em UTC com formato fixo e Z.
    """
    if isinstance(data, str):
        return unicodedata.normalize("NFC", data)
    if isinstance(data, bool) or data is None or isinstance(data, int):
        return data
    if isinstance(data, float):
        if not math.isfinite(data):
            raise CanonicalizationError("float não finito fora da forma canônica")
        return 0.0 if data == 0 else data
    if isinstance(data, datetime):
        if data.tzinfo is None:
            raise CanonicalizationError("datetime sem timezone fora da forma canônica")
        return data.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(data, dict):
        normalized: dict[str, object] = {}
        for key, value in data.items():
            nfc_key = unicodedata.normalize("NFC", str(key))
            if nfc_key in normalized:
                raise CanonicalizationError(f"colisão de chaves após NFC: {nfc_key!r}")
            normalized[nfc_key] = _normalize(value)
        return normalized
    if isinstance(data, (list, tuple)):
        return [_normalize(item) for item in data]
    raise CanonicalizationError(f"tipo fora da forma canônica: {type(data).__name__}")


def canonical_json(data: object) -> bytes:
    """JSON canônico v0.2: normalizado, chaves ordenadas, UTF-8."""
    return json.dumps(
        _normalize(data), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode()


def payload_hash(body: Body) -> str:
    """SHA-256 sobre o JSON canônico do body validado (defaults explícitos)."""
    digest = hashlib.sha256(canonical_json(body.model_dump(mode="json", by_alias=True)))
    return f"sha256:{digest.hexdigest()}"


def verify_integrity(envelope: Envelope) -> bool:
    return envelope.payload_hash == payload_hash(envelope.body)


SIGNATURE_DOMAIN = b"rede-muse-sci-v1"


def signature_input(envelope: Envelope) -> bytes:
    """Bytes que a assinatura cobre na v0.2.

    Envelope canônico sem ``signature`` e sem ``body`` (inclui
    ``payload_hash``, ``key_id`` e campos de roteamento), prefixado
    pelo separador de domínio. A verificação Ed25519 em si depende
    do registro de chaves da camada TLS; aqui só a forma assinável.
    """
    data = envelope.model_dump(mode="json", by_alias=True)
    data.pop("signature")
    data.pop("body")
    return SIGNATURE_DOMAIN + b"\n" + canonical_json(data)
