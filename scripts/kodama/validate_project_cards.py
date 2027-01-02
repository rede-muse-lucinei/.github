#!/usr/bin/env python3
"""Validate governance fields of cards exported from GitHub Projects #2.

Canonical input contract (JSON), expected from Nagoya's API/CLI sync:

    {
      "schema_version": 1,
      "project": {"org": "rede-muse-lucinei", "number": 2},
      "cards": [
        {
          "id": "PVTI_...",
          "title": "Script de validacao da Central",
          "url": "https://github.com/orgs/rede-muse-lucinei/projects/2",
          "status": "Quality Gate (Auditoria)",
          "camada": "Qualidade Python",
          "agente_executor": "Kodama",
          "auditor_obrigatorio": "TAMAKOSHI",
          "prioridade": "P1",
          "evidencia_executavel": "python3 -m unittest ... exit_code=0",
          "previous_status": "Em Execução"
        }
      ]
    }

The parser also accepts a top-level "items" list (gh project item-list style)
and Portuguese display field names ("Status", "Camada/Especialidade",
"Agente Executor", "Auditor Obrigatório", "Prioridade",
"Evidência Executável"), either at card level or nested under "fields".
Unknown extra fields from the export are ignored; known fields with the
wrong type make the whole input malformed (fail-safe, exit 2).

Rules (violations, exit 1):
- STATUS_MISSING / STATUS_INVALID: status must be in the flow
  Backlog | Triagem | Backlog/Triagem -> Pronto para Execução ->
  Em Execução -> Quality Gate (Auditoria) -> Aceite Final (Humano) -> Done.
- CAMADA_MISSING, EXECUTOR_MISSING, AUDITOR_MISSING: required fields filled.
- AUDITOR_EQUALS_EXECUTOR: who produces does not audit.
- PRIORIDADE_MISSING / PRIORIDADE_INVALID: one of P0, P1, P2.
- EVIDENCIA_MISSING: card in Aceite Final (Humano) or Done without
  Evidência Executável.
- EVIDENCIA_NOT_EXECUTABLE: evidence present in those statuses but with no
  URL, command (backticks or a known runner) or exit-code record; a bare
  claim is partial, never done.
- TRANSICAO_DONE_SEM_EVIDENCIA: previous_status shows a move into Done
  without registered evidence.

Warnings (reported, exit stays 0): EVIDENCIA_AUSENTE_QUALITY_GATE.

Output is deterministic (sorted by card, then rule). This validates a
snapshot: it proves field/evidence presence and format, not that the
evidence is true, and it only sees transitions when previous_status is
exported. Stdlib only, Python 3.11+. No network access.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

ALLOWED_STATUSES = (
    "Backlog",
    "Triagem",
    "Backlog/Triagem",
    "Pronto para Execução",
    "Em Execução",
    "Quality Gate (Auditoria)",
    "Aceite Final (Humano)",
    "Done",
)
EVIDENCE_REQUIRED_STATUSES = frozenset({"Aceite Final (Humano)", "Done"})
ALLOWED_PRIORITIES = frozenset({"P0", "P1", "P2"})

# Canonical field -> accepted aliases in the export.
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "id": ("id", "ID"),
    "title": ("title", "Title", "Título", "Titulo"),
    "url": ("url", "URL"),
    "status": ("status", "Status"),
    "camada": ("camada", "Camada/Especialidade", "Camada", "Especialidade"),
    "agente_executor": ("agente_executor", "Agente Executor", "Executor"),
    "auditor_obrigatorio": ("auditor_obrigatorio", "Auditor Obrigatório", "Auditor"),
    "prioridade": ("prioridade", "Prioridade"),
    "evidencia_executavel": (
        "evidencia_executavel",
        "Evidência Executável",
        "Evidencia Executavel",
        "Evidência",
    ),
    "previous_status": ("previous_status", "Status Anterior"),
}

_EVIDENCE_HINTS = re.compile(
    r"https://|`[^`]+`|exit[_ ]?code|pytest|unittest|python3?\s|gh\s|npm\s|cargo\s|go\s+test",
    re.IGNORECASE,
)


class InputError(ValueError):
    """Malformed input; fail safe and validate nothing."""


@dataclass(frozen=True, slots=True)
class Card:
    id: str
    title: str
    status: str | None
    camada: str | None
    agente_executor: str | None
    auditor_obrigatorio: str | None
    prioridade: str | None
    evidencia_executavel: str | None
    previous_status: str | None


@dataclass(frozen=True, slots=True)
class Finding:
    card: str
    field: str
    rule: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "card": self.card,
            "field": self.field,
            "rule": self.rule,
            "message": self.message,
        }


# ------------------------------------------------------------------- parsing

def _field_value(raw: dict[str, Any], canonical: str) -> Any:
    fields = raw.get("fields")
    sources = [raw, fields] if isinstance(fields, dict) else [raw]
    for source in sources:
        for alias in FIELD_ALIASES[canonical]:
            if alias in source:
                return source[alias]
    return None


def _optional_str(raw: dict[str, Any], canonical: str, where: str) -> str | None:
    value = _field_value(raw, canonical)
    if value is None:
        return None
    if isinstance(value, dict):  # e.g. single-select exported as {"name": "P1"}
        value = value.get("name")
    if not isinstance(value, str):
        raise InputError(f"{where}.{canonical}: expected a string, got {type(value).__name__}")
    value = value.strip()
    return value or None


def parse_cards(raw: Any) -> tuple[Card, ...]:
    if not isinstance(raw, dict):
        raise InputError("input: expected a JSON object")
    version = raw.get("schema_version")
    if version is not None and version != SCHEMA_VERSION:
        raise InputError(f"input.schema_version: expected {SCHEMA_VERSION}, got {version!r}")
    items = raw.get("cards", raw.get("items"))
    if not isinstance(items, list):
        raise InputError("input: expected a 'cards' (or 'items') list")

    cards: list[Card] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(items):
        where = f"cards[{index}]"
        if not isinstance(item, dict):
            raise InputError(f"{where}: expected an object")
        card_id = _optional_str(item, "id", where)
        title = _optional_str(item, "title", where)
        if card_id is None and title is None:
            raise InputError(f"{where}: card without id and title cannot be reported")
        label = card_id or title or where
        if card_id is not None:
            if card_id in seen_ids:
                raise InputError(f"{where}: duplicate card id {card_id!r}")
            seen_ids.add(card_id)
        cards.append(
            Card(
                id=label,
                title=title or "",
                status=_optional_str(item, "status", where),
                camada=_optional_str(item, "camada", where),
                agente_executor=_optional_str(item, "agente_executor", where),
                auditor_obrigatorio=_optional_str(item, "auditor_obrigatorio", where),
                prioridade=_optional_str(item, "prioridade", where),
                evidencia_executavel=_optional_str(item, "evidencia_executavel", where),
                previous_status=_optional_str(item, "previous_status", where),
            )
        )
    return tuple(cards)


def load_cards(path: str) -> tuple[Card, ...]:
    if path == "-":
        text = sys.stdin.read()
    else:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise InputError(f"cannot read input {path}: {exc.strerror or exc}") from exc
    if not text.strip():
        raise InputError("input: empty; refusing to validate an absent export")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError(f"input is not valid JSON: {exc}") from exc
    return parse_cards(raw)


# ---------------------------------------------------------------- validation

def _normalize_agent(name: str) -> str:
    return " ".join(name.strip().lstrip("@").casefold().split())


def validate(
    cards: tuple[Card, ...], *, allowed_camadas: frozenset[str] | None = None
) -> tuple[tuple[Finding, ...], tuple[Finding, ...]]:
    """Return (violations, warnings), deterministically ordered."""
    violations: list[Finding] = []
    warnings: list[Finding] = []

    for card in cards:
        label = f"{card.id} ({card.title})" if card.title and card.title != card.id else card.id

        def add(field: str, rule: str, message: str) -> None:
            violations.append(Finding(label, field, rule, message))

        if card.status is None:
            add("status", "STATUS_MISSING", "Status não preenchido")
        elif card.status not in ALLOWED_STATUSES:
            add(
                "status",
                "STATUS_INVALID",
                f"Status {card.status!r} fora do fluxo permitido",
            )

        if card.camada is None:
            add("camada", "CAMADA_MISSING", "Camada/Especialidade não preenchida")
        elif allowed_camadas is not None and card.camada not in allowed_camadas:
            add("camada", "CAMADA_INVALID", f"Camada {card.camada!r} fora da lista permitida")

        if card.agente_executor is None:
            add("agente_executor", "EXECUTOR_MISSING", "Agente Executor não preenchido")
        if card.auditor_obrigatorio is None:
            add("auditor_obrigatorio", "AUDITOR_MISSING", "Auditor Obrigatório não preenchido")
        if (
            card.agente_executor is not None
            and card.auditor_obrigatorio is not None
            and _normalize_agent(card.agente_executor)
            == _normalize_agent(card.auditor_obrigatorio)
        ):
            add(
                "auditor_obrigatorio",
                "AUDITOR_EQUALS_EXECUTOR",
                "Auditor Obrigatório é o próprio executor; quem produz não audita",
            )

        if card.prioridade is None:
            add("prioridade", "PRIORIDADE_MISSING", "Prioridade não preenchida")
        elif card.prioridade.upper() not in ALLOWED_PRIORITIES:
            add(
                "prioridade",
                "PRIORIDADE_INVALID",
                f"Prioridade {card.prioridade!r} fora de P0/P1/P2",
            )

        evidence = card.evidencia_executavel
        if card.status in EVIDENCE_REQUIRED_STATUSES:
            if evidence is None:
                if (
                    card.status == "Done"
                    and card.previous_status is not None
                    and card.previous_status != "Done"
                ):
                    add(
                        "evidencia_executavel",
                        "TRANSICAO_DONE_SEM_EVIDENCIA",
                        f"Transição {card.previous_status!r} -> Done sem evidência registrada",
                    )
                else:
                    add(
                        "evidencia_executavel",
                        "EVIDENCIA_MISSING",
                        f"Card em {card.status} sem Evidência Executável",
                    )
            elif not _EVIDENCE_HINTS.search(evidence):
                add(
                    "evidencia_executavel",
                    "EVIDENCIA_NOT_EXECUTABLE",
                    "Evidência sem URL, comando ou registro de exit code; claim é parcial",
                )
        elif card.status == "Quality Gate (Auditoria)" and evidence is None:
            warnings.append(
                Finding(
                    label,
                    "evidencia_executavel",
                    "EVIDENCIA_AUSENTE_QUALITY_GATE",
                    "Card em Quality Gate sem evidência para o auditor reexecutar",
                )
            )

    key = lambda f: (f.card.casefold(), f.rule, f.field)  # noqa: E731
    return tuple(sorted(violations, key=key)), tuple(sorted(warnings, key=key))


# ----------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", help="JSON export path, or - for stdin")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument(
        "--allowed-camada",
        action="append",
        default=[],
        metavar="NOME",
        help="restrict Camada/Especialidade to these values (repeatable)",
    )
    args = parser.parse_args(argv)

    try:
        cards = load_cards(args.input)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    allowed = frozenset(args.allowed_camada) or None
    violations, warnings = validate(cards, allowed_camadas=allowed)

    if args.format == "json":
        print(
            json.dumps(
                {
                    "cards": len(cards),
                    "violations": [v.as_dict() for v in violations],
                    "warnings": [w.as_dict() for w in warnings],
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
    else:
        for finding in violations:
            print(f"VIOLAÇÃO card={finding.card} campo={finding.field} "
                  f"regra={finding.rule}: {finding.message}")
        for finding in warnings:
            print(f"AVISO card={finding.card} campo={finding.field} "
                  f"regra={finding.rule}: {finding.message}")
        print(f"{len(cards)} card(s), {len(violations)} violação(ões), "
              f"{len(warnings)} aviso(s)")

    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(main())
