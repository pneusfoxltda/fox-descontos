"""Diagnóstico (só leitura): vendas do televendas pela API (O.S. com operador) que o BI não tem. Produtos, loja e tipo de preço.
Sem nome nem telefone de cliente."""
import os, collections, httpx
from datetime import date
import movere_api as ma, televendas_api as ta, varejo_filtros as vf
from televendas_config import OPERADORES
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
with httpx.Client(timeout=180) as cli:
    rows = cli.get(f"{SU}/rest/v1/conferencia_bi", params={"select": "grupo,ate,api,bi,motivos", "sistema": "eq.televendas", "mes": "eq.2026-12-01"}, headers=h).json()
    fora_bi = {}
    for r in rows:
        print("GRUPO", r["grupo"], "até", r["ate"], "API", r["api"], "BI", r["bi"])
        for m in r["motivos"]:
            if "não foi para o BI" in m.get("motivo", ""):
                for n in str(m.get("nota") or "").split(", "):
                    fora_bi[n] = (r["grupo"], m.get("dia"), m.get("valor") or m.get("api"))
    print("NOTAS 'não foi para o BI':", len(fora_bi))
    tok = ma.login(cli)
    ini, fim = date(2026, 12, 1), date(2026, 12, 19)
    notas, os_ = ta.buscar(cli, tok, ini, fim)
    os_op = ta.operador_das_os(os_, {o["codigo"] for o in OPERADORES})
    nomes_lojas = {str(l.get("codigo") or l.get("id") or l.get("codigoLoja")): (l.get("nome") or l.get("descricao") or l.get("fantasia")) for l in ma.lojas(cli, tok)} if True else {}
    tot = collections.Counter(); val = collections.Counter(); exemplos = collections.defaultdict(list)
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        op = os_op.get(ta.chave_os(x.get("_loja"), cm.get("idorcamento")))
        if not op or ma.tipo_nota(nf) != "venda":
            continue
        nota = str(nf.get("idnotafiscal") or nf.get("numeronota") or "")
        prods = nf.get("Produtos") or []
        cam = [p for p in prods if vf.eh_caminhao(p.get("descricao"))]
        loja = str(x.get("_loja"))
        fora_loja = loja not in vf.LOJAS_VAREJO
        tp = str(cm.get("tipopreco") or "")
        chave = ("caminhão" if cam else "") + (" loja fora do varejo" if fora_loja else "") + ("" if tp in ("1", "11") else f" tipo {tp}")
        chave = chave.strip() or "normal"
        v = float(nf.get("valortotalnota") or 0)
        nobi = nota in fora_bi
        tot[(chave, nobi)] += 1; val[(chave, nobi)] += v
        if (cam or fora_loja or tp not in ("1", "11")) and len(exemplos[chave]) < 12:
            exemplos[chave].append(f"nota {nota} · loja {loja} {vf.LOJAS_VAREJO.get(loja, '')} · dia {ma._dia(nf.get('dtaemissao'))} · tipo {tp} · R$ {v:,.2f} · {'NÃO está no BI' if nobi else 'está no BI'} · itens: " + " | ".join(str(p.get('descricao'))[:50] for p in prods[:4]))
    print("RESUMO (tipo, falta no BI) → quantas notas, valor")
    for (c, nb), n in sorted(tot.items()):
        print(f"   {c:40} {'FALTA NO BI' if nb else 'no BI      '} {n:5} R$ {val[(c, nb)]:>12,.2f}")
    for c, ex in exemplos.items():
        print("EXEMPLOS", c)
        for e in ex: print("    ", e)
    alvo = [x for x in notas if str((x.get("NF") or x).get("idnotafiscal") or (x.get("NF") or x).get("numeronota")) == "83514"]
    for x in alvo:
        nf = x.get("NF") or x; cm = nf.get("Comercial") or {}
        print("NOTA 83514 loja", x.get("_loja"), "tipopreco", cm.get("tipopreco"), "O.S.", cm.get("idorcamento"), "operador", os_op.get(ta.chave_os(x.get("_loja"), cm.get("idorcamento"))))
        for p in nf.get("Produtos") or []: print("    item", p.get("codigo"), str(p.get("descricao"))[:70], p.get("quantidade"), p.get("valortotalitem"), "caminhão" if vf.eh_caminhao(p.get("descricao")) else "")
