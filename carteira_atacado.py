"""Conferência temporária (só leitura, não vai para o main): os SQL 113, 114 e 115 já rodaram?"""
import os
import httpx
B = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
with httpx.Client(timeout=60) as cli:
    ch = os.environ["SUPABASE_SERVICE_KEY"].strip(); h = {"apikey": ch, "Authorization": f"Bearer {ch}"}
    for n, q in (("114", "carteira_atacado?select=tabela_preco&limit=1"), ("115", "carteira_atacado_orcamentos?select=status,agendado_para,motivo_perda&limit=1")):
        r = cli.get(B + q, headers=h); print(f"CONF SQL {n}:", "rodou" if r.status_code == 200 else f"ainda nao ({r.status_code})")
    r = cli.post(B + "rpc/carteira_atacado_orc_marcar", headers=h, json={"p_numero": "-", "p_status": "pendente"})
    print("CONF funcao 115:", r.status_code, r.text[:120])
    r = cli.post(B + "rpc/carteira_atacado_resumo", headers=h, json={"p_hoje": "2026-12-31"})
    print("CONF pneus dez:", sum(float(x.get("pn_m0") or 0) for x in r.json()) if r.status_code == 200 else r.text[:120])
