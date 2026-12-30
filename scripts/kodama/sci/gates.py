"""Gates locais de entrada do barramento (camada de aplicação).

Implementação de referência para testes: cada rejeição carrega código
canônico SCI v0.2, gate e próximo dono, conforme governança TLS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID

from barramento import AgentId, Envelope, ErrorCode, verify_integrity


@dataclass(frozen=True)
class Rejection:
    code: ErrorCode
    gate: str
    next_owner: AgentId
    correlation_id: UUID


@dataclass
class GateState:
    seen_message_ids: set[UUID] = field(default_factory=set)
    seen_nonces: set[str] = field(default_factory=set)
    # idempotency_key -> payload_hash já aceito (v0.2: mesma chave e
    # mesmo hash retorna o resultado anterior; hash diverso conflita).
    idempotency_hashes: dict[str, str] = field(default_factory=dict)


def check_ingress(
    env: Envelope, state: GateState, *, now: datetime | None = None
) -> Rejection | None:
    """Retorna None se aceito; Rejection com código canônico caso contrário."""
    if env.hop_count >= env.ttl_hops:
        return Rejection(ErrorCode.LOOP_HOP_LIMIT, "G-IN-hop", env.reply_to, env.correlation_id)
    if env.deadline_at is not None and env.deadline_at <= (now or datetime.now(UTC)):
        return Rejection(
            ErrorCode.DEADLINE_EXPIRED, "G-IN-deadline", env.reply_to, env.correlation_id
        )
    # Nonce reusado numa mensagem nova é replay; a mesma mensagem
    # reentregue (mesmo message_id) não é rejeição nova.
    if env.nonce in state.seen_nonces and env.message_id not in state.seen_message_ids:
        return Rejection(ErrorCode.AUTH_REPLAY, "G-IN-replay", env.reply_to, env.correlation_id)
    prior_hash = state.idempotency_hashes.get(env.idempotency_key)
    if prior_hash is not None and prior_hash != env.payload_hash:
        return Rejection(
            ErrorCode.IDEMPOTENCY_CONFLICT, "G-IN-idempotencia", env.reply_to, env.correlation_id
        )
    if not verify_integrity(env):
        return Rejection(
            ErrorCode.INTEGRITY_HASH_MISMATCH,
            "G-IN-integridade",
            env.reply_to,
            env.correlation_id,
        )
    state.seen_message_ids.add(env.message_id)
    state.seen_nonces.add(env.nonce)
    state.idempotency_hashes[env.idempotency_key] = env.payload_hash
    return None
