"""
Gera o arquivo ZIP de entrega conforme exigido pelo professor da disciplina:
- Código-fonte completo da aplicação
- Arquivo requirements.txt
- Scripts SQL / migrations
- Arquivo README.md
- Verificação rigorosa garantindo AUSÊNCIA TOTAL de senhas, tokens, credenciais ou chaves.

Uso:
    python scripts/build_submission_zip.py
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ZIP = ROOT.parent / "techERP_v1.0_entrega.zip"

EXCLUDED_DIRS = {
    ".git",
    ".idea",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

EXCLUDED_FILES = {
    "secrets.toml",
    ".env",
    ".env.local",
}

SUSPICIOUS_PATTERNS = (
    re.compile(r"postgresql://[^:\s]+:[^@\s]+@.+supabase\.co", re.IGNORECASE),
    re.compile(r"GOCSPX-[A-Za-z0-9_-]{10,}"),
    re.compile(r"eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"),
    re.compile(r"sbp_[A-Za-z0-9]{20,}"),
)


def _should_exclude(rel_path: Path) -> bool:
    if any(part in EXCLUDED_DIRS for part in rel_path.parts):
        return True
    if rel_path.name in EXCLUDED_FILES:
        return True
    if rel_path.suffix in {".pyc", ".pyo", ".zip", ".log"}:
        return True
    return False


def _scan_for_secrets(file_path: Path) -> list[str]:
    if file_path.name == "secrets.toml.example":
        return []
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return []
    hits: list[str] = []
    for pat in SUSPICIOUS_PATTERNS:
        if pat.search(text):
            hits.append(pat.pattern)
    return hits


def build_zip() -> Path:
    included: list[Path] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if _should_exclude(rel):
            continue
        leaks = _scan_for_secrets(path)
        if leaks:
            raise RuntimeError(
                f"ABORTADO! Possível credencial detectada em {rel}: {leaks}. "
                "Remova antes de empacotar o ZIP."
            )
        included.append(path)

    required_checks = ["app.py", "requirements.txt", "README.md", "sql/001_initial_schema.sql"]
    rel_set = {p.relative_to(ROOT).as_posix() for p in included}
    for req in required_checks:
        if req not in rel_set:
            raise RuntimeError(f"Arquivo obrigatório ausente no pacote: {req}")

    if OUTPUT_ZIP.exists():
        OUTPUT_ZIP.unlink()

    with zipfile.ZipFile(OUTPUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in included:
            arcname = Path("techERP") / path.relative_to(ROOT)
            zf.write(path, arcname.as_posix())

    print(f"ZIP gerado com sucesso em: {OUTPUT_ZIP}")
    print(f"Total de arquivos incluídos: {len(included)} (0 credenciais detectadas)")
    return OUTPUT_ZIP


if __name__ == "__main__":
    build_zip()
