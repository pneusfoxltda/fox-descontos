"""Diagnóstico (só leitura): Kessya nov/2026 pela API, por loja, para comparar com a 553 do TI (01/12 12h30).
Mostra só loja, nota, O.S., dia, valor e tipo (nada de nome/telefone de cliente)."""
from datetime import date
import httpx, movere_api as ma
import televendas_api as tv
K553 = {"ARIQUEMES": 28332.81, "C.AUTO PVH": 64324.58, "C.AUTO VLH": 40377.23, "CACOAL": 53914.94, "JI-PARANA": 97027.21,
        "MATRIZ": 75146.61, "PARINTINS": 75710.95, "XAPURI": 86482.51}
ini, fim = date(2026, 11, 1), date(2026, 11, 30)
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    nomes_loja = {}
    for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos")):
        nomes_loja[str(x.get("codigoEstabelecimento"))] = str(x.get("nomeFantasia") or x.get("nome") or x.get("descricao") or "")
    notas, os_ = tv.buscar(cli, tok, ini, fim)
cod_k = [o["codigo"] for o in tv.OPERADORES if o["nome"].startswith("Kessya")][0]
os_op = tv.operador_das_os(os_, {o["codigo"] for o in tv.OPERADORES})
por_loja, linhas = {}, {}
for x in notas:
    nf = x.get("NF") or x
    cm = nf.get("Comercial") or {}
    if os_op.get(tv.chave_os(x.get("_loja"), cm.get("idorcamento"))) != cod_k:
        continue
    d = ma._dia(nf.get("dtaemissao"))
    if not d or not (ini <= d <= fim):
        continue
    t = ma.tipo_nota(nf)
    if t == "outra":
        continue
    v = float(nf.get("valortotalnota") or 0) * (1 if t == "venda" else -1)
    lj = str(x.get("_loja"))
    por_loja[lj] = por_loja.get(lj, 0) + v
    linhas.setdefault(lj, []).append((d.isoformat(), nf.get("idnotafiscal"), cm.get("idorcamento"), round(v, 2), t))
print("Lojas:", nomes_loja)
tot = 0
for lj, v in sorted(por_loja.items()):
    nome = nomes_loja.get(lj, lj)
    ref = next((k553 for k, k553 in K553.items() if k in nome.upper()), None)
    tot += v
    print(f"{lj:>4} {nome:30} API R$ {v:>12,.2f} · 553 R$ {ref or 0:>12,.2f} · dif {v - (ref or 0):>10,.2f}")
    if ref is None or abs(v - ref) > 0.05:
        for l in sorted(linhas[lj]):
            print("      ", l)
print(f"TOTAL API R$ {tot:,.2f} · 553 R$ {sum(K553.values()):,.2f}")
