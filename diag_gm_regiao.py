"""Diag 94 (só leitura): Venda GM por região × BI do Kleber, nota por nota, de 01/12 a 19/12/2026 (até sábado).
Mostra nº da nota, dia, tipo, valor e cidade (nada de nome nem telefone de cliente)."""
import os, httpx
from collections import defaultdict
from datetime import date
import movere_api as ma, resultados_atacado as ra
INI, FIM = date(2026, 12, 1), date(2026, 12, 19)
equipe, regioes = ra.equipe_gm()
with httpx.Client(timeout=180) as cli:
    tok = ma.login(cli); cod = ma.codigo_gm(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", INI, FIM, lojas_=[cod])
cad = None
if any(g["pneu_carro"] for g in regioes):
    from resultados_varejo import cadastro_carro
    with httpx.Client(timeout=120) as cli:
        cad = cadastro_carro(cli, ma.login(cli))
for r in sorted(ra.montar_regioes(notas, cod, INI, FIM, regioes, cad), key=lambda x: (x["regiao"], -x["venda"])):
    print(f"{r['regiao'][:40]:40} {r['nome'][:28]:28} R$ {r['venda']:>12,.2f}")
for g in regioes:
    if "cacoal" not in g["nome"].lower() and "vilhena" not in g["nome"].lower():
        continue
    print(f"\n=== {g['nome']} · pneu_carro={g['pneu_carro']} · cidades: {sorted(g['cid']) if g['cid'] is not None else 'qualquer'}")
    por = defaultdict(float)
    for x in notas:
        nf = x.get("NF") or x
        cm, cl = nf.get("Comercial") or {}, nf.get("Cliente") or {}
        t = ma.tipo_nota(nf); d = ma._dia(nf.get("dtaemissao"))
        v, cid = ra._nome(cm.get("nomevendedor") or ""), ra._cidade(cl.get("cidade"))
        if t == "outra" or not d or not (INI <= d <= FIM) or "NIORRANA" not in v.upper() or v not in g["vend"]:
            continue
        dentro = g["cid"] is None or cid in g["cid"]
        val = (1 if t == "venda" else -1) * float(nf.get("valortotalnota") or 0)
        if dentro:
            por[d] += val
        if abs(val) >= 20000 or not dentro:
            print(f"   nota {nf.get('numero') or nf.get('nrnotafiscal') or nf.get('idnotafiscal')} · {d:%d/%m} · {t:9} · R$ {val:>11,.2f} · cidade {cid} · {'conta' if dentro else 'fora da região'}")
    print("   por dia (conta):", {k.strftime('%d/%m'): round(v_, 2) for k, v_ in sorted(por.items())}, "· total R$", round(sum(por.values()), 2))
