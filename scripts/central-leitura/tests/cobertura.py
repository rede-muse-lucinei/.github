#!/usr/bin/env python3
"""Cobertura por AST+trace (sem coverage.py no ambiente), método declarado.

Linhas executáveis: statements do módulo, excluindo imports, defs, classes e
docstrings. Exit 0 somente com cobertura >= 90% e suíte verde.
"""
import ast
import pathlib
import sys
import trace
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))


def main():
    rastreador = trace.Trace(count=1, trace=0, ignoredirs=[sys.prefix])

    def rodar():
        suite = unittest.TestLoader().discover(str(RAIZ / "tests"))
        return unittest.TextTestRunner(verbosity=0).run(suite)

    resultado = rastreador.runfunc(rodar)
    contagens = rastreador.results().counts
    arvore = ast.parse((RAIZ / "central_leitura.py").read_text(encoding="utf-8"))
    excluidos = (ast.Import, ast.ImportFrom, ast.FunctionDef,
                 ast.AsyncFunctionDef, ast.ClassDef)
    executaveis = {no.lineno for no in ast.walk(arvore)
                   if isinstance(no, ast.stmt) and not isinstance(no, excluidos)}
    for no in ast.walk(arvore):
        if isinstance(no, (ast.Module, ast.FunctionDef, ast.ClassDef)) \
                and no.body and isinstance(no.body[0], ast.Expr):
            executaveis.discard(no.body[0].lineno)
    executadas = {linha for (arquivo, linha), n in contagens.items()
                  if arquivo.endswith("central_leitura.py") and n > 0}
    cobertas = executaveis & executadas
    pct = len(cobertas) / len(executaveis) * 100
    print(f"cobertura {len(cobertas)}/{len(executaveis)} = {pct:.1f}%")
    print("nao cobertas:", sorted(executaveis - executadas))
    return 0 if resultado.wasSuccessful() and pct >= 90 else 1


if __name__ == "__main__":
    sys.exit(main())
