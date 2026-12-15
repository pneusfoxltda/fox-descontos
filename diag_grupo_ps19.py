"""Diagnóstico (só leitura): cotações/O.S. com produto do grupo 20153 (PS 19+) e o nome dos itens desse grupo no cadastro. Sem dados de cliente."""
import collections
from datetime import datetime, timedelta, timezone
import httpx
import movere_api as ma
import conversao_cotacoes as cc
from varejo_filtros import LOJAS_VAREJO
G = "20153"
hoje = datetime.now(timezone(timedelta(hours=-4))).date(); ini = hoje - timedelta(days=62)
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli); cad = cc.cadastro(cli, tok); nomes = cc.grupos_carro(cli, tok)
    print("GRUPOS de carro:", sorted(nomes.items()))
    lojas = [lj for lj in ma.lojas(cli, tok) if str(lj) in LOJAS_VAREJO]
    tudo = cc.buscar(cli, tok, lojas, [(5, ini, hoje), (2, ini, hoje), (1, ini, hoje)])
    for o in tudo:
        for p in o.get("produtos") or []:
            if cad.get(str(p.get("codigo"))) == G:
                print(f"ACHEI: loja {LOJAS_VAREJO.get(o['_loja'])} · status {o['_status']} · cotação {o.get('idcotacao')} · O.S. {o.get('idorcamento') or ''}"
                      f" · criada {str(o.get('dtcriacaocotacao') or '')[:10]} · item {p.get('codigo')} · {p.get('descricao')} · fab {p.get('codFabricacao')} · qtd {p.get('quantidade')}")
    print("ITENS DO GRUPO no cadastro:", sum(1 for g in cad.values() if g == G))
