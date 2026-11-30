"""Diagnóstico 2 (só leitura): por que XAPURI, ATACADO e ARIQUEMES dão mais na API que na 553? Só contagens e totais."""
from datetime import date
from collections import Counter
import httpx
import movere_api as ma
from televendas_config import OPERADORES

ini, fim = date(2026, 11, 1), date(2026, 11, 30)
cods = {o["codigo"]: o["nome"] for o in OPERADORES}
with httpx.Client(timeout=120) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas)
    os_ = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", date(2026, 9, 1), fim, {"status": 2}, lojas_=lojas)
OS = {}
for x in os_:
    o = x.get("orcamento") or x
    if o.get("idorcamento"):
        OS[str(o["idorcamento"])] = (o, x.get("_loja"))
ex = next(iter(OS.values()))[0]
print("campos da O.S.:", sorted(ex.keys()))
print("campos comercial da O.S.:", sorted((ex.get("comercial") or {}).keys()))
n0 = (notas[0].get("NF") or notas[0])
print("campos comercial da nota:", sorted((n0.get("Comercial") or {}).keys()))
grupos = {}
for x in notas:
    nf = x.get("NF") or x
    cm = nf.get("Comercial") or {}
    oo = OS.get(str(cm.get("idorcamento") or ""))
    if not oo:
        continue
    o, loja_os = oo
    op = str((o.get("comercial") or {}).get("idoperador") or "")
    if op not in cods or ma.cancelada(nf) or ma.tipo_nota(nf) != "venda":
        continue
    loja = str(x.get("_loja"))
    d_os = str(o.get("dtaorcamento") or o.get("dtacadastro") or o.get("data") or "")[:7]
    k = (cods[op], loja)
    g = grupos.setdefault(k, Counter())
    g[f"OS criada {d_os}"] += 1
    g[f"loja da O.S. {loja_os}"] += 1
    g[f"tipopreco {cm.get('tipopreco')}"] += 1
    g[f"nota tem operador: {'sim' if cm.get('idoperador') else 'não'}"] += 1
    if cm.get("idoperador"):
        g[f"operador da nota = da O.S.: {'sim' if str(cm.get('idoperador')) == op else 'não'}"] += 1
    oc = o.get("comercial") or {}
    g[f"vendedor O.S. = vendedor nota: {'sim' if str(oc.get('idvendedor')) == str(cm.get('idvendedor')) else 'não'}"] += 1
for (op, l), g in sorted(grupos.items()):
    if l in ("101", "4", "11") or op == "Ana Clara" and l == "1":
        print(f"\n== {op} · loja {l}:")
        for k, v in sorted(g.items()):
            print(f"   {k}: {v}")
