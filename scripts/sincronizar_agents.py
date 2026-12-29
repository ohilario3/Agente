"""Mantém CLAUDE.md e AGENTS.md idênticos.

CLAUDE.md é lido pelo Claude Code; AGENTS.md, por outros agentes (Codex, Cursor,
Gemini…). Os dois têm de ser o mesmo arquivo, byte a byte.

    uv run python scripts/sincronizar_agents.py            copia o mais recente sobre o outro
    uv run python scripts/sincronizar_agents.py --conferir sai com erro se estiverem diferentes

No Claude Code isto roda sozinho depois de cada edição (gancho em
.claude/settings.json). Em outro agente, rode à mão depois de editar.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CLAUDE, AGENTS = RAIZ / "CLAUDE.md", RAIZ / "AGENTS.md"

# No Windows o stdout pode herdar cp1252 e quebrar nos sinais ✓ e →.
for _fluxo in (sys.stdout, sys.stderr):
    if _fluxo is not None and hasattr(_fluxo, "reconfigure"):
        try:
            _fluxo.reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            pass


def main() -> int:
    if "--conferir" in sys.argv:
        if not AGENTS.exists() or CLAUDE.read_bytes() != AGENTS.read_bytes():
            print("✗ CLAUDE.md e AGENTS.md estão diferentes: rode scripts/sincronizar_agents.py", file=sys.stderr)
            return 1
        print("✓ CLAUDE.md e AGENTS.md idênticos")
        return 0
    if not AGENTS.exists():
        AGENTS.write_bytes(CLAUDE.read_bytes())
        return 0
    a, b = CLAUDE.read_bytes(), AGENTS.read_bytes()
    if a == b:
        return 0
    origem, destino = (CLAUDE, AGENTS) if CLAUDE.stat().st_mtime >= AGENTS.stat().st_mtime else (AGENTS, CLAUDE)
    destino.write_bytes(origem.read_bytes())
    print(f"{origem.name} → {destino.name} (sincronizados)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
