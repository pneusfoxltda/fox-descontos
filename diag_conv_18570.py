"""Diagnóstico (só leitura, TI 15/12/2026): por que a 185/70R14 aparece com 0 vendas na Análise de mercado?
Mostra as cotações (status 5) e as O.S./notas (status 2/1) do mês com 185/70R14 e as vendas pela nota (NotasFiscaisEmitidas).
Só números de cotação/O.S./nota, loja, dia, grupo e se tem operador do televendas (nunca nome nem telefone de cliente)."""
import json, collections
from datetime import date, datetime, timedelta, timezone
import httpx
import movere_api as ma
import conversao_cotacoes as cc
from varejo_filtros import LOJAS_VAREJO
MED = "185/70R14"
hoje = datetime.now(timezone(timedelta(hours=-4))).date()
ini = hoje.replace(day=1)
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli)
    cad = cc.cadastro(cli, tok)
    nomes = cc.grupos_carro(cli, tok)
    lojas = [lj for lj in ma.lojas(cli, tok) if str(lj) in LOJAS_VAREJO]
    ab = cc.buscar(cli, tok, lojas, [(5, ini, hoje)])
    oss = cc.buscar(cli, tok, lojas, [(2, ini, hoje), (1, ini, hoje)])
    def tem(o):
        return [p for p in (o.get("produtos") or []) if cc.medida_segmento(p.get("descricao"))[0] == MED]
    print(f"== Cotações abertas (status 5) de {ini:%d/%m} a {hoje:%d/%m} com {MED}:", sum(1 for o in ab if tem(o)))
    print("   grupos:", collections.Counter(nomes.get(cad.get(str(p.get("codigo"))), "fora do cadastro de carro") for o in ab for p in tem(o)).most_common())
    print(f"== O.S. (status 2 nota / 1 aberta) emitidas no período com {MED}:")
    for o in oss:
        ps = tem(o)
        if not ps: continue
        com = o.get("comercial") or {}
        print(f"  loja {o['_loja']} · O.S. {o.get('idorcamento')} · status {o['_status']} · cotação {o.get('idcotacao') or 'SEM cotação'}"
              f" · criada {str(o.get('dtcriacaocotacao') or '')[:10]} · nota {str(o.get('dataemissaonf') or '')[:10]}"
              f" · tipo preço {com.get('tipopreco')} · operador TV {'sim' if com.get('idoperador') else 'não'}"
              f" · {o.get('descricaoentradaesaida')} · grupos {[nomes.get(cad.get(str(p.get('codigo'))), 'fora') for p in ps]} · qtd {[p.get('quantidade') for p in ps]}")
    # cotações abertas cujo cliente pode ter comprado por outra O.S.
    print("== Resumo: O.S. com a medida e COM cotação:", sum(1 for o in oss if tem(o) and o.get("idcotacao")),
          "· SEM cotação:", sum(1 for o in oss if tem(o) and not o.get("idcotacao")))
