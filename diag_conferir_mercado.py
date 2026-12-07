"""Diagnóstico (só leitura) · conferência profunda da seção 12 (TI, 07/12/2026: "os números estão literalmente corretos?").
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

# ── Notas da API (a mesma base do painel do Televendas) ──
t0 = time.time()
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    lj = ma.lojas(c, tok)
    brutas = ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", im.INICIO, hoje, lojas_=lj)
notas = []
for x in brutas:
    nf = x.get("NF") or x
    notas.append({"loja": str(x.get("_loja") or ""), "nf": str(nf.get("idnotafiscal") or "").strip(),
                  "os": str((nf.get("Comercial") or {}).get("idorcamento") or ""), "dia": ma._dia(nf.get("dtaemissao")),
                  "tipo": ma.tipo_nota(nf), "cancelada": ma.cancelada(nf), "valor": float(nf.get("valortotalnota") or 0)})
del brutas
print(f"🧾 Notas da API desde 01/09: {len(notas)} ({time.time() - t0:.0f}s) · tipos {dict(Counter(n['tipo'] for n in notas))} · canceladas {sum(n['cancelada'] for n in notas)}")
por_os = defaultdict(list)
for n in notas:
    if n["os"]:
        por_os[(n["loja"], n["os"])].append(n)
canc_nf = {n["nf"] for n in notas if n["cancelada"]}
venda_nf = {n["nf"] for n in notas if n["tipo"] == "venda"}

# 1. O.S. repetida na lista
ch = Counter((x.get("loja_cod"), x.get("os"), x.get("aberta")) for x in os_lista)
rep = {k_: n for k_, n in ch.items() if n > 1}
ch2 = Counter((x.get("loja_cod"), x.get("os")) for x in os_lista)
print(f"\n1) O.S. repetida na lista: {len(rep)} O.S. aparecem mais de 1 vez (mesmo status) · {sum(1 for n in ch2.values() if n > 1)} em 2 status (aberta e com nota)")
if rep:
    print(f"   valor a mais por repetição: {R(sum((n - 1) * next(x['valor'] for x in os_lista if (x.get('loja_cod'), x.get('os'), x.get('aberta')) == k_) for k_, n in rep.items()))}")

# 2. O.S. com nota × notas da API
st = Counter(); dif = []
for x in os_lista:
    if x.get("aberta"):
        st["aberta"] += 1; continue
    ns = por_os.get((x.get("loja_cod"), x.get("os")), [])
    vs = [n for n in ns if n["tipo"] == "venda"]
    if vs:
        st["com nota de venda válida"] += 1
        dif.append(x["valor"] - sum(n["valor"] for n in vs))
    elif any(n["cancelada"] for n in ns):
        st["só nota CANCELADA"] += 1
    elif ns:
        st["nota de outro tipo"] += 1
    else:
        st["nota não achada na API"] += 1
print(f"\n2) O.S. com status 'com nota' × notas: {dict(st)}")
if dif:
    dif.sort()
    print(f"   valor da O.S. − valor da nota: soma {R(sum(dif))} · iguais (±R$1) {sum(1 for d in dif if abs(d) <= 1)} de {len(dif)} · mediana {dif[len(dif)//2]:.2f}")

# 3. Painel do Televendas (notas de venda − devoluções, operador pela O.S.) × O.S. com operador
os_op = {(x.get("loja_cod"), x.get("os")) for x in os_lista if x.get("op") and not x.get("aberta")}
painel, osv = defaultdict(float), defaultdict(float)
for n in notas:
    if (n["loja"], n["os"]) in os_op and n["tipo"] in ("venda", "devolucao") and n["dia"]:
        painel[mes(n["dia"])] += n["valor"] if n["tipo"] == "venda" else -n["valor"]
for x in os_lista:
    if x.get("op") and not x.get("aberta"):
        osv[mes(x["dia"])] += x["valor"]
print("\n3) Vendas com operador do televendas, por mês: notas da API (como o painel) × O.S. (como a seção 12)")
for m in sorted(set(painel) | set(osv)):
    print(f"   {m}: notas {R(painel[m])} · O.S. {R(osv[m])} · diferença {R(osv[m] - painel[m])}")
print(f"   tipos de nota tratados como devolução: {Counter(n['tipo'] for n in notas)}")

# 4. Para onde foi cada O.S. com operador
cont = Counter(); val = defaultdict(float)
ids_cont = set()
for l in com:
    for cp in l["compras"]:
        for o in cp.get("os") or []:
            ids_cont.add(o)
sc_ids = {id(v) for v in sc}
sc_os = {(v["os"], v["dia"]) for v in sc}
for x in os_lista:
    if not x.get("op") or x["dia"] < im.INICIO:
        continue
    if (x.get("os"), x["dia"]) in sc_os:
        g = "sem cartão"
    elif id(x) in contadas:
        g = "ligada e contada num cartão"
    elif id(x) in ligadas:
        g = "ligada a cartão mas NÃO contada (antes da entrada no Kommo)"
    else:
        g = "??? sem destino"
    cont[g] += 1; val[g] += x["valor"]
print("\n4) O.S. com operador desde 01/09 (todas devem ter destino):")
for g, n in cont.most_common():
    print(f"   {g}: {n} · {R(val[g])}")

# 5. A mesma venda contada em mais de 1 cartão
dono = defaultdict(set); valv = {}
for l in com:
    for cp in l["compras"]:
        chaves = [("os", o) for o in cp.get("os") or []] + [("nf", n) for n in cp.get("notas") or []]
        for kk in chaves:
            dono[kk].add(l["id"]); valv[kk] = cp["valor"]
multi = {kk: s for kk, s in dono.items() if len(s) > 1}
cart = set().union(*multi.values()) if multi else set()
print(f"\n5) Mesma O.S./nota contada em mais de 1 cartão: {len(multi)} vendas · {len(cart)} cartões envolvidos · até {Counter(len(s) for s in multi.values()).most_common(3)} cartões por venda")
so_por_ela = [l for l in com if l["fechou"] and l["id"] in cart and all(any(len(dono[kk]) > 1 for kk in [("os", o) for o in cp.get("os") or []] + [("nf", n) for n in cp.get("notas") or []]) for cp in l["compras"])]
print(f"   cartões que só 'fecharam' com uma venda dividida com outro cartão: {len(so_por_ela)} · valor somado a mais: {R(sum(valv[kk] * (len(s) - 1) for kk, s in multi.items()))}")
mesmo_tel = sum(1 for kk, s in multi.items() if len({frozenset(next(l for l in com if l['id'] == i)['tels']) for i in s}) == 1)
print(f"   dessas, com o mesmo telefone nos cartões (cliente com 2+ cartões no Kommo): {mesmo_tel}")

# 6. Canceladas e devoluções nas vendas contadas
cc = Counter(); cv_ = 0.0
for l in com:
    for cp in l["compras"]:
        nfs = cp.get("notas") or []
        if nfs and all(n in canc_nf for n in nfs):
            cc["venda só com nota cancelada"] += 1; cv_ += cp["valor"]
        elif nfs and not any(n in venda_nf for n in nfs):
            cc["nota que não é venda válida na API"] += 1
        elif not nfs:
            cc["sem nº de nota (O.S. aberta ou nota não veio)"] += 1
        else:
            cc["nota de venda válida"] += 1
print(f"\n6) Vendas contadas nos cartões (por nota): {dict(cc)} · valor das só canceladas {R(cv_)}")
sccan = Counter()
for v in sc:
    ns = por_os.get((next((x.get('loja_cod') for x in os_lista if x.get('os') == v['os'] and x['dia'] == v['dia']), ''), v['os']), [])
    sccan["aberta" if v["aberta"] else "válida" if any(n["tipo"] == "venda" for n in ns) else "cancelada" if any(n["cancelada"] for n in ns) else "outra/não achada"] += 1
print(f"   sem cartão por situação da nota: {dict(sccan)}")

# 7. Regras básicas
antes = sum(1 for l in com for cp in l["compras"] if cp["dia"] < l["entrou"])
zero = sum(1 for l in com for cp in l["compras"] if cp["valor"] <= 0)
print(f"\n7) Venda antes da entrada no Kommo contada: {antes} · venda com valor zero/negativo contada: {zero}")
print(f"   O.S. abertas com operador: {sum(1 for x in os_lista if x.get('op') and x.get('aberta'))} · mais antiga {min((x['dia'] for x in os_lista if x.get('aberta')), default=None)}")
