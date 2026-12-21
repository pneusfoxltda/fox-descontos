"""Diag 91 (só leitura): vendas de um dia (padrão 19/12/2026) nas lojas × televendas × Validação. Só contagens e totais."""
import os, httpx
from collections import Counter, defaultdict
from datetime import date, timedelta
import movere_api as ma, televendas_api as ta, conferir_vendas_movere as cv
from televendas_config import OPERADORES
DIA = date.fromisoformat(os.environ.get("DIA") or "2026-12-19")
with httpx.Client(timeout=180) as cli:
    tok = ma.login(cli)
    notas, os_ = ta.buscar(cli, tok, DIA, DIA)
    nomes = {str(l.get("codigo") or l.get("codigoLoja") or ""): str(l.get("nome") or l.get("nomeFantasia") or "") for l in (ma.lojas(cli, tok) or []) if isinstance(l, dict)}
    por_loja, tipos = defaultdict(lambda: [0, 0.0]), Counter()
    for x in notas:
        nf = x.get("NF") or x
        t = ma.tipo_nota(nf); tipos[t] += 1
        if t == "venda" and ma._dia(nf.get("dtaemissao")) == DIA:
            r = por_loja[str(x.get("_loja"))]; r[0] += 1; r[1] += float(nf.get("valortotalnota") or 0)
    print(f"📅 {DIA:%d/%m/%Y}: notas lidas {len(notas)} · tipos {dict(tipos)}")
    for lj, (n, v) in sorted(por_loja.items(), key=lambda kv: -kv[1][1]):
        print(f"   loja {lj} {nomes.get(lj, '')[:22]:22} vendas {n:4} · R$ {v:>12,.2f}")
    os_op = ta.operador_das_os(os_, {o["codigo"] for o in OPERADORES})
    dados = ta.montar(notas, os_op, [DIA])
    print(f"🎧 O.S. com operador do televendas (lidas 10 dias antes): {len(os_op)}")
    for op in OPERADORES:
        r = dados.get((DIA.isoformat(), op["codigo"]))
        print(f"   {op['nome']:16} R$ {(r or {}).get('valor', 0):>12,.2f} · clientes {len({k[0] for k in (r or {}).get('itens', {})})}")
    # O.S. de 19/12 com qualquer operador × sem operador
    com_op = sem_op = 0
    todos_op = {}
    for x in os_:
        o = x.get("orcamento") or x
        todos_op[ta.chave_os(x.get("_loja"), o.get("idorcamento"))] = str((o.get("comercial") or {}).get("idoperador") or "")
    for x in notas:
        nf = x.get("NF") or x
        if ma.tipo_nota(nf) != "venda" or ma._dia(nf.get("dtaemissao")) != DIA:
            continue
        op = todos_op.get(ta.chave_os(x.get("_loja"), (nf.get("Comercial") or {}).get("idorcamento")))
        if op and op not in ("0", "None"):
            com_op += 1
        else:
            sem_op += 1
    print(f"🧾 vendas do dia com algum operador na O.S.: {com_op} · sem operador: {sem_op}")
    chave = os.environ["SUPABASE_SERVICE_KEY"]
    h = cv._sb_headers(chave)
    v = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=situacao,validacao,valor,operador_nome,achado_em&dia=eq.{DIA}", headers=h).json()
    print(f"✅ Validação com venda em {DIA:%d/%m}: {len(v)} linha(s) · " + str(Counter((x['situacao'], x['validacao']) for x in v)))
    for x in v:
        print(f"   {x['situacao']:9} {x['validacao']:9} {x['operador_nome'] or '':16} R$ {float(x['valor'] or 0):>10,.2f} · achado {x['achado_em'][:16]}")
    p = cli.get(f"{cv.SUPABASE_URL}/rest/v1/vendas_televendas?select=operador_nome,valor_venda,qtd_clientes,atualizado_em&data_ref=eq.{DIA}", headers=h).json()
    print(f"📊 Painel do televendas em {DIA:%d/%m}: " + " · ".join(f"{x['operador_nome']} R$ {float(x['valor_venda']):,.2f} ({x['qtd_clientes']} cli)" for x in p))
