"""Diagnóstico (só leitura): cotações e O.S. de UM código de cliente na conversão por cotação. Nunca imprime nome/telefone."""
import os, collections, httpx
from datetime import datetime, timedelta, timezone
import movere_api as ma
import conversao_cotacoes as cc
from varejo_filtros import LOJAS_VAREJO
CLI = os.environ.get("CLIENTE", "237504")
hoje = datetime.now(timezone(timedelta(hours=-4))).date(); ini = hoje - timedelta(days=62)
SU = cc.SUPABASE_URL; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli); cad = cc.cadastro(cli, tok); nomes = cc.grupos_carro(cli, tok)
    todas = [str(l) for l in ma.lojas(cli, tok)]
    print("lojas da API:", todas)
    ab = cc.buscar(cli, tok, todas, [(5, ini, hoje)]); oss = cc.buscar(cli, tok, todas, [(2, ini, hoje), (1, ini, hoje)])
    meu = lambda o: str((o.get("cliente") or {}).get("idclifor") or "") == CLI
    for nome, lst in (("COTAÇÃO ABERTA (status 5)", ab), ("O.S. (status 2/1)", oss)):
        for o in lst:
            if not meu(o): continue
            com = o.get("comercial") or {}
            print(f"{nome}: loja {o['_loja']}{'' if o['_loja'] in LOJAS_VAREJO else ' (FORA das 8 do Varejo)'} · status {o['_status']} · cotação {o.get('idcotacao') or 'SEM'} · O.S. {o.get('idorcamento') or ''}"
                  f" · criada {str(o.get('dtcriacaocotacao') or o.get('datacricaoos') or '')[:10]} · nota {str(o.get('dataemissaonf') or '')[:10]}"
                  f" · tipo preço {com.get('tipopreco')} · operador TV {'sim' if com.get('idoperador') else 'não'} · {o.get('descricaoentradaesaida') or ''}")
            for p in o.get("produtos") or []:
                m, s = cc.medida_segmento(p.get("descricao"))
                g = cad.get(str(p.get("codigo")))
                print(f"    item {p.get('codigo')} · {str(p.get('descricao') or '')[:60]} · qtd {p.get('quantidade')} · medida {m} {s} · grupo {nomes.get(g, g) if g is not None else 'FORA do cadastro de carro'}")
            c = str(o.get("idcotacao") or "")
            if c:
                r = cli.get(f"{SU}/rest/v1/conversao_cotacoes", params={"select": "cotacao,loja,dia,situacao,dia_venda,itens,atualizado_em", "cotacao": f"eq.{c}"}, headers=h).json()
                print("    NO BANCO:", r if r else "não está")
