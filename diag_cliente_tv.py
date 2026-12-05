"""Diagnóstico (só leitura, TI 05/12/2026): venda de alguém do ATACADO para um cliente com cotação do televendas conta no Televendas?
Cliente pelo código (CLIENTE). Registro público: só nº de nota/O.S./cotação, loja, vendedor (funcionário), operador, tipo de preço e valor."""
import os
from datetime import date, timedelta
import httpx
import movere_api as ma
import televendas_api as tv
from televendas_config import OPERADORES
from resultados_atacado import da_equipe, apelido

CLI = os.environ.get("CLIENTE", "328219").strip()
fim = date.today(); ini = fim - timedelta(days=40)
with httpx.Client(timeout=180) as c:
    tok = ma.login(c)
    lojas = ma.lojas(c, tok)
    notas = ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas)
    os_ = ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", ini - timedelta(days=30), fim, {"status": 2}, lojas_=lojas)
cods = {str(k) for k in OPERADORES} if isinstance(OPERADORES, dict) else {str(o.get("codigo")) for o in OPERADORES}
nome_op = {str(o["codigo"]): o["nome"] for o in OPERADORES}
os_op = tv.operador_das_os(os_, cods)
todas = {}
for x in os_:
    o = x.get("orcamento") or x
    todas[tv.chave_os(x.get("_loja"), o.get("idorcamento"))] = o
print(f"operadores do painel: {len(cods)} · notas lidas: {len(notas)} · O.S.: {len(os_)}")
achou = 0
for x in notas:
    nf = x.get("NF") or x
    if str((nf.get("Cliente") or {}).get("idclifor") or "").strip() != CLI:
        continue
    achou += 1
    cm = nf.get("Comercial") or {}
    k = tv.chave_os(x.get("_loja"), cm.get("idorcamento"))
    o = todas.get(k) or {}
    ocm = o.get("comercial") or {}
    op = os_op.get(k)
    print(f"NOTA {nf.get('idnotafiscal')} · {str(nf.get('dtaemissao'))[:10]} · loja {x.get('_loja')} · {ma.tipo_nota(nf)} · "
          f"R$ {float(nf.get('valortotalnota') or 0):.2f} · tipo de preço {cm.get('tipopreco')} · vendedor {apelido(cm.get('nomevendedor')) or cm.get('nomevendedor')}"
          f" (Atacado? {'sim' if da_equipe(cm.get('nomevendedor')) else 'não'}) · O.S. {cm.get('idorcamento')} · cotação {o.get('idcotacao')} · "
          f"operador na O.S. {ocm.get('idoperador')} {nome_op.get(str(ocm.get('idoperador')), '')} · cancelada {ma.cancelada(nf)} · "
          f"CONTA NO TELEVENDAS: {'SIM (' + str(nome_op.get(op, op)) + ')' if op and not ma.cancelada(nf) else 'não'}")
print("notas do cliente:", achou)
# Quantas vendas da equipe do Atacado entram hoje no Televendas (40 dias)?
cont, val = 0, 0.0
for x in notas:
    nf = x.get("NF") or x
    cm = nf.get("Comercial") or {}
    op = os_op.get(tv.chave_os(x.get("_loja"), cm.get("idorcamento")))
    if op and da_equipe(cm.get("nomevendedor")) and ma.tipo_nota(nf) != "outra" and not ma.cancelada(nf):
        cont += 1; val += (1 if ma.tipo_nota(nf) == "venda" else -1) * float(nf.get("valortotalnota") or 0)
        print(f"   ATAC→TV nota {nf.get('idnotafiscal')} · {str(nf.get('dtaemissao'))[:10]} · {apelido(cm.get('nomevendedor'))} · operador {nome_op.get(op, op)} · tipo {cm.get('tipopreco')} · R$ {float(nf.get('valortotalnota') or 0):.2f}")
print(f"TOTAL vendas da equipe do Atacado contadas no Televendas (40 dias): {cont} · R$ {val:.2f}")
