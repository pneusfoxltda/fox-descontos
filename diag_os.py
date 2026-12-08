"""Diagnóstico (só leitura) · O.S. 105656 e 950760 (TI, 08/12/2026). Base: conferência profunda da seção 12 (TI, 07/12/2026: "os números estão literalmente corretos?").
Roda o mesmo caminho do robô (sem gravar) e confere contra as NOTAS da API do Movere (a mesma base do painel do Televendas):
O.S. repetida · venda contada em 2 cartões · cancelada · devolução · O.S. sem nota · valor O.S. × nota · painel do Televendas por mês.
Registro público: só contagens e valores somados."""
import os, sys, time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inteligencia_mercado as im
import conferir_vendas_movere as cv
import movere_api as ma
import televendas_config as tc

R = lambda v: f"R$ {v:,.0f}".replace(",", ".")
def mes(d): return d.strftime("%Y-%m")

import movere_api as _ma
ALVO = set(os.environ.get("ALVO", "105656,950760").split(","))
CLI = {"279047", "332601", "305106", "315671"}   # 4 vendas de PARINTINS 185/65R15 do print do TI (08/12/2026), pelo código do cliente
CAP = {"os": [], "nf": []}
_orig = _ma.buscar_paralelo
def _spy(c, tok, rota, *a, **k):
    r = _orig(c, tok, rota, *a, **k)
    st = (a[2] if len(a) > 2 else k.get("extra") or {}) or {}
    for x in r:
        if "ConsultaOrcamentos" in rota:
            o = x.get("orcamento") or x
            if str(o.get("idorcamento")) in ALVO or str(o.get("idcotacao")) in ALVO or str((o.get("cliente") or {}).get("idclifor")) in CLI:
                CAP["os"].append((dict(st), x))
        elif "NotasFiscais" in rota:
            nf = x.get("NF") or x
            if str((nf.get("Comercial") or {}).get("idorcamento")) in ALVO or str(nf.get("idnotafiscal")) in ALVO or str((nf.get("Cliente") or {}).get("idclifor")) in CLI:
                CAP["nf"].append(x)
    return r
_ma.buscar_paralelo = _spy
hoje = datetime.now(cv.TZ_LOJA).date()
seg = {n: os.environ.get(n, "") for n in ("KOMMO_TOKEN", "ANALYTICS_LOGIN", "ANALYTICS_SENHA", "SUPABASE_SERVICE_KEY")}
chave = seg["SUPABASE_SERVICE_KEY"]
OPS = {o["codigo"] for o in tc.OPERADORES}
with httpx.Client(timeout=180) as cli:
    conv = im.ler_conversas(cli, chave)
    k = im.Kommo(cli, seg["KOMMO_TOKEN"])
    brutos = k.todas(f"/leads?filter%5Bcreated_at%5D%5Bfrom%5D={im._ts(im.INICIO)}&with=contacts,loss_reason", "leads")
    try:
        marc = im.marcacoes_preco(k, im.INICIO)
    except Exception:
        marc = {}
    leads = []
    for l in brutos:
        c = conv.get(l["id"])
        prod, segc = im._campo(l, im.C_PRODUTOS), im._campo(l, im.C_SEGMENTO)
        p = im.preenchimento(prod, segc, c)
        if p:
            prod, segc = p["produtos"], p["segmento"]
        meds = im.medidas_do_lead(prod, c)
        leads.append({"id": l["id"], "loja": im.LOJAS.get(str(im._campo(l, im.C_LOJA) or ""), im.SEM_LOJA), "entrou": im._dia(l.get("created_at")),
                      "medidas": meds, "segs": im.segmentos_por_medida(meds, segc, c), "cotou": any(im._campo(l, f) for f in im.C_COTOU),
                      "fechou": False, "compras": [], "motivo": None, "conversa": bool(c), "categorias": [], "sem_estoque": False,
                      "preco_em": max([x for x in (im._dt((c or {}).get("preco_em")), marc.get(l["id"])) if x], default=None),
                      "cli_ult": None, "frases": [], "_cids": [x["id"] for x in (l.get("_embedded") or {}).get("contacts") or []]})
    com = [l for l in leads if l["medidas"]]
    tel = im.telefones(k, {c for l in leads for c in l["_cids"]})
    for l in leads:
        l["tels"] = set().union(*[tel.get(c, set()) for c in l.pop("_cids")] or [set()])
    cot_tel, v_tel, v_cod, tel_por_cod = im.ler_analytics(cli, seg, im.INICIO - timedelta(days=1), hoje)
    os_lista = im.ler_os(im.INICIO, hoje)
    print("canceladas tiradas do BI:", im.tirar_canceladas(v_tel, v_cod))
    ligadas = im.cruzar(com, cot_tel, v_tel, v_cod, tel_por_cod, os_lista)
    print("vendas repetidas em 2+ cartões tiradas:", im.uma_venda_por_cartao(com))
    contadas = {i for l in com for c in l["compras"] for i in c.get("_ids") or ()}
    tk = set().union(*[l["tels"] for l in leads] or [set()])
    sc = im.vendas_sem_cartao(os_lista, ligadas, tk, {n for t in tk for _, n in cot_tel.get(t, [])}, im.COT_TV, contadas)
    print("sem cartão por origem:", dict(Counter(v["origem"] for v in sc)))
    for p_, (a_, b_) in {"mes": (hoje.replace(day=1), hoje), "90d": (hoje - timedelta(days=89), hoje), "desde_0109": (im.INICIO, hoje)}.items():
        g = im.montar(leads, a_, b_)["geral"]; s_ = im.resumo_sem_cartao(sc, a_, b_)
        print(f"📊 {p_}: procuras {g['procuras']} · cotações {g['cotacoes']} · fechadas {g['fechadas']} · vendas {g['vendas']} · {R(g['faturamento'])} · conv. cotação {g['conv_cotacao']} · sem cartão {s_['vendas']} {R(s_['valor'])}")
print(f"\n=== Base: {len(leads)} cartões · {len(com)} com medida · {sum(l['fechou'] for l in com)} fecharam · {len(os_lista)} O.S. · {len(sc)} sem cartão")



leads_tel = defaultdict(list)
for l in leads:
    for t in l["tels"]:
        leads_tel[t].append(l)
cot_dono = defaultdict(list)
for t, cs in cot_tel.items():
    for d, n in cs:
        cot_dono[n].append(t)
def lead_txt(l):
    return (f"cartão {l['id']} · entrou {l['entrou']} · loja {l['loja']} · medidas {l['medidas']} · recebeu preço {l['cotou']} · "
            f"fechou {l['fechou']} · compras {[(str(c['dia']), round(c['valor'], 2), sorted(c['caminhos'])) for c in l['compras']]}")
print("\n================ ALVOS", ALVO)
for st, x in CAP["os"]:
    o = x.get("orcamento") or x
    cm = o.get("comercial") or {}
    cl = o.get("cliente") or {}
    tels = im.tels_validos(cl.get("fonecelular")) | im.tels_validos(cl.get("fonecom"))
    print(f"\n📋 O.S. {o.get('idorcamento')} · cliente {cl.get('idclifor')} · status {st.get('status')} · loja {x.get('_loja')} · cotação {o.get('idcotacao')} · operador {cm.get('idoperador')} {cm.get('nomeoperador')} · "
          f"vendedor {cm.get('nomevendedor')} · criada {o.get('datacricaoos')} · NF {o.get('dataemissaonf')} · valor {o.get('valortotalorcamento')} · descr {o.get('descricaoentradaesaida')}")
    print(f"   telefones do cadastro: {len(tels)} · batem com cartão do Kommo: {[lead_txt(l) for t in tels for l in leads_tel.get(t, [])]}")
    c = str(o.get("idcotacao") or "")
    print(f"   cotação {c} é do televendas (782403)? {c in im.COT_TV} · telefones da cotação batem com cartão: "
          f"{[lead_txt(l) for t in cot_dono.get(c, []) for l in leads_tel.get(t, [])]}")
    m = [y for y in os_lista if y.get("os") == str(o.get("idorcamento")) and y.get("loja_cod") == str(x.get("_loja"))]
    print(f"   na lista do robô: {len(m)} · {[{k: y[k] for k in ('dia', 'valor', 'op', 'aberta', 'nota')} for y in m]}")
    for y in m:
        print(f"   contada num cartão: {id(y) in contadas} · ligada a cartão: {id(y) in ligadas} · em 'sem cartão': {[v['origem'] for v in sc if v['os'] == y['os'] and v['dia'] == y['dia']]}")
        donos = [l for l in com if any(id(y) in (cc.get('_ids') or ()) for cc in l['compras'])]
        print(f"   cartão que ficou com ela: {[lead_txt(l) for l in donos]}")
for x in CAP["nf"]:
    nf = x.get("NF") or x
    cl = nf.get("Cliente") or {}
    tels = im.tels_validos(cl.get("fonecelular")) | im.tels_validos(cl.get("fonecom"))
    meds = [mm for p in nf.get("Produtos") or [] for mm in im.medidas(str(p.get("descricao") or ""))]
    print(f"\n🧾 Nota {nf.get('idnotafiscal')} · cliente {cl.get('idclifor')} · loja {x.get('_loja')} · O.S. {(nf.get('Comercial') or {}).get('idorcamento')} · emissão {nf.get('dtaemissao')} · tipo {_ma.tipo_nota(nf)} · "
          f"valor {nf.get('valortotalnota')} · medidas vendidas {meds} · telefones batem com cartão: {[lead_txt(l) for t in tels for l in leads_tel.get(t, [])]}")
    print(f"   nota no 742591 pelo telefone: {[ (str(v[0]), v[1]) for t in tels for v in v_tel.get(t, [])][:5]}")

print("\n📏 Cartões de Manaus que pediram 185/65R15 desde 01/11:", [lead_txt(l) for l in com if l["loja"] == "Manaus" and "185/65R15" in l["medidas"] and l["entrou"] >= date(2026, 11, 1)][:40])

# Campo Produtos vazio nos cartões desde 01/09 (TI, 08/12/2026: "muito cliente sem o produto")
cont = Counter()
for l in brutos:
    prod, segc = im._campo(l, im.C_PRODUTOS), im._campo(l, im.C_SEGMENTO)
    if prod:
        cont["Produtos preenchido"] += 1; continue
    c = conv.get(l["id"]) or {}
    ia = {str(x).split("|")[0] for x in c.get("medidas_ia") or []}
    if c.get("medidas"):
        cont["vazio · cliente escreveu a medida · " + ("Segmento já preenchido (o robô não mexe)" if segc else "robô preenche")] += 1
    elif len(ia) == 1:
        cont["vazio · medida só no orçamento da IA (1 medida)"] += 1
    elif len(ia) > 1:
        cont["vazio · orçamento da IA com 2+ medidas"] += 1
    elif c:
        cont["vazio · conversa lida, sem medida (foto, áudio, peça, serviço, não falou)"] += 1
    else:
        cont["vazio · conversa ainda não lida"] += 1
print(f"\n🗂️ Campo Produtos nos {len(brutos)} cartões desde 01/09:")
for k, n in cont.most_common():
    print(f"   {k}: {n}")
