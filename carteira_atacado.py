"""Conferência temporária (só leitura, não vai para o main): os SQL 113 e 114 já rodaram? Pneus de dezembro."""
import os
import httpx
B = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
with httpx.Client(timeout=60) as cli:
    ch = os.environ["SUPABASE_SERVICE_KEY"].strip(); h = {"apikey": ch, "Authorization": f"Bearer {ch}"}
    r = cli.get(B + "carteira_atacado?select=tabela_preco&limit=1", headers=h)
    print("CONF SQL 114:", "rodou" if r.status_code == 200 else f"ainda nao ({r.status_code})")
    r = cli.post(B + "rpc/carteira_atacado_resumo", headers=h, json={"p_hoje": "2026-12-31"})
    print("CONF resumo:", r.status_code, "pneus dez", sum(float(x.get("pn_m0") or 0) for x in r.json()) if r.status_code == 200 else r.text[:120])
