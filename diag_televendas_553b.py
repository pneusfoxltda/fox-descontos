"""Diagnóstico 3 (só leitura): nº de O.S. repete entre lojas? Conta o Televendas por (loja, O.S.) e compara. Só totais."""
from datetime import date
import httpx
import movere_api as ma
from televendas_config import OPERADORES

ini, fim = date(2026, 11, 1), date(2026, 11, 30)
cods = {o["codigo"]: o["nome"] for o in OPERADORES}
with httpx.Client(timeout=120) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas)
    os_largo = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", date(2026, 9, 1), fim, {"status": 2}, lojas_=lojas)
so_num, por_loja, repetidos = {}, {}, {}
for x in os_largo:
    o = x.get("orcamento") or x
    n = str(o.get("idorcamento") or "")
    if not n:
        continue
    op = str((o.get("comercial") or {}).get("idoperador") or "")
    if n in so_num and so_num[n][1] != str(x.get("_loja")):
        repetidos[n] = 1
    so_num[n] = (op, str(x.get("_loja")), str(o.get("datacricaoos") or "")[:10])
    por_loja[(str(x.get("_loja")), n)] = (op, str(o.get("datacricaoos") or "")[:10])
print(f"O.S. lidas: {len(os_largo)} · números que se repetem em lojas diferentes: {len(repetidos)}")
def somar(chave, desde=None):
    t = {}
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        d = ma._dia(nf.get("dtaemissao"))
        if not d or ma.cancelada(nf):
            continue
        tp = ma.tipo_nota(nf)
        if tp == "outra":
            continue
        n = str(cm.get("idorcamento") or "")
        v = chave(str(x.get("_loja")), n)
        if not v or v[0] not in cods:
            continue
        if desde and v[-1] and v[-1] < desde:
            continue
        k = (cods[v[0]], str(x.get("_loja")))
        t[k] = t.get(k, 0) + (1 if tp == "venda" else -1) * float(nf.get("valortotalnota") or 0)
    return t
A = somar(lambda l, n: so_num.get(n))
B = somar(lambda l, n: por_loja.get((l, n)))
C = somar(lambda l, n: por_loja.get((l, n)), desde="2026-11-01")
for op in sorted(cods.values()):
    print(f"\n== {op}: só pelo nº R$ {sum(v for (o, _), v in A.items() if o == op):,.2f} · por loja+nº R$ {sum(v for (o, _), v in B.items() if o == op):,.2f} · por loja+nº só O.S. de nov R$ {sum(v for (o, _), v in C.items() if o == op):,.2f}")
    for l in sorted({l for (o, l) in B if o == op} | {l for (o, l) in A if o == op}):
        print(f"   loja {l:>4}: só nº {A.get((op, l), 0):>11,.2f} · loja+nº {B.get((op, l), 0):>11,.2f} · nov {C.get((op, l), 0):>11,.2f}")
