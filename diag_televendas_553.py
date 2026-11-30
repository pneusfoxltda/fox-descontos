"""Diagnóstico (só leitura): Televendas pela API × rotina 553 do TI, por operadora e por loja (nov/2026).
Registro público: só totais por loja/operadora (funcionárias) e contagens; nada de cliente."""
from datetime import date
import httpx
import movere_api as ma
from televendas_api import operador_das_os
from televendas_config import OPERADORES

ini, fim = date(2026, 11, 1), date(2026, 11, 30)
nomes = {o["codigo"]: o["nome"] for o in OPERADORES}
with httpx.Client(timeout=120) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas)
    os_ = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", date(2026, 9, 1), fim, {"status": 2}, lojas_=lojas)
os_op = operador_das_os(os_, set(nomes))
tot = {}
cont = {}
for x in notas:
    nf = x.get("NF") or x
    cm = nf.get("Comercial") or {}
    op = os_op.get(str(cm.get("idorcamento") or ""))
    if not op:
        continue
    d = ma._dia(nf.get("dtaemissao"))
    if not d or not (ini <= d <= fim):
        continue
    canc = ma.cancelada(nf)
    t = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
    k = (nomes[op], str(x.get("_loja")))
    r = tot.setdefault(k, {"venda": 0.0, "dev": 0.0, "canc": 0.0, "outra": 0.0, "n": 0, "frete": 0.0})
    v = float(nf.get("valortotalnota") or 0)
    if canc:
        r["canc"] += v
    elif t == "venda":
        r["venda"] += v; r["n"] += 1; r["frete"] += float((nf.get("Frete") or {}).get("valorfrete") or 0)
    elif t == "devolucao":
        r["dev"] += v
    else:
        r["outra"] += v
        cont[nf.get("descricaoentradaesaida")] = cont.get(nf.get("descricaoentradaesaida"), 0) + 1
print("O.S. dos operadores:", len(os_op), "· notas:", len(notas))
for op in sorted({k[0] for k in tot}):
    print(f"\n== {op}")
    T = {"venda": 0, "dev": 0, "canc": 0, "outra": 0, "n": 0, "frete": 0}
    for (o, l), r in sorted(tot.items()):
        if o != op:
            continue
        for kk in T: T[kk] += r[kk]
        print(f"   loja {l:>4}: vendas R$ {r['venda']:>11,.2f} ({r['n']} notas) · devoluções R$ {r['dev']:>9,.2f} · canceladas R$ {r['canc']:>9,.2f} · frete R$ {r['frete']:>8,.2f} · outras R$ {r['outra']:,.2f}")
    print(f"   TOTAL    : vendas R$ {T['venda']:>11,.2f} ({T['n']} notas) · devoluções R$ {T['dev']:>9,.2f} · líquido R$ {T['venda'] - T['dev']:>11,.2f} · canceladas R$ {T['canc']:,.2f} · frete R$ {T['frete']:,.2f}")
print("\nnotas 'outra' (descrição):", cont)
