"""Diag 99: faturamento por estabelecimento pela API (01–20/12 e hoje 21/12) para comparar com o painel do Movere.
Só totais por loja (nada de cliente)."""
from datetime import date
import httpx, movere_api as ma
ini, ont, hj = date(2026, 12, 1), date(2026, 12, 20), date(2026, 12, 21)
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    est = ma._lista(ma._get(cli, tok, "/api/Estabelecimentos"))
    print("CAMPOS", sorted(est[0].keys()))
    nome = {}
    for x in est:
        n = next((x.get(k) for k in ("apelido", "nomeFantasia", "nomefantasia", "descricao", "nome", "razaoSocial") if x.get(k)), "")
        nome[x.get("codigoEstabelecimento")] = str(n)
    ns = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hj, trabalhadores=8)
print("notas", len(ns))
tab = {}
for it in ns:
    nf = it.get("NF") or it
    d = ma._dia(nf.get("dtaemissao")); v = float(nf.get("valortotalnota") or 0)
    t = ma.tipo_nota(nf)
    desc = str(nf.get("descricaoentradaesaida") or "").upper()
    r = tab.setdefault(it.get("_loja"), {"m": 0, "h": 0, "rem": 0, "outras": {}})
    k = "h" if d == hj else "m"
    if t == "venda": r[k] += v
    elif t == "devolucao": r[k] -= v
    elif "REMESSA" in desc and not ma.cancelada(nf) and d != hj: r["rem"] += v
    elif not ma.cancelada(nf) and d != hj:
        r["outras"][desc[:45]] = r["outras"].get(desc[:45], 0) + v
for c, r in sorted(tab.items(), key=lambda a: -a[1]["m"]):
    print(f"{nome.get(c, c)[:28]:28} 01-20 R$ {r['m']:>14,.2f} · 21/12 R$ {r['h']:>12,.2f} · soma R$ {r['m']+r['h']:>14,.2f} · remessa R$ {r['rem']:>12,.2f}")
    for d, v in sorted(r["outras"].items(), key=lambda a: -a[1])[:4]:
        print(f"      outra: {d:45} R$ {v:,.2f}")
