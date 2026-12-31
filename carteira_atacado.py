"""Conferência temporária (só leitura, não vai para o main): quantos clientes têm tabela de preço e quantos são Premium."""
import os
import httpx
B = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
with httpx.Client(timeout=60) as cli:
    ch = os.environ["SUPABASE_SERVICE_KEY"].strip(); h = {"apikey": ch, "Authorization": f"Bearer {ch}", "Prefer": "count=exact", "Range": "0-0"}
    for n, q in (("clientes", ""), ("com tabela", "&tabela_preco=not.is.null"), ("premium", "&tabela_preco=ilike.*PREMIUM*"), ("atacado", "&tabela_preco=eq.ATACADO")):
        r = cli.get(B + "carteira_atacado?select=cod_cliente&na_carteira=is.true&cod_cliente=gt.0" + q, headers=h); print(f"CONF {n}:", r.headers.get("content-range"))
    r = cli.get(B + "carteira_atacado_estado?select=chave,valor&chave=eq.varredura", headers={k: v for k, v in h.items() if k != "Range"}); print("CONF volta:", r.text[:400])
