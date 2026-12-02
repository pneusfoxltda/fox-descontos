"""
status_rodada.py · Marca a situação da atualização de um sistema (TI, 02/12/2026; SQL 41, tabela robo_status)
==============================================================================================================
Usado pelo workflow sync-televendas.yml no começo e no fim de cada rodada:
    python status_rodada.py televendas rodando
    python status_rodada.py varejo ok
    python status_rodada.py atacado erro
As telas (Televendas, Varejo, Atacado) leem e mostram "Atualizando agora", "Atualizado às 15h52" ou
"Atualização das 17h45 com erro". Só horários: nada de venda, cliente ou valor. Nunca derruba a rodada:
se o SQL 41 não rodou ou o banco não respondeu, só avisa no registro.
"""
import os, sys
from datetime import datetime, timezone

import httpx

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
SISTEMAS = ("televendas", "varejo", "atacado")


def linha(sistema: str, situacao: str, agora: datetime) -> dict:
    t = agora.isoformat()
    if situacao == "rodando":
        return {"sistema": sistema, "situacao": "rodando", "inicio": t, "mensagem": None, "atualizado_em": t}
    if situacao == "ok":
        return {"sistema": sistema, "situacao": "ok", "fim": t, "ultimo_ok": t, "mensagem": None, "atualizado_em": t}
    return {"sistema": sistema, "situacao": "erro", "fim": t, "mensagem": "a rodada não terminou certo", "atualizado_em": t}


def main(argv) -> int:
    if len(argv) != 3 or argv[1] not in SISTEMAS or argv[2] not in ("rodando", "ok", "erro"):
        print("uso: python status_rodada.py televendas|varejo|atacado rodando|ok|erro")
        return 0
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        print("⚠️ Sem SUPABASE_SERVICE_KEY: situação não marcada")
        return 0
    h = {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json",
         "Prefer": "resolution=merge-duplicates,return=minimal"}
    try:
        r = httpx.post(f"{SUPABASE_URL}/rest/v1/robo_status?on_conflict=sistema", headers=h,
                       json=[linha(argv[1], argv[2], datetime.now(timezone.utc))], timeout=20)
        print(f"Situação {argv[1]}: {argv[2]}" + ("" if r.status_code < 300 else f" (não gravou: {r.status_code}; rodou o SQL 41?)"))
    except Exception as e:
        print(f"⚠️ Situação não marcada ({type(e).__name__})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
