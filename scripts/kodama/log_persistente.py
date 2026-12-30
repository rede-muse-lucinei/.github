"""Log persistente append-only com cadeia de hash (SCI F4)."""
from __future__ import annotations
import hashlib, json, os
from detector_segredo import detect_secret
from pathlib import Path

def _hash(prev: str, registro: dict) -> str:
    corpo = json.dumps(registro, sort_keys=True, ensure_ascii=False, separators=(",",":"))
    return hashlib.sha256((prev + corpo).encode()).hexdigest()

class LogPersistente:
    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
    def _ultimo(self) -> str:
        if not self.caminho.exists():
            return "0"*64
        linhas = self.caminho.read_text(encoding="utf-8").strip().splitlines()
        return json.loads(linhas[-1])["hash"] if linhas else "0"*64
    def registrar(self, evento: str, metadados: dict) -> str:
        achado = detect_secret(metadados)
        if achado:
            raise ValueError(achado[1])
        prev = self._ultimo()
        registro = {"evento": evento, "metadados": metadados, "prev": prev}
        registro["hash"] = _hash(prev, registro)
        with self.caminho.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, sort_keys=True, ensure_ascii=False) + "\n")
            f.flush(); os.fsync(f.fileno())
        return registro["hash"]
    def verificar(self) -> bool:
        if not self.caminho.exists():
            return True
        prev = "0"*64
        for linha in self.caminho.read_text(encoding="utf-8").strip().splitlines():
            if not linha:
                continue
            r = json.loads(linha)
            esperado = _hash(prev, {"evento": r["evento"], "metadados": r["metadados"], "prev": prev})
            if r["prev"] != prev or r["hash"] != esperado:
                return False
            prev = r["hash"]
        return True
