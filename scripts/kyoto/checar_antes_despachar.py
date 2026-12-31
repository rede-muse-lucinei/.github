#!/usr/bin/env python3
"""Checagem determinística pré-despacho (planejamento#64, relayada).

Antes de despachar tarefa/encaminhamento, procura issue/PR existente no repo
indicado. Não decide adoção da regra nem escreve nada: só lê via conector
próprio (credencial no cofre, nunca vista).

Uso:
  python3 checar_antes_despachar.py <owner/repo> "<termos>"
Saída: JSON com total e itens (número, título, estado, tipo, url).
Exit: 0 = achou registro (não duplicar); 2 = nada achado; 1 = erro de leitura.
"""
import json
import os
import sys
import urllib.parse

sys.path.insert(0, os.environ.get("GITHUB_API_HELPER_DIR", "."))  # helper local do conector, fora do repo
from github_api import api  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3 or "/" not in sys.argv[1]:
        print(__doc__)
        return 1
    repo, termos = sys.argv[1], sys.argv[2]
    q = urllib.parse.quote(f"repo:{repo} {termos}")
    status, resp = api("GET", f"/search/issues?q={q}&per_page=10")
    if status != 200 or not isinstance(resp, dict):
        print(json.dumps({"erro": f"leitura falhou: HTTP {status}"}, ensure_ascii=False))
        return 1
    itens = [
        {
            "numero": i.get("number"),
            "titulo": i.get("title"),
            "estado": i.get("state"),
            "tipo": "PR" if "pull_request" in i else "issue",
            "url": i.get("html_url"),
        }
        for i in resp.get("items", [])
    ]
    print(json.dumps({"repo": repo, "termos": termos, "total": resp.get("total_count", 0), "itens": itens}, ensure_ascii=False, indent=2))
    return 0 if itens else 2


if __name__ == "__main__":
    raise SystemExit(main())
