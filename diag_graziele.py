"""Diagnóstico (só leitura): vendas de 11/12 ligadas à Graziele (294862) e o que pode ter tirado R$ 6.444 do dia.
Só números de nota/O.S., loja, valores e situação (nada de nome nem telefone)."""
import httpx
from datetime import date, timedelta
from collections import defaultdict
import movere_api as ma
G = "294862"
D = date(2026, 12, 11)
with httpx.Client(timeout=180) as c:
    tok = ma.login(c)
    lojas = ma.lojas(c, tok)
    notas = ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", D, D + timedelta(days=1), lojas_=lojas)
    os_info = {}
    for st in (2, 1):
        for x in ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", D - timedelta(days=40), D + timedelta(days=1), {"status": st}, lojas_=lojas):
            o = x.get("orcamento") or x
            if o.get("idorcamento"):
                os_info[(str(x.get("_loja")), str(o["idorcamento"]))] = {"st": st, "op": str((o.get("comercial") or {}).get("idoperador") or ""),
                                                                          "cot": o.get("idcotacao")}
    tot = defaultdict(float)
    for x in notas:
        nf = x.get("NF") or x
        k = (str(x.get("_loja")), str((nf.get("Comercial") or {}).get("idorcamento") or ""))
        d = ma._dia(nf.get("dtaemissao"))
        info = os_info.get(k, {})
        v = float(nf.get("valortotalnota") or 0)
        tipo, canc = ma.tipo_nota(nf), ma.cancelada(nf)
        if info.get("op") == G and d == D:
            tot[tipo] += v if tipo != "outra" else 0
        # suspeitas: valor perto de 6.444, ou nota de 11/12 cancelada, ou O.S. que não está mais como status 2
        perto = abs(v - 6444) < 50
        if d == D and (perto or canc or (info and info.get("st") != 2 and tipo == "venda")):
            print(f"NOTA {nf.get('idnotafiscal')} · loja {k[0]} · O.S. {k[1]} · {d} · R$ {v:,.2f} · tipo {tipo} · cancelada {canc} · "
                  f"O.S. status {info.get('st')} · operador da O.S. {info.get('op') or 'vazio'}{' ← Graziele' if info.get('op') == G else ''}"
                  f"{' ← valor perto de 6.444' if perto else ''}")
    ops = {"294862": "Graziele", "299497": "Kessya", "286240": "Sabrina", "298172": "Ana Clara"}
    por_os = defaultdict(lambda: [0.0, []])
    for x in notas:
        nf = x.get("NF") or x
        k = (str(x.get("_loja")), str((nf.get("Comercial") or {}).get("idorcamento") or ""))
        info = os_info.get(k, {})
        if info.get("op") == "299497" and ma._dia(nf.get("dtaemissao")) == D and ma.tipo_nota(nf) == "venda":
            por_os[k][0] += float(nf.get("valortotalnota") or 0); por_os[k][1].append(str(nf.get("idnotafiscal")))
    for k, (v, ns) in sorted(por_os.items(), key=lambda t: -t[1][0]):
        print(f"KESSYA O.S. {k[1]} · loja {k[0]} · notas {', '.join(ns)} · R$ {v:,.2f} · cotação {os_info[k].get('cot')}{'  ← 6.444' if abs(v - 6444) < 1 else ''}")
    print(f"GRAZIELE 11/12 agora: venda R$ {tot['venda']:,.2f} · devolução R$ {tot['devolucao']:,.2f} · líquido R$ {tot['venda'] - tot['devolucao']:,.2f}")
    # O.S. de outras operadoras/vazio com nota de 6.444 em qualquer dia de 11 a 12/12
