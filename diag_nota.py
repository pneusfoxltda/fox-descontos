"""diag_nota.py · Só LEITURA (TI, 08/12/2026): por que a nota NOTA não conta? Acha a nota na API, a O.S. dela, o operador, e
confere o que o painel do Televendas gravou no dia. Só números (nada de nome nem telefone)."""
import os, sys
from datetime import date, timedelta, datetime
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import movere_api as ma
import televendas_api as tv
import televendas_config as tc
import conferir_vendas_movere as cv

NOTA = os.environ.get("NOTA", "398381")
OPS = {o["codigo"]: o["nome"] for o in tc.OPERADORES}
hoje = datetime.now(cv.TZ_LOJA).date()
ini = date(2026, 11, 1)
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    lj = ma.lojas(c, tok)
    notas = ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", ini, hoje, lojas_=lj)
    achou = [x for x in notas if str((x.get("NF") or x).get("idnotafiscal") or "").strip() == NOTA]
    print(f"🔎 Nota {NOTA}: achada {len(achou)} vez(es) em {len(notas)} notas de 01/11 a hoje")
    for x in achou:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        d = ma._dia(nf.get("dtaemissao"))
        print(f"   loja {x.get('_loja')} · emissão {d} · tipo {ma.tipo_nota(nf)} · cancelada {ma.cancelada(nf)} · valor {nf.get('valortotalnota')} · "
              f"descrição '{nf.get('descricaoentradaesaida')}' · O.S. {cm.get('idorcamento')} · tipopreco {cm.get('tipopreco')} · campos Comercial {sorted(cm.keys())}")
        print(f"   chaves do registro: {sorted(x.keys())} · chaves NF: {sorted(k for k in nf.keys())}")
        for nome in ("Produtos", "produtos", "Itens", "itens"):
            for onde, d in (("NF", nf), ("raiz", x)):
                v = d.get(nome)
                if v is not None:
                    it = (v[0] if isinstance(v, list) and v else v)
                    print(f"   {onde}.{nome}: tipo {type(v).__name__} · {len(v) if hasattr(v, '__len__') else ''} · chaves do 1º: {sorted(it.keys()) if isinstance(it, dict) else it}")
                    if isinstance(it, dict):
                        print(f"      descrições: {[str(i.get('descricao') or i.get('descricaoproduto') or i.get('nome') or '')[:60] for i in (v if isinstance(v, list) else [v])][:5]}")
        os_num = str(cm.get("idorcamento") or "")
        for st in (2, 1, 3, 4, 0):
            try:
                oo = ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", d - timedelta(days=60), hoje, {"status": st}, lojas_=[x.get("_loja")])
            except Exception as e:
                print(f"   status {st}: erro {type(e).__name__}"); continue
            for y in oo:
                o = y.get("orcamento") or y
                if str(o.get("idorcamento") or "") == os_num:
                    cmo = o.get("comercial") or {}
                    op = str(cmo.get("idoperador") or "")
                    print(f"   📋 O.S. {os_num} status {st}: idoperador {op or '(vazio)'} {OPS.get(op, '')} · cotação {o.get('idcotacao')} · "
                          f"criada {o.get('datacricaoos')} · emissão NF {o.get('dataemissaonf')} · valor {o.get('valortotalorcamento')}")
                    print(f"      campos comercial: { {k: v for k, v in cmo.items() if 'oper' in k.lower() or 'vend' in k.lower()} if False else sorted(cmo.keys()) }")
                    print(f"      operador/vendedor: { {k: v for k, v in cmo.items() if any(s in k.lower() for s in ('oper', 'vend'))} }")
        # o painel: o que a regra do televendas_api faria com essa nota
        os_ = ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", d - timedelta(days=30), d, {"status": 2}, lojas_=lj)
        os_op = tv.operador_das_os(os_, set(OPS))
        k = tv.chave_os(x.get("_loja"), os_num)
        print(f"   painel: O.S. lida pelo painel (status 2, de {d - timedelta(days=30)} a {d}): {'sim' if k in os_op else 'NÃO'} · operador {OPS.get(os_op.get(k), '-')}")
        m = tv.montar([x], os_op, [d])
        print(f"   painel: a nota entraria como {[(kk, round(v['valor'], 2)) for kk, v in m.items()]}")
        # o que está gravado no banco no dia
        chave = os.environ.get("SUPABASE_SERVICE_KEY", "")
        h = {"apikey": chave, "Authorization": "Bearer " + chave}
        r = c.get(f"{cv.SUPABASE_URL}/rest/v1/vendas_televendas?data_ref=eq.{d}&select=operador_codigo,valor_venda,qtd_clientes", headers=h)
        print(f"   banco vendas_televendas {d}: {r.json() if r.status_code == 200 else r.status_code}")
        r = c.get(f"{cv.SUPABASE_URL}/rest/v1/vendas_televendas_clientes?data_ref=eq.{d}&select=operador_codigo,vlr_venda", headers=h)
        if r.status_code == 200:
            soma = {}
            for z in r.json():
                soma[z["operador_codigo"]] = round(soma.get(z["operador_codigo"], 0) + float(z["vlr_venda"] or 0), 2)
            print(f"   banco itens do dia por operador: {soma}")
