"""Diagnóstico (só leitura): vendas da Validação que JÁ estavam com operador (resolvido) e foram para o Kommo. Só números (cartão, nota, O.S.)."""
import os, httpx
from collections import Counter
import conferir_vendas_movere as cv
ch = os.environ["SUPABASE_SERVICE_KEY"]
with httpx.Client(timeout=60) as cli:
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja,os,nota,dia,valor,operador_nome,validacao,situacao,kommo_situacao,kommo_lead,kommo_em,kommo_erro&order=dia.asc&limit=5000",
                headers=cv._sb_headers(ch))
    L = r.json()
print("RESUMO", dict(Counter((x["situacao"], x.get("kommo_situacao")) for x in L)))
print("POR DIA", dict(Counter((x["dia"], x["situacao"], x.get("kommo_situacao")) for x in L if x["dia"] >= "2026-12-10")))
for x in L:
    if x["dia"] == "2026-12-11":
        print(f"RESOLVIDO dia {x['dia']} · {x['loja']} · nota {x['nota']} · O.S. {x['os']} · R$ {float(x['valor']):,.2f} · {x['operador_nome']} · regra {x['validacao']} · "
              f"Kommo {x.get('kommo_situacao')} em {str(x.get('kommo_em') or '')[:16]} · cartão {x.get('kommo_lead')} {x.get('kommo_erro') or ''}")
