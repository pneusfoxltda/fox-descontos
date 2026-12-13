"""Diagnóstico (só leitura) de UM cartão do Kommo: etapa, responsável, datas, valor, vendas no Movere pelo telefone, e se entrou na Validação.
Sem nome nem telefone do cliente (só números de cartão, nota, O.S. e os nomes das operadoras)."""
import os, httpx
from datetime import date, timedelta
import inteligencia_mercado as im, kommo_venda_ganha as kv, movere_api as ma
import conferir_vendas_movere as cv
LEAD = int(os.environ.get("LEAD") or 22643526)
OPS = {"294862": "Graziele", "299497": "Kessya", "286240": "Sabrina", "298172": "Ana Clara"}
with httpx.Client(timeout=120) as cli:
    k = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    l = k.pedir("GET", f"/leads/{LEAD}?with=contacts")
    users = {u["id"]: u.get("name") for u in k.todas("/users", "users")}
    pipes = k.pedir("GET", "/leads/pipelines")
    etapas = {s["id"]: f"{p['name']} › {s['name']}" for p in pipes["_embedded"]["pipelines"] for s in p["_embedded"]["statuses"]}
    print(f"CARTAO {LEAD} · etapa: {etapas.get(l.get('status_id'), l.get('status_id'))} · responsável: {users.get(l.get('responsible_user_id'))} · "
          f"criado {kv._dia(l.get('created_at'))} · fechado {kv._dia(l.get('closed_at'))} · valor (Venda) {l.get('price')} · "
          f"1ª…6ª Venda: {[d.isoformat() for d in sorted(kv.datas_vendas(l).values())]}")
    cids = [c["id"] for c in (l.get("_embedded") or {}).get("contacts") or []]
    tels = set().union(*im.telefones(k, cids).values()) if cids else set()
    print(f"   contatos {len(cids)} · telefones válidos {len(tels)}")
    # outros cartões do mesmo cliente
    outros = kv.cartoes_por_telefone(k, tels) if tels else []
    for c in sorted(outros, key=lambda c: c.get("created_at") or 0):
        print(f"   OUTRO CARTAO {c['id']} · {etapas.get(c.get('status_id'), c.get('status_id'))} · resp. {users.get(c.get('responsible_user_id'))} · criado {kv._dia(c.get('created_at'))}")
    # Validação
    ch = os.environ["SUPABASE_SERVICE_KEY"]
    ids = ",".join(str(x) for x in {LEAD, *[c["id"] for c in outros]})
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja,os,nota,dia,valor,operador_nome,validacao,situacao,lead_id,kommo_lead,kommo_situacao,kommo_erro&or=(lead_id.in.({ids}),kommo_lead.in.({ids}))",
                headers=cv._sb_headers(ch))
    for x in r.json():
        print("   VALIDACAO", x)
    if not r.json():
        print("   VALIDACAO: nenhuma venda da Validação ligada a esse cliente")
    # Vendas no Movere pelo telefone (desde 01/10)
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    ini, fim = date(2026, 10, 1), date.today()
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=lojas)
    os_op = {}
    for x in ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", ini - timedelta(days=30), fim, {"status": 2}, lojas_=lojas):
        o = x.get("orcamento") or x
        if o.get("idorcamento"):
            os_op[(str(x.get("_loja")), str(o["idorcamento"]))] = str((o.get("comercial") or {}).get("idoperador") or "")
    achou = 0
    for x in notas:
        nf = x.get("NF") or x
        cl = nf.get("Cliente") or {}
        if not (im.tels_validos(cl.get("fonecelular")) | im.tels_validos(cl.get("fonecom"))) & tels:
            continue
        achou += 1
        cm = nf.get("Comercial") or {}
        k2 = (str(x.get("_loja")), str(cm.get("idorcamento") or ""))
        op = os_op.get(k2, "")
        print(f"   VENDA MOVERE nota {nf.get('idnotafiscal')} · loja {k2[0]} · O.S. {k2[1]} · {ma._dia(nf.get('dtaemissao'))} · R$ {float(nf.get('valortotalnota') or 0):,.2f} · "
              f"{ma.tipo_nota(nf)} · tipo preço {cm.get('tipopreco')} · operador da O.S.: {OPS.get(op, op or 'vazio')}")
    print(f"   vendas no Movere com o telefone do cartão desde 01/10: {achou}")
