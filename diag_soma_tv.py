"""Diag 93 (só leitura): o total de dezembro do painel do Televendas (banco) × a conta refeita agora pela API, dia a dia e por operadora."""
import os, httpx
from collections import defaultdict
from datetime import date, timedelta
import movere_api as ma, televendas_api as ta, conferir_vendas_movere as cv
from televendas_config import OPERADORES
hoje = date.today()
ini = hoje.replace(day=1)
dias = [ini + timedelta(days=i) for i in range((hoje - ini).days + 1)]
nome = {o["codigo"]: o["nome"] for o in OPERADORES}
with httpx.Client(timeout=240) as cli:
    h = cv._sb_headers(os.environ["SUPABASE_SERVICE_KEY"])
    rows = cli.get(f"{cv.SUPABASE_URL}/rest/v1/vendas_televendas?select=data_ref,operador_codigo,valor_venda,atualizado_em&data_ref=gte.{ini}&data_ref=lte.{hoje}&nome_cliente=is.null&limit=5000", headers=h).json()
    banco = defaultdict(float); ult = ""
    for r in rows:
        banco[(r["data_ref"], r["operador_codigo"])] += float(r["valor_venda"] or 0); ult = max(ult, r["atualizado_em"] or "")
    print(f"🗄️ Banco (o que o painel soma): {len(rows)} linhas · última gravação {ult[:16]}")
    tok = ma.login(cli)
    notas, os_ = ta.buscar(cli, tok, ini, hoje)
    cad = ta.cadastro_carro(cli, tok)
    if cad:
        notas, _, _ = ta.tirar_fora_do_varejo(notas, cad)
    api = {k: v["valor"] for k, v in ta.montar(notas, ta.operador_das_os(os_, set(nome)), dias).items()}
    print("\nPor operadora (mês):   banco        ·   API agora    · diferença")
    tb = ta_ = 0.0
    for c, n in nome.items():
        b = sum(v for (d, o), v in banco.items() if o == c); a = sum(v for (d, o), v in api.items() if o == c)
        tb += b; ta_ += a
        print(f"   {n:16} R$ {b:>12,.2f} · R$ {a:>12,.2f} · {a - b:>+10,.2f}")
    print(f"   {'TOTAL SETOR':16} R$ {tb:>12,.2f} · R$ {ta_:>12,.2f} · {ta_ - tb:>+10,.2f}")
    print("\nDias com diferença (setor):")
    for d in dias:
        di = d.isoformat()
        b = sum(v for (x, o), v in banco.items() if x == di); a = sum(v for (x, o), v in api.items() if x == di)
        marca = "" if abs(a - b) < 0.01 else "  ⚠️"
        print(f"   {d:%d/%m} ({['seg','ter','qua','qui','sex','sáb','dom'][d.weekday()]}) banco R$ {b:>11,.2f} · API R$ {a:>11,.2f}{marca}")
