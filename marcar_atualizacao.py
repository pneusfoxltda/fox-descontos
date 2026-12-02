"""Anota a situação da rodada de uma página (SQL 41, paginas_atualizacao): python marcar_atualizacao.py SISTEMA inicio|ok|erro
Nunca derruba o workflow (sem a tabela ou sem a chave, só avisa)."""
import os, sys
from datetime import datetime, timezone
import httpx

URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/paginas_atualizacao?on_conflict=sistema"


def corpo(sistema: str, estado: str, agora: str) -> dict:
    if estado == "inicio":
        return {"sistema": sistema, "inicio": agora}
    if estado == "ok":
        return {"sistema": sistema, "fim": agora, "ok": True, "ultima_ok": agora, "mensagem": None}
    return {"sistema": sistema, "fim": agora, "ok": False, "mensagem": "a rodada não terminou certo"}


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[2] not in ("inicio", "ok", "erro"):
        print("uso: marcar_atualizacao.py SISTEMA inicio|ok|erro")
        return 0
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        print("⚠️ sem SUPABASE_SERVICE_KEY: não anotei a situação da página")
        return 0
    agora = datetime.now(timezone.utc).isoformat()
    try:
        r = httpx.post(URL, json=corpo(sys.argv[1], sys.argv[2], agora), timeout=30,
                       headers={"apikey": chave, "Authorization": f"Bearer {chave}",
                                "Prefer": "resolution=merge-duplicates,return=minimal"})
        print(f"📌 Página {sys.argv[1]}: {sys.argv[2]}" + ("" if r.status_code < 300 else f" (não anotei: {r.status_code}; rodou o SQL 41?)"))
    except Exception as e:
        print(f"⚠️ não anotei a situação da página ({type(e).__name__})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
