"""Diagnóstico (só leitura) · medida 185/65R15 (TI, 08/12/2026). Base: conferência profunda da seção 12 (TI, 07/12/2026: "os números estão literalmente corretos?").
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


MED = "185/65R15"
import re
RX = re.compile(r"185\s*/\s*65\s*R?\s*15", re.I)
# quem pediu a medida no Kommo, por período
dono = {}
for l in com:
    for c in l["compras"]:
        for i in c.get("_ids") or ():
            dono[i] = l
for p_, (a_, b_) in {"mes": (hoje.replace(day=1), hoje), "90d": (hoje - timedelta(days=89), hoje), "desde_0109": (im.INICIO, hoje)}.items():
    L = [l for l in com if a_ <= l["entrou"] <= b_ and MED in l["medidas"]]
    print(f"📏 {p_}: pediram {MED} no Kommo {len(L)} · receberam preço {sum(1 for l in L if l['cotou'])} · fecharam {sum(1 for l in L if l['fechou'])}")
    rec = sum(1 for l in L if (hoje - l["entrou"]).days <= 15)
    print(f"   desses, entraram nos últimos 15 dias: {rec}")

# notas de venda com operador do televendas que têm o pneu 185/65R15
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    brutas = ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", im.INICIO, hoje, lojas_=ma.lojas(c, tok))
os_por_chave = {(x.get("loja_cod"), x.get("os")): x for x in os_lista}
res = defaultdict(lambda: Counter())
for x in brutas:
    nf = x.get("NF") or x
    if ma.tipo_nota(nf) != "venda":
        continue
    o = os_por_chave.get((str(x.get("_loja") or ""), str((nf.get("Comercial") or {}).get("idorcamento") or "")))
    if not o or not o.get("op"):
        continue
    q = sum(float(p.get("quantidade") or 0) for p in nf.get("Produtos") or [] if RX.search(str(p.get("descricao") or "")))
    if not q:
        continue
    d = ma._dia(nf.get("dtaemissao"))
    m = d.strftime("%Y-%m")
    res[m]["notas"] += 1; res[m]["pneus"] += q
    l = dono.get(id(o))
    if l is None:
        res[m]["sem cartão com medida (está em 'sem cartão')"] += 1
    elif MED in l["medidas"]:
        res[m]["cartão que pediu 185/65R15"] += 1
    else:
        res[m]["cartão que pediu OUTRA medida"] += 1
print(f"\n🛞 Vendas do televendas (operador na O.S.) com pneu {MED}, por mês:")
for m in sorted(res):
    print(f"   {m}: {dict(res[m])}")
# os que pediram 185/65R15 neste mês e compraram outra coisa / nada
L = [l for l in com if l["entrou"] >= hoje.replace(day=1) and MED in l["medidas"]]
print(f"\nEste mês, quem pediu {MED}: perdas {Counter(im.tipo_perda(l) for l in L if l['cotou'] and not l['fechou'])}")
