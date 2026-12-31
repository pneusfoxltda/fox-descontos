"""
inteligencia_mercado.py · Robô da seção "12. Inteligência de mercado" (Estatísticas do televendas) · TI Fox Pneus, 06/12/2026
==============================================================================================================================
Todo dia à meia-noite de Porto Velho (TI, 07/12/2026; antes era sábado 7h). Responde: quais medidas cada loja mais procura, quanto vira venda e por que o resto
se perde. Lê:
  · Kommo (todos os funis, leads criados desde 01/09/2026): loja (campo 776466), Produtos (829923) e Segmento (829925),
    marcações de cotação (campos 2 e 3), motivo de perda (etapa e campo 783662);
  · mercado_conversas (SQL 49, gravado pela função kommo-mensagens: webhook + carga pelo Chrome): medidas do cliente,
    segmento, se recebeu preço, se sumiu, tipo de frase;
  · Movere: cotações do televendas pelo telefone (782403), vendas (742591, com o código do cliente) e as O.S. da API
    (ConsultaOrcamentos status 2 e 1: nº da cotação, código do cliente, operador do televendas).
Fechou = 3 caminhos (sempre pelos últimos 8 dígitos; telefones genéricos fora): 1 telefone na venda · 2 a cotação virou O.S.
· 3 o código do cliente aparece numa venda. Regra dos 60 dias (TI, 05/12/2026): a venda conta até 60 dias depois da entrada,
de uma cotação ou de outro lead do mesmo telefone; depois disso só com o operador do televendas na O.S.
Também preenche Produtos e Segmento nos cartões da semana que estão vazios (nunca sobrescreve; não mexe em mais nada).
Grava o resumo pronto em mercado_resumo (90d e desde_0109). Registro público: só contagens e medidas de pneu.
Segredos: KOMMO_TOKEN, SUPABASE_SERVICE_KEY, ANALYTICS_LOGIN, ANALYTICS_SENHA, MOVERE_API_*. Sem gravar: DRY_RUN=1.
Sem preencher o Kommo: PREENCHER_KOMMO=0.
"""
import os, re, sys, time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv
import mercado_conversas as mc

ROBO = "inteligencia_mercado"
DRY = os.environ.get("DRY_RUN") == "1"
PREENCHER = os.environ.get("PREENCHER_KOMMO", "1") != "0"
KOMMO = "https://foxpneusltda.kommo.com/api/v4"
INICIO = date(2026, 9, 1)
JANELA = 60                                   # dias que a venda conta depois da entrada / da cotação (TI, 05/12/2026)
C_PRODUTOS, C_SEGMENTO, C_LOJA, C_MOTIVO = 829923, 829925, 776466, 783662
C_COTOU = (586966, 798926)                    # "2 - Fez cotação" e "3 - Cotação criada pela IA"
GANHA, PERDIDA = 142, 143
SEGS = ("Liso", "Misto", "Lameiro")
NAO_ID = "Não identificado"
SEM_LOJA = "Sem loja"
LOJAS = {"Matriz - RO": "Matriz (Porto Velho)", "Porto Velho - RO": "Matriz (Porto Velho)", "Cauto Pvh - RO": "C.Auto Porto Velho",
         "Ariquemes - RO": "Ariquemes", "Ji-Paraná - RO": "Ji-Paraná", "Cacoal - RO": "Cacoal", "Vilhena - RO": "Vilhena",
         "Manaus - AM": "Manaus", "Rio Branco - AC": "Rio Branco"}
REL_COT, DASH_COT = 782403, 782276            # cotações do televendas (as mesmas do funil e das Ligações)
TIPOS = ["comprou_outro", "preco", "sem_estoque", "sem_interesse", "sumiu", "outros"]   # prioridade aprovada pelo TI (06/12/2026)
MOTIVO_TIPO = {
    "Comprou em outro local com valor mas acessível": "comprou_outro", "Fechou com outra empresa": "comprou_outro",
    "Preço": "preco", "Não conseguimos cobrir a concorrente": "preco",
    "Sem estoque": "sem_estoque", "Outros produtos": "sem_estoque",
    "Sem interesse agora!": "sem_interesse", "Cliente informou que não tem interesse": "sem_interesse",
    "Sem retorno: Cotação criada (follow up)": "sumiu", "Não respondeu": "sumiu", "Não respondeu as tentativas": "sumiu",
}
# Loja que vendeu (código do estabelecimento no Movere) → o mesmo nome do campo "Lojas" do Kommo (vendas sem cartão contam para a loja)
LOJA_MOVERE_KOMMO = {"1": "Matriz (Porto Velho)", "5": "Ji-Paraná", "6": "Cacoal", "8": "C.Auto Porto Velho", "9": "Vilhena",
                     "11": "Ariquemes", "101": "Rio Branco", "201": "Manaus"}
# Vendas com o operador do televendas na O.S. que não ligam a nenhum cartão do Kommo (TI, 07/12/2026): de onde vieram
ORIGENS_SEM_CARTAO = ["cartao_sem_medida", "cotacao_outro_tel", "inserido_validacao", "antes_do_cartao"]
DETALHES = {}
COT_TV = set()
NF_CANCELADAS, NF_VENDAS = set(), set()
NF_MEDS = defaultdict(Counter)                # nº da nota → medidas vendidas pelo "Item" do BI 742591 (a API às vezes traz "II E IPI EM GM")
CLI_MEDS = defaultdict(Counter)               # (código do cliente, dia) → idem, quando o BI não traz o nº da nota      # nº das notas canceladas / de venda válidas na API (conferência profunda, TI 07/12/2026)                                # todos os nºs de cotação do televendas (782403) lidos na rodada


# ── Regras (sem rede, testadas em tests/test_inteligencia_mercado.py) ─────────────────────────────────────────────────
RX_MED = [re.compile(r"(\d{3})\s*[/\sxX-]\s*(\d{2})\s*(?:[/\s-]\s*)?(?:z?r)\s*-?\s*(\d{2}(?:[.,]5)?)", re.I),
          re.compile(r"(\d{3})\s*/\s*(\d{2})\s*[/-]\s*(\d{2}(?:[.,]5)?)"),
          re.compile(r"(?<![\d/])(\d{3})\s*/\s*(\d{2})\s+(\d{2}(?:[.,]5)?)(?![\d/,.])")]   # "185/65 15" (TI, 08/12/2026)


def medidas(texto) -> list:
    """Medidas de pneu num texto, no formato 175/70R14 (caminhão 295/80R22.5), na ordem em que aparecem."""
    out = []
    for rx in RX_MED:
        for m in rx.finditer(str(texto or "")):
            l, p, a = int(m.group(1)), int(m.group(2)), m.group(3).replace(",", ".")
            if 135 <= l <= 335 and 25 <= p <= 85 and 12 <= float(a) <= 24:
                v = f"{l}/{p}R{a}"
                if v not in out:
                    out.append(v)
    return out + [v for v in mc.polegadas(texto) if v not in out]      # 31X10.5R15 (TI, 31/12/2026)


def segs_texto(texto) -> list:
    """'Liso / Misto' → ['Liso', 'Misto'] (só os 3 segmentos conhecidos, na ordem Liso, Misto, Lameiro)."""
    t = str(texto or "").lower()
    return [s for s in SEGS if s.lower() in t]


def tel_generico(k8: str) -> bool:
    """88888888, 99999999, 00000000, 12345678 e qualquer número com todos os dígitos iguais ficam fora."""
    return not k8 or len(set(k8)) == 1 or k8 in ("12345678", "87654321", "01234567")


# Produtos e Segmento pela COTAÇÃO do televendas (TI, 21/12/2026: "mais seguro do que ler as mensagens"): cotações de
# 01/10/2026 em diante; o segmento vem do nome do item orçado.
COT_DESDE = date(2026, 10, 1)
COT_ITENS = {}                                # nº da cotação → [(medida, segmento do Kommo ou None)] (itens com medida)
SEG_COT = {"LISO": "Liso", "MISTO": "Misto", "MISTO A/T": "Misto", "MISTO T/A": "Misto", "MISTO H/T": "Misto", "MISTO R/T": "Misto",
           "H/T": "Misto", "A/T": "Misto", "T/A": "Misto", "R/T": "Misto", "MUD": "Lameiro", "M/T": "Lameiro", "CARGA": "Carga"}
SEGS_COT = ("Liso", "Misto", "Lameiro", "Carga")


def item_da_cotacao(desc):
    """'PNEU 185/65R15 LISO …' → ('185/65R15', 'Liso'); segmento desconhecido → (medida, None); sem medida → None."""
    import conversao_cotacoes as cc
    desc = re.sub(r"(\d{2}X\d{1,2}[.,]5)(?=\s*Z?R)", r"\g<1>0", str(desc or ""), flags=re.I)      # "31X10.5R15" → a forma que o cc lê (10.50)
    med, seg = cc.medida_segmento(desc)
    if not med or not medidas(med):
        return None
    return medidas(med)[0], SEG_COT.get(seg)


def preenchimento_cotacao(entrou: date, tels, cot_tel: dict, itens: dict, ate: date = None, desde: date = COT_DESDE):
    """Produtos/Segmento pela 1ª cotação do televendas do cliente (pelo telefone) feita no dia em que o cartão entrou ou
    depois (até `ate` = antes do próximo cartão do mesmo telefone). Várias cotações no mesmo dia: junta os itens. Segmento =
    os segmentos orçados (ex.: "Liso / Misto"); item sem segmento conhecido só dá a medida. None = nada a gravar."""
    if not entrou:
        return None
    cands = {(d, n) for t in tels or () for d, n in cot_tel.get(t, []) if d >= max(entrou, desde) and (ate is None or d < ate)
             and itens.get(n)}
    if not cands:
        return None
    d0 = min(d for d, _ in cands)
    pares = [x for _, n in sorted(c for c in cands if c[0] == d0) for x in itens[n]]
    meds = list(dict.fromkeys(m for m, _ in pares))
    segs = [s for s in SEGS_COT if any(sg == s for _, sg in pares)]
    return {"produtos": " / ".join(meds), "segmento": " / ".join(segs) or None} if meds else None


def proximo_cartao(leads) -> dict:
    """{id do cartão: dia em que entrou o PRÓXIMO cartão com algum telefone igual} (a cotação depois dele é dele)."""
    por_tel = defaultdict(list)
    for l in leads:
        for t in l.get("tels") or ():
            if l.get("entrou"):
                por_tel[t].append(l["entrou"])
    out = {}
    for l in leads:
        prox = [d for t in l.get("tels") or () for d in por_tel[t] if l.get("entrou") and d > l["entrou"]]
        out[l["id"]] = min(prox) if prox else None
    return out


def tels_validos(texto) -> set:
    return {k for k in cv.chaves_tel(texto) if not tel_generico(k)}


def medidas_do_lead(produtos, conv) -> list:
    """Medidas pedidas pelo cliente: o campo Produtos do Kommo + as que o cliente escreveu na conversa (sem repetir)."""
    out = medidas(produtos)
    for m in (conv or {}).get("medidas") or []:
        for x in medidas(m):
            if x not in out:
                out.append(x)
    return out


def segmentos_por_medida(meds, seg_campo, conv) -> dict:
    """{medida: [segmentos]}: 1º o que o cliente falou (campo Segmento + conversa); senão o da IA para aquela medida, quando
    só há um; senão 'Não identificado'."""
    cliente = [s for s in SEGS if s in set(segs_texto(seg_campo)) | set((conv or {}).get("segmentos") or [])]
    ia = defaultdict(set)
    for x in (conv or {}).get("medidas_ia") or []:
        m, _, s = str(x).partition("|")
        if s in SEGS:
            ia[m].add(s)
    out = {}
    for m in meds:
        if cliente:
            out[m] = cliente
        elif len(ia.get(m, ())) == 1:
            out[m] = list(ia[m])
        else:
            out[m] = [NAO_ID]
    return out


def preenchimento(produtos, seg_campo, conv):
    """O que gravar nos campos Produtos e Segmento do cartão (ou None). Nunca sobrescreve: se algum dos dois já tem valor,
    não mexe. Produtos = medidas que o CLIENTE pediu (mesmo que a IA tenha oferecido outra). Segmento = o que o cliente falou;
    senão o da IA para essas medidas; sem segmento fica só Produtos."""
    if str(produtos or "").strip() or str(seg_campo or "").strip() or not conv:
        return None
    meds = [x for m in conv.get("medidas") or [] for x in medidas(m)]
    meds = list(dict.fromkeys(meds))
    if not meds:
        return None
    segs = [s for s in SEGS if s in set(conv.get("segmentos") or [])]
    if not segs:
        ia = {s for x in conv.get("medidas_ia") or [] for m, _, s in [str(x).partition("|")] if m in meds and s in SEGS}
        segs = [s for s in SEGS if s in ia]
    return {"produtos": " / ".join(meds), "segmento": " / ".join(segs) or None}


def compras_validas(entrou: date, ancoras, compras) -> list:
    """compras = [{dia, valor, caminho, op}] → as que contam, juntando o mesmo dia (vale o maior valor; caminhos somados).
    Conta se: dia ≥ entrada E (até 60 dias depois de alguma âncora: entrada, cotação ou outro lead do mesmo telefone,
    ou o operador do televendas está na O.S.)."""
    ancs = sorted({a for a in ancoras if a and a >= entrou} | {entrou})
    por_dia = {}
    for c in compras:
        d = c["dia"]
        if not d or d < entrou:
            continue
        x = por_dia.setdefault(d, {"dia": d, "valor": 0.0, "caminhos": set(), "op": False,
                                   "cots": set(), "os": set(), "notas": set(), "lojas": set(), "aberta": True, "_ids": set()})
        if c.get("_id"):
            x["_ids"].add(c["_id"])
        x["valor"] = max(x["valor"], float(c.get("valor") or 0))
        x["caminhos"].add(c["caminho"])
        x["op"] = x["op"] or bool(c.get("op"))
        # detalhes para a lista venda por venda (só números: cotação, O.S., nota, loja)
        for k, kk in (("cots", "cot"), ("os", "os"), ("notas", "nota"), ("lojas", "loja")):
            if c.get(kk):
                x[k].add(str(c[kk]))
        x["aberta"] = x["aberta"] and bool(c.get("aberta"))
    out = []
    for d in sorted(por_dia):
        x = por_dia[d]
        dentro = any(a <= d <= a + timedelta(days=JANELA) for a in ancs)
        if dentro or x["op"]:
            x["regra"] = "60d" if dentro else "operador"
            out.append(x)
    return out


def tipo_perda(l: dict) -> str:
    """Quem recebeu preço e não fechou → um tipo só, na prioridade aprovada: comprou em outro lugar · preço · sem estoque ·
    sem interesse · sumiu · outros. Fontes: frases do cliente, resposta da IA e motivo do Kommo."""
    cats = set(l.get("categorias") or [])
    mot = MOTIVO_TIPO.get(l.get("motivo") or "")
    if "comprou_outro" in cats or mot == "comprou_outro":
        return "comprou_outro"
    if "preco" in cats or mot == "preco":
        return "preco"
    if l.get("sem_estoque") or mot == "sem_estoque":
        return "sem_estoque"
    if "sem_interesse" in cats or mot == "sem_interesse":
        return "sem_interesse"
    # Sumiu = recebeu o preço e o cliente não escreveu mais nada. Só dá para saber com a conversa (webhook ou carga):
    # sem ela, a última mensagem do cliente é desconhecida. Preço = mensagem da IA com "⦿ … por R$" ou, como o webhook do
    # Kommo só manda as mensagens RECEBIDAS (TI, 07/12/2026), a hora em que o cartão foi marcado "2 - Fez cotação" / "3 - Cotação
    # criada pela IA" (marcacoes_preco).
    pe, cu = l.get("preco_em"), l.get("cli_ult")
    if (pe and l.get("conversa") and (not cu or cu <= pe)) or mot == "sumiu":
        return "sumiu"
    return "outros"


def _bloco():
    return {"procuras": 0, "cotacoes": 0, "fechadas": 0, "fechadas_cotacao": 0, "sem_preco": 0, "sem_preco_fechou": 0,
            "vendas": 0, "faturamento": 0.0, "perdas": {t: 0 for t in TIPOS}, "perdas_sem_conversa": 0,
            "_motivos": Counter(), "_frases": Counter(), "_ids_sem_preco_fechou": [], "_ids_sem_preco": []}


def _somar(b, l):
    b["procuras"] += 1
    if l["cotou"]:
        b["cotacoes"] += 1
    if not l["cotou"]:
        # Pediu a medida e não aparece que recebeu o preço (TI, 07/12/2026: "quero entender"): lista dos cartões para conferir no Kommo
        b["sem_preco"] += 1
        b["_ids_sem_preco"].append((l["entrou"].isoformat(), l["id"]))
        if l["fechou"]:
            b["sem_preco_fechou"] += 1
            b["_ids_sem_preco_fechou"].append((l["entrou"].isoformat(), l["id"]))
    if l["fechou"]:
        b["fechadas"] += 1
        b["fechadas_cotacao"] += bool(l["cotou"])
        b["vendas"] += len(l["compras"])
        b["faturamento"] += sum(c["valor"] for c in l["compras"])
    elif l["cotou"]:
        t = tipo_perda(l)
        b["perdas"][t] += 1
        if not l.get("conversa"):
            b["perdas_sem_conversa"] += 1
        if t == "outros":
            if l.get("motivo"):
                b["_motivos"][l["motivo"]] += 1
            for f in l.get("frases") or []:
                b["_frases"][f.strip().lower()[:80]] += 1


def _fechar(b):
    # conversão da cotação = quem RECEBEU O PREÇO e fechou ÷ quem recebeu o preço (antes contava também quem fechou sem cotação)
    b["conv_cotacao"] = round(b["fechadas_cotacao"] / b["cotacoes"], 4) if b["cotacoes"] else None
    for k in ("_ids_sem_preco_fechou", "_ids_sem_preco"):          # os 40 mais recentes (só o nº do cartão do Kommo)
        b[k[1:]] = [i for _, i in sorted(b.pop(k), reverse=True)[:40]]
    b["conv_geral"] = round(b["fechadas"] / b["procuras"], 4) if b["procuras"] else None
    b["faturamento"] = round(b["faturamento"], 2)
    b["outros_motivos"] = b.pop("_motivos").most_common(8)
    b["outros_frases"] = [[f, n] for f, n in b.pop("_frases").most_common(30) if n >= 2][:10]   # só frases repetidas (sem caso único)
    return b


def montar(leads: list, desde: date, ate: date) -> dict:
    """leads = [{loja, entrou, medidas, segs{medida: [..]}, cotou, fechou, compras, caminhos, motivo, categorias, ...}]
    → o resumo da seção 12 para os leads que entraram entre desde e ate."""
    L = [l for l in leads if desde <= l["entrou"] <= ate]
    com = [l for l in L if l["medidas"]]
    geral, lojas, med_loja, med_geral = _bloco(), defaultdict(_bloco), defaultdict(dict), {}
    seg_geral, misto = Counter(), Counter()
    cam = Counter(); so = Counter(); combos = Counter(); combo_ids = defaultdict(list); op61 = 0
    for l in com:
        _somar(geral, l)
        _somar(lojas[l["loja"]], l)
        for m in l["medidas"]:
            for alvo in (med_loja[l["loja"]], med_geral):
                x = alvo.setdefault(m, {"medida": m, "procuras": 0, "cotacoes": 0, "fechadas": 0, "segs": Counter()})
                x["procuras"] += 1; x["cotacoes"] += l["cotou"]; x["fechadas"] += l["fechou"]
                for s in l["segs"].get(m, [NAO_ID]):
                    x["segs"][s] += 1
            for s in l["segs"].get(m, [NAO_ID]):
                seg_geral[s] += 1
                if s == "Misto":
                    misto[m] += 1
        if l["fechou"]:
            cs = set().union(*[c["caminhos"] for c in l["compras"]])
            for c in cs:
                cam[c] += 1
            combos["+".join(sorted(cs))] += 1        # cada cliente numa linha só (TI, 07/12/2026)
            combo_ids["+".join(sorted(cs))].append((l["entrou"].isoformat(), l["id"]))   # cartões para conferir no Kommo
            if len(cs) == 1:
                so[next(iter(cs))] += 1
            op61 += any(c["regra"] == "operador" for c in l["compras"])

    def top(d, n=10):
        out = []
        for x in sorted(d.values(), key=lambda x: (-x["procuras"], x["medida"]))[:n]:
            out.append({"medida": x["medida"], "procuras": x["procuras"], "cotacoes": x["cotacoes"], "fechadas": x["fechadas"],
                        "conv_cotacao": round(x["fechadas"] / x["cotacoes"], 4) if x["cotacoes"] else None,
                        "conv_geral": round(x["fechadas"] / x["procuras"], 4) if x["procuras"] else None,
                        "segs": dict(x["segs"]), "segmento": x["segs"].most_common(1)[0][0] if x["segs"] else NAO_ID})
        return out

    ordem = sorted(lojas, key=lambda k: (k == SEM_LOJA, -lojas[k]["procuras"]))
    recente = ate - timedelta(days=JANELA)
    return {"desde": desde.isoformat(), "ate": ate.isoformat(), "leads": len(L), "com_medida": len(com),
            "com_conversa": sum(1 for l in com if l.get("conversa")),
            "recentes": sum(1 for l in com if l["entrou"] > recente),
            "geral": _fechar(geral), "top_geral": top(med_geral),
            "lojas": {k: dict(_fechar(lojas[k]), top=top(med_loja[k])) for k in ordem},
            "segmentos": dict(seg_geral), "misto_top": misto.most_common(10),
            "caminhos": {"telefone": cam["telefone"], "cotacao": cam["cotacao"], "codigo": cam["codigo"],
                         "combos": dict(combos), "combos_ids": {k: [i for _, i in sorted(v, reverse=True)[:30]] for k, v in combo_ids.items()}, "so_telefone": so["telefone"], "so_cotacao": so["cotacao"], "so_codigo": so["codigo"], "operador_depois_60": op61}}


def vendidos_por_medida(com: list, os_lista: list, contadas: set, sc_ids: set, desde: date, ate: date) -> dict:
    """Coluna "Vendidos no período" (TI, 08/12/2026): TODAS as vendas do televendas no período (pelo dia da venda), por medida de pneu
    vendida (itens da nota): as contadas num cartão (mesmo de quem entrou antes do período) e as sem cartão. Por loja: a do cartão; sem
    cartão, a loja que vendeu. → {"geral": {medida: {vendas, pneus}}, "lojas": {loja: {medida: {...}}}}"""
    loja_de = {i: l["loja"] for l in com for c in l.get("compras") or [] for i in c.get("_ids") or ()}
    geral, lojas = defaultdict(lambda: {"vendas": 0, "pneus": 0}), defaultdict(lambda: defaultdict(lambda: {"vendas": 0, "pneus": 0}))
    for x in os_lista:
        i = id(x)
        if not x.get("meds") or not x.get("dia") or not (desde <= x["dia"] <= ate) or not (i in contadas or i in sc_ids):
            continue
        lj = loja_de.get(i) or LOJA_MOVERE_KOMMO.get(str(x.get("loja_cod") or "")) or (x.get("loja") or "Outra loja")
        for m, q in x["meds"].items():
            for alvo in (geral[m], lojas[lj][m]):
                alvo["vendas"] += 1; alvo["pneus"] += int(round(q or 0))     # 0 = o BI não trouxe a quantidade
    return {"geral": dict(geral), "lojas": {k: dict(v) for k, v in lojas.items()}}


def lista_cartoes(com: list) -> list:
    """Clicar na medida mostra os cartões (TI, 08/12/2026): um registro por cliente que pediu medida. Só números e a última frase
    curta do cliente (números → ••••). Nada de nome nem telefone."""
    out = []
    for l in com:
        cs = sorted(l.get("compras") or [], key=lambda c: c["dia"])
        perde = l.get("cotou") and not l.get("fechou")
        fr = (l.get("frases") or [])[-1:] or [None]
        out.append({"lead_id": l["id"], "entrou": l["entrou"].isoformat(), "loja": l["loja"], "medidas": l["medidas"],
                    "segmentos": l.get("segs") or {}, "recebeu_preco": bool(l.get("cotou")),
                    "preco_em": l["preco_em"].isoformat() if l.get("preco_em") else None, "cotacoes": list(l.get("cots") or [])[:5],
                    "fechou": bool(l.get("fechou")), "comprou_em": cs[0]["dia"].isoformat() if cs else None,
                    "valor": round(sum(float(c["valor"] or 0) for c in cs), 2), "vendas": len(cs),
                    "perda": tipo_perda(l) if perde else None, "motivo_kommo": l.get("motivo"), "conversa": bool(l.get("conversa")),
                    "cliente_ult": l["cli_ult"].isoformat() if l.get("cli_ult") else None, "frase": fr[0]})
    return out


def lista_vendas(leads: list, sem_cartao: list = ()) -> list:
    """Cada venda numa linha (TI, 07/12/2026: conferir venda por venda sem depender de ninguém). Só números: cartão do Kommo,
    cotação, O.S., nota, loja, dia, valor e como foi achada. Nada de nome nem telefone."""
    out = []
    for l in leads:
        if not l.get("fechou"):
            continue
        for c in l["compras"]:
            out.append({"lead_id": l["id"], "entrou": l["entrou"].isoformat(), "loja_kommo": l["loja"], "dia": c["dia"].isoformat(),
                        "valor": round(float(c["valor"] or 0), 2), "caminhos": sorted(c["caminhos"]),
                        "cotacoes": sorted(c.get("cots") or []) or list(l.get("cots") or [])[:5],
                        "os": sorted(c.get("os") or []), "notas": sorted(c.get("notas") or []), "lojas": sorted(c.get("lojas") or []),
                        "situacao": "os_aberta" if c.get("aberta") else "nota", "regra": c.get("regra") or "60d",
                        "operador": bool(c.get("op")), "recebeu_preco": bool(l.get("cotou"))})
    for v in sem_cartao:        # sem cartão do Kommo: lead_id 0, caminho = a origem, regra "sem_cartao"
        out.append({"lead_id": 0, "entrou": None, "loja_kommo": v["loja"], "dia": v["dia"].isoformat(), "valor": round(v["valor"], 2),
                    "caminhos": [v["origem"]], "cotacoes": [v["cot"]] if v["cot"] else [], "os": [v["os"]] if v["os"] else [],
                    "notas": [v["nota"]] if v["nota"] else [], "lojas": [v["loja_movere"]] if v["loja_movere"] else [],
                    "situacao": "os_aberta" if v["aberta"] else "nota", "regra": "sem_cartao", "operador": True, "recebeu_preco": False})
    return out


# ── Kommo ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
class Kommo:
    def __init__(self, cli, token):
        self.cli, self.h = cli, {"Authorization": "Bearer " + token.strip()}

    def pedir(self, metodo, rota, **kw):
        for t in range(6):
            try:
                r = self.cli.request(metodo, KOMMO + rota, headers=self.h, **kw)
            except httpx.TransportError:
                time.sleep(3 * (t + 1)); continue
            if r.status_code == 429:
                time.sleep(2 * (t + 1)); continue
            if r.status_code == 204:
                return None
            if r.status_code == 401:
                raise RuntimeError("token do Kommo expirado ou inválido (401)")
            r.raise_for_status()
            return r.json()
        raise RuntimeError("Kommo não respondeu depois de 6 tentativas")

    def todas(self, rota, chave):
        out, pg, sep = [], 1, "&" if "?" in rota else "?"
        while True:
            d = self.pedir("GET", f"{rota}{sep}limit=250&page={pg}")
            if not d:
                return out
            out += (d.get("_embedded") or {}).get(chave) or []
            if not (d.get("_links") or {}).get("next"):
                return out
            pg += 1


def _ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=cv.TZ_LOJA).timestamp())


def _dia(ts):
    return datetime.fromtimestamp(int(ts), cv.TZ_LOJA).date() if ts else None


def _campo(lead, fid):
    for f in lead.get("custom_fields_values") or []:
        if f.get("field_id") == fid:
            return (f.get("values") or [{}])[0].get("value")
    return None


def marcacoes_preco(k: Kommo, desde: date) -> dict:
    """{lead: hora em que o cartão foi marcado "2 - Fez cotação" ou "3 - Cotação criada pela IA" pela última vez} (histórico de
    eventos do Kommo). Serve de "recebeu o preço" porque o webhook não traz as mensagens enviadas pela IA."""
    out = {}
    for fid in C_COTOU:
        for ev in k.todas(f"/events?filter%5Btype%5D=custom_field_{fid}_value_changed&filter%5Bcreated_at%5D%5Bfrom%5D={_ts(desde)}", "events"):
            va = ev.get("value_after") or []
            if not any(str((x.get("custom_field_value") or {}).get("text")) in ("1", "true") for x in va):
                continue
            q = datetime.fromtimestamp(int(ev.get("created_at") or 0), timezone.utc)
            lid = ev.get("entity_id")
            if lid and (lid not in out or q > out[lid]):
                out[lid] = q
    return out


def telefones(k: Kommo, cids) -> dict:
    """{contato: {últimos 8 dígitos}} (o número não vai para o banco nem para o registro)."""
    tel, cids = {}, sorted(cids)
    for i in range(0, len(cids), 50):
        d = k.pedir("GET", "/contacts?" + "&".join(f"filter%5Bid%5D%5B%5D={x}" for x in cids[i:i + 50]) + "&limit=250")
        for c in (d or {}).get("_embedded", {}).get("contacts", []):
            for f in c.get("custom_fields_values") or []:
                if f.get("field_code") == "PHONE":
                    tel[c["id"]] = {kk for v in f.get("values") or [] for kk in tels_validos(v.get("value"))}
    return tel


MAX_RECUSAS_SEGUIDAS = 40    # tantas recusas sem nenhum cartão aceito = o problema é geral (ex.: campo mudou no Kommo): para de insistir


def _corpo_kommo(lid, p) -> dict:
    cf = [{"field_id": C_PRODUTOS, "values": [{"value": p["produtos"]}]}]
    if p.get("segmento"):
        cf.append({"field_id": C_SEGMENTO, "values": [{"value": p["segmento"]}]})
    return {"id": lid, "custom_fields_values": cf}


def motivo_kommo(r) -> str:
    """Explicação que o Kommo dá no erro 400 (código, campo e texto). O registro é público: números compridos viram ••••."""
    try:
        d = r.json()
    except Exception:
        d = None
    d = d if isinstance(d, dict) else {}
    partes = []
    for v in d.get("validation-errors") or []:
        for e in (v.get("errors") or [] if isinstance(v, dict) else []):
            if isinstance(e, dict):
                partes.append(" ".join(str(e[x]) for x in ("code", "path", "detail") if e.get(x)))
    txt = " | ".join(dict.fromkeys(partes)) or str(d.get("detail") or d.get("title") or "sem explicação")
    return re.sub(r"\d{7,}", "••••", txt)[:200]


def preencher_kommo(k: Kommo, mudancas: list) -> dict:
    """PATCH /api/v4/leads em lotes de 50: só Produtos e Segmento, só nos cartões vazios.
    Lote recusado (400) é dividido ao meio até achar o cartão com problema: só ele fica de fora (TI, 30/12/2026: um lote recusado
    parava o robô inteiro). Outro erro para o preenchimento e o que faltou fica para a próxima rodada.
    Nunca derruba o robô. → {"feitos", "recusados": [(cartão, motivo)], "parou": texto ou None}"""
    out = {"feitos": 0, "recusados": [], "parou": None}
    recusas = 0
    fila = [mudancas[i:i + 50] for i in range(0, len(mudancas), 50)]
    while fila:
        lote = fila.pop(0)
        try:
            k.pedir("PATCH", "/leads", json=[_corpo_kommo(lid, p) for lid, p in lote])
            out["feitos"] += len(lote)
        except httpx.HTTPStatusError as e:
            if e.response.status_code != 400:
                out["parou"] = f"o Kommo respondeu {e.response.status_code}"
                break
            recusas += 1
            if len(lote) == 1:
                out["recusados"].append((lote[0][0], motivo_kommo(e.response)))
            else:
                m = len(lote) // 2
                fila[:0] = [lote[:m], lote[m:]]
            if not out["feitos"] and recusas >= MAX_RECUSAS_SEGUIDAS:
                out["parou"] = f"o Kommo recusou {recusas} vezes sem aceitar nenhum cartão ({motivo_kommo(e.response)})"
                break
            time.sleep(0.25)          # a IA do Kommo usa a mesma conta: não passar do limite de pedidos
        except Exception as e:
            out["parou"] = f"{type(e).__name__}: {str(e)[:120]}"
            break
    return out


# ── Movere ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _pedacos(ini: date, fim: date, dias=31):
    d = ini
    while d <= fim:
        yield d, min(fim, d + timedelta(days=dias - 1))
        d += timedelta(days=dias)


def _filtro(cli, tt, ini, fim):
    return [u for u in (cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((fim - ini).days + 1)) if u]


def ler_analytics(cli, seg, ini: date, fim: date):
    """Cotações do televendas por telefone {k8: [(dia, nº)]} e vendas (742591) por telefone e por código do cliente."""
    import ligacoes_lojas as ll
    cot_tel, v_tel, v_cod, tel_por_cod = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(set)
    COT_TV.clear()
    for a, b in _pedacos(ini, fim):
        tt = cv.login_analytics(cli, seg["ANALYTICS_LOGIN"], seg["ANALYTICS_SENHA"])
        els = _filtro(cli, tt, a, b)
        if not els:
            continue
        linhas_cot = cv.relatorio(cli, tt, REL_COT, DASH_COT, ll.filtro_dias(els))
        for r in (linhas_cot or [])[1:]:
            if len(r) >= 8 and r[0].strip():
                it = item_da_cotacao(r[7])
                if it and it not in COT_ITENS.setdefault(r[0].strip(), []):
                    COT_ITENS[r[0].strip()].append(it)
        for c in ll.cotacoes(linhas_cot):
            COT_TV.add(str(c["cotacao"]))
            for kk in tels_validos(c["telefone"]):
                cot_tel[kk].append((c["data"], str(c["cotacao"])))
        tt = cv.login_analytics(cli, seg["ANALYTICS_LOGIN"], seg["ANALYTICS_SENHA"])   # o token do Analytics vence rápido
        linhas = cv.relatorio(cli, tt, cv.REL_VENDAS, None, ll.filtro_dias(els))
        n = vendas_analytics(linhas, v_tel, v_cod, tel_por_cod)
        print(f"📄 Analytics {a:%d/%m} a {b:%d/%m}: {n} linhas de venda")
    return cot_tel, v_tel, v_cod, tel_por_cod


def vendas_analytics(linhas, v_tel, v_cod, tel_por_cod) -> int:
    """CSV do 742591 (Date, Nome Cliente, Telefone Celular, Telefone Comercial, Cód cliente, idnotafiscal, …, Faturamento)."""
    if not linhas:
        return 0
    cab = [c.strip().lower() for c in linhas[0]]
    i_tel = [i for i, c in enumerate(cab) if c.startswith("telefone")]
    i_cod = next((i for i, c in enumerate(cab) if c.startswith("cód") or c.startswith("cod")), None)
    i_val = next((i for i, c in enumerate(cab) if "fatur" in c or "valor" in c), None)
    i_nf = next((i for i, c in enumerate(cab) if "notafiscal" in c.replace(" ", "")), None)
    i_lj = next((i for i, c in enumerate(cab) if "estabelec" in c or c == "loja"), None)
    i_it = next((i for i, c in enumerate(cab) if c == "item" or c.startswith("item ") or c.startswith("descri")), None)
    i_q = next((i for i, c in enumerate(cab) if c.startswith("quant") or c.startswith("qtd") or c.startswith("qtde")), None)
    n = 0
    for r in linhas[1:]:
        d = cv.data_br(r[0]) if r else None
        if not d:
            continue
        val = cv.numero_br(r[i_val]) if i_val is not None and i_val < len(r) else 0.0
        if val <= 0:
            continue                                  # devolução: não é compra
        tels = {k for i in i_tel if i < len(r) for k in tels_validos(r[i])}
        cod = str(r[i_cod]).strip() if i_cod is not None and i_cod < len(r) else ""
        nf = str(r[i_nf]).strip() if i_nf is not None and i_nf < len(r) else ""
        lj = str(r[i_lj]).strip() if i_lj is not None and i_lj < len(r) else ""
        if i_it is not None and i_it < len(r) and (nf or cod):            # medida vendida pelo nome do item no BI
            q = cv.numero_br(r[i_q]) if i_q is not None and i_q < len(r) else 0.0
            for m in medidas(r[i_it]):
                for alvo in ([NF_MEDS[nf]] if nf else []) + ([CLI_MEDS[(cod, d)]] if cod else []):
                    alvo[m] += q if q > 0 else 0.0
                    alvo["_linhas"] += 1
        for k in tels:
            v_tel[k].append((d, val, False, nf, lj))
        if cod and cod not in ("0", "1"):
            v_cod[cod].append((d, val, False, frozenset(tels), nf, lj))
            tel_por_cod[cod] |= tels
        n += 1
    return n


def nomes_lojas(ma, c, tok) -> dict:
    """{código do estabelecimento: nome} (só para a lista venda por venda; sem nome, fica o código)."""
    out = {}
    try:
        for x in ma._lista(ma._get(c, tok, "/api/Estabelecimentos")):
            cod = str(x.get("codigoEstabelecimento") or "")
            nome = next((str(x[k]) for k in ("nomeFantasia", "nomefantasia", "fantasia", "nome", "descricao", "nomeEstabelecimento",
                                             "razaoSocial") if x.get(k)), "")
            if cod:
                out[cod] = nome.strip() or cod
    except Exception:
        pass
    return out


def ler_os(ini: date, fim: date) -> list:
    """O.S. de venda da API (status 2 = com nota, 1 = aberta) → [{cot, dia, valor, cod, tels, op}]. Falhou → [] (segue sem)."""
    import movere_api as ma
    import televendas_config as tc
    ops = {o["codigo"]: o["nome"] for o in tc.OPERADORES}
    if not ma.configurada():
        print("ℹ️ API do Movere não configurada: sem os caminhos 2 e 3")
        return []
    out = []
    try:
        with httpx.Client(timeout=120) as c:
            tok = ma.login(c)
            nomes = nomes_lojas(ma, c, tok)
            vendas_os = notas_por_os(ma, c, tok, ini, fim)
            for st in (2, 1):
                for x in ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", ini, fim, extra={"status": st}):
                    o = x.get("orcamento") or x
                    if "VENDA" not in str(o.get("descricaoentradaesaida") or "VENDA").upper():
                        continue
                    dia = ma._dia(o.get("dataemissaonf") if st == 2 else None) or ma._dia(o.get("datacricaoos"))
                    if not dia:
                        continue
                    cl = o.get("cliente") or {}
                    op = str((o.get("comercial") or {}).get("idoperador") or "")
                    val, nota, meds = float(o.get("valortotalorcamento") or 0), "", {}
                    if st == 2 and vendas_os is not None:
                        # Com nota: vale a NOTA de venda da API (como o painel do Televendas). Só cancelada / não é venda → não conta.
                        nv = vendas_os.get((str(x.get("_loja") or ""), str(o.get("idorcamento") or "")))
                        if not nv:
                            DETALHES["os_sem_nota_venda"] = DETALHES.get("os_sem_nota_venda", 0) + 1
                            continue
                        val, dia, nota, meds = nv["valor"], nv["dia"] or dia, nv["nota"], dict(nv["meds"])
                    out.append({"cot": str(o.get("idcotacao") or ""), "dia": dia, "valor": val,
                                "cod": str(cl.get("idclifor") or ""), "op": op in ops, "op_nome": ops.get(op, ""),
                                "tels": tels_validos(cl.get("fonecelular")) | tels_validos(cl.get("fonecom")),
                                "os": str(o.get("idorcamento") or ""), "aberta": st == 1,
                                "nota": (nota or str(o.get("idnotafiscal") or o.get("numeronf") or o.get("numeronotafiscal") or "")) if st == 2 else "",
                                "loja": nomes.get(str(x.get("_loja") or ""), str(x.get("_loja") or "")), "loja_cod": str(x.get("_loja") or ""), "meds": meds})
        print(f"🧾 API do Movere: {len(out)} O.S. de venda ({sum(1 for x in out if x['cot'])} vieram de cotação · {sum(1 for x in out if x['op'])} com operador)")
    except Exception as e:
        print(f"⚠️ API do Movere falhou ({type(e).__name__}): segue só com o Analytics")
        DETALHES["api_erro"] = type(e).__name__
    return out


RX_XML_ITEM = re.compile(r"<xProd>(.*?)</xProd>.*?<qCom>([\d.,]+)</qCom>", re.S)


def itens_do_xml(nf: dict) -> list:
    """Itens da NF-e pelo XML que a API devolve em NF.NFe.XMLNFE (TI, 08/12/2026: na nota 398381 o Produtos.descricao vem "II E IPI EM GM",
    mas o XML traz "185/65R15 LISO ENZO G1 TL 88H", igual à nota impressa). → [(descrição, quantidade)]. Só o nome e a quantidade do
    produto: o resto do XML (cliente, endereço) não é usado nem guardado."""
    x = str(((nf.get("NFe") or nf.get("nfe") or {}) or {}).get("XMLNFE") or "")
    out = []
    for det in re.findall(r"<det\b.*?</det>", x, re.S):
        m = RX_XML_ITEM.search(det)
        if m:
            try:
                out.append((m.group(1), float(m.group(2).replace(",", "."))))
            except ValueError:
                out.append((m.group(1), 0.0))
    return out


NOTAS_CACHE = os.environ.get("NOTAS_CACHE", ".cache/mercado_notas.json")


def notas_so_novas(agora: datetime = None) -> bool:
    """TI, 09/12/2026: a rodada da MANHÃ (6h40) não relê as notas do período inteiro (~1 h na API do Movere, junto com o Sync):
    usa as da rodada das 23h (guardadas em .cache, actions/cache) e lê só os últimos dias. A das 23h relê tudo (pega cancelamentos)."""
    if os.environ.get("NOTAS_COMPLETAS") == "1":
        return False
    if os.environ.get("NOTAS_SO_NOVAS") == "1":
        return True
    h = (agora or datetime.now(timezone(timedelta(hours=-4)))).hour
    return 4 <= h < 14


def _registro_nota(x):
    """Nota da API → registro pequeno (sem nome nem telefone) ou None se não interessa."""
    nf = x.get("NF") or x
    n = str(nf.get("idnotafiscal") or "").strip()
    d = ma_dia(nf.get("dtaemissao"))
    d = d.isoformat() if d else None
    loja = str(x.get("_loja") or "")
    if MA.cancelada(nf):
        return {"l": loja, "n": n, "d": d, "c": 1}
    if MA.tipo_nota(nf) != "venda":
        return None
    meds, q_sem = Counter(), 0.0
    xml = itens_do_xml(nf)
    if xml:
        for desc, q in xml:
            for m in medidas(desc):
                meds[m] += q or 1
    else:
        for p in nf.get("Produtos") or []:
            ms = medidas(str(p.get("descricao") or ""))
            for m in ms:
                meds[m] += float(p.get("quantidade") or 0) or 1
            if not ms and float(p.get("valortotalitem") or 0) > 0:   # item com nome que não diz o produto ("II E IPI EM GM")
                q_sem += float(p.get("quantidade") or 0)
    return {"l": loja, "n": n, "d": d, "os": str((nf.get("Comercial") or {}).get("idorcamento") or ""),
            "v": float(nf.get("valortotalnota") or 0), "m": dict(meds), "q": q_sem,
            "cli": str((nf.get("Cliente") or {}).get("idclifor") or "")}


MA = None


def ma_dia(v):
    return MA._dia(v)


def _ler_cache(ini: date):
    import json
    try:
        j = json.load(open(NOTAS_CACHE))
        if j.get("ini") and j["ini"] <= ini.isoformat() and j.get("ate"):
            return j
    except Exception:
        pass
    return None


def _gravar_cache(ini: date, fim: date, regs: list):
    import json
    try:
        os.makedirs(os.path.dirname(NOTAS_CACHE) or ".", exist_ok=True)
        json.dump({"ini": ini.isoformat(), "ate": fim.isoformat(), "regs": regs}, open(NOTAS_CACHE, "w"))
    except Exception as e:
        print(f"ℹ️ Não guardei as notas para a próxima rodada ({type(e).__name__})")


def notas_por_os(ma, c, tok, ini: date, fim: date):
    """Notas da API no período → {(loja, nº da O.S.): {valor, dia, nota}} só das notas de VENDA válidas (sem canceladas,
    transferências, remessas). Mesma base do painel do Televendas. Também guarda os nºs das canceladas e das vendas (para tirar
    do relatório 742591 as notas canceladas que ainda aparecem no BI). Falhou → None (segue com o valor da O.S.).
    Rodada da manhã: as notas guardadas pela rodada das 23h + só os últimos dias pela API (notas_so_novas)."""
    global MA
    MA = ma
    try:
        t0 = time.time()
        regs, de = [], ini
        cache = _ler_cache(ini) if notas_so_novas() else None
        if cache:
            de = max(ini, date.fromisoformat(cache["ate"]) - timedelta(days=1))
            regs = [r for r in cache["regs"] if r.get("d") and ini.isoformat() <= r["d"] < de.isoformat()]
            print(f"🧾 Notas guardadas da rodada anterior (até {cache['ate']}): {len(regs)} · pela API só de {de:%d/%m} a {fim:%d/%m}")
        elif notas_so_novas():
            print("ℹ️ Sem as notas guardadas da rodada anterior: leio o período inteiro")
        novos = [r for r in (_registro_nota(x) for x in ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", de, fim,
                                                                          lojas_=ma.lojas(c, tok))) if r]
        vistos = {(r["l"], r["n"]) for r in novos}
        regs = [r for r in regs if (r["l"], r["n"]) not in vistos] + novos
        _gravar_cache(ini, fim, regs)
        out = {}
        for r in regs:
            if r.get("c"):
                NF_CANCELADAS.add(r["n"]); continue
            NF_VENDAS.add(r["n"])
            k = (r["l"], r["os"])
            if not k[1]:
                continue
            o = out.setdefault(k, {"valor": 0.0, "dia": None, "nota": r["n"], "meds": Counter(), "q_sem_medida": 0.0, "cli": r["cli"]})
            o["valor"] += r["v"]
            o["meds"].update(r["m"])
            o["q_sem_medida"] += r["q"]
            d = date.fromisoformat(r["d"]) if r.get("d") else None
            o["dia"] = min([y for y in (o["dia"], d) if y], default=None)
        # Item com nome que não diz o produto ("II E IPI EM GM", "COD FAB ANTIGO…"): usa a medida do Item do BI 742591 pela nota
        bi = 0
        for r in out.values():
            achou = NF_MEDS.get(r["nota"]) or CLI_MEDS.get((r["cli"], r["dia"]))
            if not r["meds"] and achou:
                r["meds"] = Counter({m: (q or 0.0) for m, q in achou.items() if m != "_linhas"})
                # uma medida só no BI e sem quantidade: vale a quantidade da API (nota 398381: BI "185/65R15…", API "II E IPI EM GM" com 2)
                if len(r["meds"]) == 1 and not any(r["meds"].values()) and r["q_sem_medida"]:
                    r["meds"] = Counter({next(iter(r["meds"])): r["q_sem_medida"]})
                bi += 1
        print(f"🧾 Notas de venda da API: {len(NF_VENDAS)} · canceladas {len(NF_CANCELADAS)} · medida pelo BI em {bi} O.S. ({time.time() - t0:.0f}s)")
        return out
    except Exception as e:
        print(f"⚠️ Não li as notas da API ({type(e).__name__}): o valor fica o da O.S.")
        DETALHES["notas_erro"] = type(e).__name__
        return None


def tirar_canceladas(v_tel, v_cod) -> int:
    """Tira do 742591 (BI) as notas que a API diz canceladas (o BI ainda mostra algumas)."""
    n = 0
    for d in (v_tel, v_cod):
        for k in list(d):
            antes = len(d[k])
            d[k] = [v for v in d[k] if not (len(v) > 3 and v[-2] and v[-2] in NF_CANCELADAS and v[-2] not in NF_VENDAS)]
            n += antes - len(d[k])
    return n


def uma_venda_por_cartao(leads: list) -> int:
    """A mesma venda (nº da nota ou da O.S.) achada em 2+ cartões (cliente com 2 cartões no Kommo, mesmo telefone) conta só
    UMA vez: fica no cartão que entrou por último antes da venda (o que estava ativo). Devolve quantas vendas saíram de cartões."""
    dono = {}
    def chaves(c):
        lj = ",".join(sorted(c.get("lojas") or []))
        return [("nf", n) for n in c.get("notas") or []] + [("os", lj, o) for o in c.get("os") or []]
    for l in leads:
        for c in l.get("compras") or []:
            for k in chaves(c):
                atual = dono.get(k)
                if atual is None or (l["entrou"], l["id"]) > (atual["entrou"], atual["id"]):
                    dono[k] = l
    tirou = 0
    for l in leads:
        if not l.get("compras"):
            continue
        fica = [c for c in l["compras"] if all(dono.get(k) is l for k in chaves(c))]
        tirou += len(l["compras"]) - len(fica)
        l["compras"] = fica
        l["fechou"] = bool(fica)
    return tirou


def _venda_bi(v, caminho) -> dict:
    """Linha do 742591 (dia, valor, op[, nota, loja]) → compra."""
    return {"dia": v[0], "valor": v[1], "caminho": caminho, "op": v[2],
            "nota": v[3] if len(v) > 3 else "", "loja": v[4] if len(v) > 4 else ""}


def _venda_os(x, caminho) -> dict:
    """O.S. da API → compra (com o nº da O.S., da nota e a loja)."""
    return {"dia": x["dia"], "valor": x["valor"], "caminho": caminho, "op": x["op"], "os": x.get("os"),
            "nota": x.get("nota"), "loja": x.get("loja"), "aberta": x.get("aberta"), "_id": id(x)}


def cruzar(leads: list, cot_tel, v_tel, v_cod, tel_por_cod, os_lista) -> set:
    """Para cada lead com medida: cotou? fechou? (3 caminhos + regra dos 60 dias). Mexe nos dicionários dos leads.
    Devolve os id() das O.S. que ligaram a algum cartão (as outras com operador viram "vendas sem cartão")."""
    os_cot = defaultdict(list)
    os_tel, os_cod = defaultdict(list), defaultdict(list)
    for x in os_lista:
        if x["cot"]:
            os_cot[x["cot"]].append(x)
        for t in x["tels"]:
            os_tel[t].append(x)
        if x["cod"] and x["cod"] not in ("0", "1"):
            os_cod[x["cod"]].append(x)
            tel_por_cod[x["cod"]] |= x["tels"]
    genericos = {c for c, ts in tel_por_cod.items() if len(ts) > 5}      # "consumidor final" e afins: código de muita gente
    entradas, todas = defaultdict(list), set()
    for l in leads:
        for t in l["tels"]:
            entradas[t].append(l["entrou"])
    for l in leads:
        if not l["medidas"]:
            continue
        E = l["entrou"]
        cots = sorted({(d, n) for t in l["tels"] for d, n in cot_tel.get(t, []) if d >= E - timedelta(days=1)})
        l["cotou"] = bool(l["cotou"] or cots or l.get("preco_em"))
        nums = {n for _, n in cots}
        l["cots"] = sorted(nums)
        compras, codigos, vistas = [], set(), set()
        for t in l["tels"]:
            compras += [_venda_bi(v, "telefone") for v in v_tel.get(t, [])]
            for x in os_tel.get(t, []):
                compras.append(_venda_os(x, "telefone"))
                codigos.add(x["cod"]); vistas.add(id(x))
            codigos |= {c for c, ts in tel_por_cod.items() if t in ts}
        for n in nums:
            for x in os_cot.get(n, []):     # mesmo que já achada pelo telefone: marca os 2 caminhos (o dia junta numa venda só)
                compras.append(dict(_venda_os(x, "cotacao"), cot=n))
                codigos.add(x["cod"]); vistas.add(id(x))
        # caminho 3: só as vendas desse código que NÃO foram achadas pelo telefone nem pela cotação (cadastro com outro telefone)
        for c in codigos - genericos - {"", "0", "1"}:
            compras += [_venda_bi(v[:3] + v[4:], "codigo") for v in v_cod.get(c, []) if not (v[3] & l["tels"])]
            compras += [_venda_os(x, "codigo") for x in os_cod.get(c, []) if id(x) not in vistas]
        for c in codigos - genericos - {"", "0", "1"}:
            vistas |= {id(x) for x in os_cod.get(c, [])}
        todas |= vistas
        ancoras = [d for d, _ in cots] + [e for t in l["tels"] for e in entradas[t]]
        l["compras"] = compras_validas(E, ancoras, compras)
        l["fechou"] = bool(l["compras"])
    return todas


def vendas_sem_cartao(os_lista, ligadas: set, tels_kommo: set, cot_kommo: set, cot_tv: set, contadas: set = None) -> list:
    """O.S. com o operador do televendas (a rotina 348 grava na hora) que NÃO ligaram a nenhum cartão do Kommo com medida
    (TI, 07/12/2026: "me mostre certinho de onde vieram"). Uma linha por O.S., com a origem:
      cartao_sem_medida  · o telefone ou a cotação é de um cartão do Kommo que não tem medida (não entra nas procuras)
      cotacao_outro_tel  · cotação do televendas que virou venda com o telefone de outra pessoa (não é o do Kommo)
      inserido_validacao · cotação feita na loja (ou sem cotação) e o operador foi incluído na validação, rotina 348
                           (ex.: o cliente disse que o pai, irmão ou primo está na loja)
      antes_do_cartao    · bate com um cartão do Kommo, mas a compra foi antes do cartão ser criado."""
    out = []
    for x in os_lista:
        if not x.get("op") or not x.get("dia") or x["dia"] < INICIO:
            continue
        if id(x) in (contadas if contadas is not None else ligadas):
            continue                               # já contada num cartão
        if id(x) in ligadas:
            orig = "antes_do_cartao"               # ligou a um cartão, mas a compra foi ANTES do cartão entrar no Kommo
        elif (x.get("tels") or set()) & tels_kommo or (x.get("cot") and x["cot"] in cot_kommo):
            orig = "cartao_sem_medida"
        elif x.get("cot") and x["cot"] in cot_tv:
            orig = "cotacao_outro_tel"
        else:
            orig = "inserido_validacao"
        cod = str(x.get("loja_cod") or "")
        out.append({"dia": x["dia"], "valor": float(x.get("valor") or 0), "origem": orig,
                    "loja": LOJA_MOVERE_KOMMO.get(cod) or (x.get("loja") or "Outra loja"), "operador": x.get("op_nome") or "",
                    "cot": x.get("cot") or "", "os": x.get("os") or "", "nota": x.get("nota") or "", "loja_movere": x.get("loja") or "",
                    "aberta": bool(x.get("aberta")), "_id": id(x)})
    return out


def resumo_sem_cartao(sc: list, desde: date, ate: date) -> dict:
    """Totais das vendas sem cartão no período (pelo dia da venda): por origem, por loja e por operador."""
    L = [v for v in sc if desde <= v["dia"] <= ate]
    def soma(f):
        d = defaultdict(lambda: {"vendas": 0, "valor": 0.0})
        for v in L:
            d[f(v)]["vendas"] += 1; d[f(v)]["valor"] += v["valor"]
        return {k: {"vendas": x["vendas"], "valor": round(x["valor"], 2)} for k, x in sorted(d.items(), key=lambda i: -i[1]["valor"])}
    return {"vendas": len(L), "valor": round(sum(v["valor"] for v in L), 2), "origens": soma(lambda v: v["origem"]),
            "lojas": soma(lambda v: v["loja"]), "operadores": soma(lambda v: v["operador"] or "?")}


# ── Supabase ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def ler_conversas(cli, chave) -> dict:
    out, ini = {}, 0
    sel = "lead_id,medidas,medidas_ia,segmentos,preco_em,cliente_ult,sem_estoque,categorias,frases,fonte,atualizado_em"
    while True:
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/mercado_conversas?select={sel}&order=lead_id",
                    headers=cv._sb_headers(chave, {"Range": f"{ini}-{ini + 999}"}))
        if r.status_code == 404:
            raise RuntimeError("falta rodar o SQL 49 no Supabase")
        r.raise_for_status()
        p = r.json()
        for x in p:
            out[x["lead_id"]] = x
        if len(p) < 1000:
            return out
        ini += 1000


def _dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def gravar_vendas(cli, chave, vendas: list) -> None:
    """Troca a lista inteira (SQL 50, mercado_vendas). Sem o SQL 50: avisa e segue (a seção 12 não depende dela)."""
    r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/mercado_vendas_trocar", headers=cv._sb_headers(chave), json={"p_linhas": vendas})
    if r.status_code == 404:
        print("ℹ️ Falta rodar o SQL 50 no Supabase: a lista venda por venda não foi gravada"); return
    r.raise_for_status()
    print(f"✅ Lista venda por venda gravada: {len(vendas)} linhas")


def gravar_cartoes(cli, chave, linhas: list) -> None:
    """Troca a lista inteira (SQL 51, mercado_cartoes), em partes de 2000. Sem o SQL 51: avisa e segue."""
    for i in range(0, max(len(linhas), 1), 2000):
        r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/mercado_cartoes_trocar", headers=cv._sb_headers(chave),
                     json={"p_linhas": linhas[i:i + 2000], "p_limpar": i == 0})
        if r.status_code == 404:
            print("ℹ️ Falta rodar o SQL 51 no Supabase: a lista dos cartões por medida não foi gravada"); return
        r.raise_for_status()
    print(f"✅ Lista dos cartões por medida gravada: {len(linhas)}")


def registrar(chave, ok, msg, inicio):
    if not chave or DRY:
        return
    corpo = {"robo": ROBO, "ok": ok, "teste": False, "inicio": inicio.isoformat(), "fim": datetime.now(timezone.utc).isoformat(),
             "mensagem": (msg or "")[:300] or None, "detalhes": DETALHES}
    try:
        with httpx.Client(timeout=20) as c:
            c.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não consegui registrar a rodada: {type(e).__name__}")


def main() -> int:
    inicio = datetime.now(timezone.utc)
    hoje = datetime.now(cv.TZ_LOJA).date()
    seg = {n: os.environ.get(n, "") for n in ("KOMMO_TOKEN", "ANALYTICS_LOGIN", "ANALYTICS_SENHA", "SUPABASE_SERVICE_KEY")}
    faltam = [n for n, v in seg.items() if not v]
    if faltam:
        print("❌ Faltam segredos:", ", ".join(faltam)); return 1
    chave = seg["SUPABASE_SERVICE_KEY"]
    try:
        with httpx.Client(timeout=180) as cli:
            conv = ler_conversas(cli, chave)
            # Conversas pela API do Kommo (TI, 07/12/2026: integração privada com o escopo "Histórico de chats externos").
            # Lê as novas/mudadas por até CONVERSAS_MINUTOS; o que faltar continua na próxima rodada.
            tok_chats = os.environ.get("KOMMO_TOKEN_CHATS", "").strip()
            if tok_chats:
                def gravar_lote(lote):
                    if DRY:
                        return
                    cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/mercado_juntar_lote", headers=cv._sb_headers(chave),
                             json={"p_lote": lote, "p_fonte": "carga"}).raise_for_status()
                try:
                    DETALHES["conversas_api"] = mc.ler_e_gravar(tok_chats, gravar_lote, conv, _ts(INICIO),
                                                                float(os.environ.get("CONVERSAS_MINUTOS") or 90))
                    if not DRY:
                        conv = ler_conversas(cli, chave)
                except Exception as e:
                    print(f"⚠️ Conversas pela API do Kommo: {type(e).__name__}: {str(e)[:160]} (segue com o que já tem)")
                    DETALHES["conversas_api_erro"] = type(e).__name__
            else:
                print("ℹ️ Sem o segredo KOMMO_TOKEN_CHATS: as conversas vêm só do webhook")
            print(f"💬 Conversas lidas (webhook + API): {len(conv)} cartões")
            k = Kommo(cli, seg["KOMMO_TOKEN"])
            t0 = time.time()
            brutos = k.todas(f"/leads?filter%5Bcreated_at%5D%5Bfrom%5D={_ts(INICIO)}&with=contacts,loss_reason", "leads")
            print(f"📥 Kommo: {len(brutos)} leads desde {INICIO:%d/%m/%Y} ({time.time() - t0:.0f}s)")
            # Preencher Produtos e Segmento nos cartões vazios (antes de contar: a conta usa o mesmo valor)
            mud = []
            for l in brutos:
                p = preenchimento(_campo(l, C_PRODUTOS), _campo(l, C_SEGMENTO), conv.get(l["id"]))
                if p:
                    mud.append((l["id"], p))
            preenchido = dict(mud)          # pela conversa; a cotação (lida mais abaixo) vale mais e o Kommo é gravado depois dela
            try:
                marc = marcacoes_preco(k, INICIO)
                print(f"💲 Cartões marcados como cotação (hora do preço): {len(marc)}")
            except Exception as e:
                marc = {}
                print(f"⚠️ Não li as marcações de cotação do Kommo ({type(e).__name__}): segue sem")
            leads = []
            for l in brutos:
                c = conv.get(l["id"])
                prod, segc = _campo(l, C_PRODUTOS), _campo(l, C_SEGMENTO)
                vazio = not str(prod or "").strip() and not str(segc or "").strip()
                if l["id"] in preenchido:
                    prod, segc = preenchido[l["id"]]["produtos"], preenchido[l["id"]]["segmento"]
                meds = medidas_do_lead(prod, c)
                lr = ((l.get("_embedded") or {}).get("loss_reason") or [{}])
                motivo = (lr[0].get("name") if lr and isinstance(lr[0], dict) else None) or _campo(l, C_MOTIVO)
                leads.append({"id": l["id"], "loja": LOJAS.get(str(_campo(l, C_LOJA) or ""), SEM_LOJA), "entrou": _dia(l.get("created_at")),
                              "medidas": meds, "segs": segmentos_por_medida(meds, segc, c),
                              "cotou": any(_campo(l, f) for f in C_COTOU), "fechou": False, "compras": [],
                              "motivo": motivo if l.get("status_id") == PERDIDA else None, "conversa": bool(c),
                              "categorias": (c or {}).get("categorias") or [], "sem_estoque": bool((c or {}).get("sem_estoque")),
                              "preco_em": max([x for x in (_dt((c or {}).get("preco_em")), marc.get(l["id"])) if x], default=None),
                              "cli_ult": _dt((c or {}).get("cliente_ult")),
                              "frases": (c or {}).get("frases") or [],
                              "_vazio": vazio, "_cids": [x["id"] for x in (l.get("_embedded") or {}).get("contacts") or []]})
            com = [l for l in leads if l["medidas"]]
            print(f"📏 Com medida: {len(com)} · com a conversa lida: {sum(1 for l in com if l['conversa'])}")
            # telefones de TODOS os cartões (também os sem medida: para separar as vendas sem cartão, TI 07/12/2026)
            tel = telefones(k, {c for l in leads for c in l["_cids"]})
            for l in leads:
                l["tels"] = set().union(*[tel.get(c, set()) for c in l.pop("_cids")] or [set()])
            print(f"📞 Telefones lidos de {len(tel)} contatos (genéricos fora)")
            cot_tel, v_tel, v_cod, tel_por_cod = ler_analytics(cli, seg, INICIO - timedelta(days=1), hoje)
            # Produtos/Segmento pela cotação do televendas (vale mais que a conversa) e grava no Kommo
            prox, pela_cot = proximo_cartao(leads), {}
            for l in leads:
                if l.pop("_vazio"):
                    p = preenchimento_cotacao(l["entrou"], l["tels"], cot_tel, COT_ITENS, prox.get(l["id"]))
                    if p:
                        pela_cot[l["id"]] = p
                        c = conv.get(l["id"])
                        l["medidas"] = medidas_do_lead(p["produtos"], c)
                        l["segs"] = segmentos_por_medida(l["medidas"], p["segmento"], c)
            com = [l for l in leads if l["medidas"]]
            final = {**preenchido, **pela_cot}
            n_seg = Counter(s for p in pela_cot.values() for s in segs_texto(p["segmento"]) + (["Carga"] if "Carga" in str(p["segmento"]) else []))
            print(f"🧾 Produtos pela cotação do televendas (desde {COT_DESDE:%d/%m}): {len(pela_cot)} cartões · pela conversa: "
                  f"{len(set(preenchido) - set(pela_cot))} · sem segmento: {sum(1 for p in pela_cot.values() if not p['segmento'])} · "
                  f"segmentos {dict(n_seg)}")
            for lid, p in list(pela_cot.items())[:25]:
                print(f"   cartão {lid}: {p['produtos']} · {p['segmento'] or '(sem segmento)'}")
            DETALHES.update(kommo_para_preencher=len(final), kommo_pela_cotacao=len(pela_cot))
            if final and PREENCHER and not DRY:
                pk = preencher_kommo(k, list(final.items()))
                DETALHES["kommo_preenchidos"] = pk["feitos"]
                print(f"✍️ Produtos/Segmento preenchidos no Kommo: {pk['feitos']} de {len(final)} cartões")
                if pk["recusados"]:
                    DETALHES["kommo_recusados"] = len(pk["recusados"])
                    print(f"⚠️ Cartões que o Kommo recusou (pulados): {len(pk['recusados'])}")
                    for lid, motivo in pk["recusados"][:25]:
                        print(f"   cartão {lid}: {motivo}")
                if pk["parou"]:
                    DETALHES["kommo_parou"] = pk["parou"]
                    print(f"⚠️ O preenchimento parou no meio: {pk['parou']} (o que faltou fica para a próxima rodada; os números seguem)")
            else:
                print(f"✍️ Cartões que seriam preenchidos no Kommo: {len(final)} ({'teste' if DRY else 'desligado'})" if final else "✍️ Nenhum cartão novo para preencher")
            os_lista = ler_os(INICIO, hoje)
            nc = tirar_canceladas(v_tel, v_cod)
            if nc:
                print(f"🚫 Notas canceladas tiradas do 742591: {nc}")
            ligadas = cruzar(com, cot_tel, v_tel, v_cod, tel_por_cod, os_lista)
            dup = uma_venda_por_cartao(com)
            print(f"🔁 Vendas achadas em 2+ cartões (contadas só no último cartão): {dup}")
            DETALHES.update(canceladas_bi=nc, vendas_repetidas=dup)
            contadas = {i for l in com for c in l["compras"] for i in c.get("_ids") or ()}
            tels_kommo = set().union(*[l["tels"] for l in leads] or [set()])
            cot_kommo = {n for t in tels_kommo for _, n in cot_tel.get(t, [])}
            sc = vendas_sem_cartao(os_lista, ligadas, tels_kommo, cot_kommo, COT_TV, contadas)
            per = {"mes": (hoje.replace(day=1), hoje), "90d": (hoje - timedelta(days=89), hoje), "desde_0109": (INICIO, hoje)}
            sc_ids = {v["_id"] for v in sc}
            resumos = {}
            for p, (a, b) in per.items():   # "Este mês" (TI, 07/12/2026)
                vend = vendidos_por_medida(com, os_lista, contadas, sc_ids, a, b)
                resumos[p] = dict(montar(leads, a, b), sem_cartao=resumo_sem_cartao(sc, a, b), vendidos=vend["geral"], vendidos_lojas=vend["lojas"])
                top = sorted(vend["geral"].items(), key=lambda kv: -kv[1]["vendas"])[:5]
                print(f"🛞 {p}: vendidos no período (televendas) · top {[(m, v['vendas'], v['pneus']) for m, v in top]}")
            for p, r in resumos.items():
                s_ = r["sem_cartao"]
                print(f"📞 {p}: vendas com operador do televendas sem cartão do Kommo: {s_['vendas']} · origens "
                      f"{ {k: v['vendas'] for k, v in s_['origens'].items()} }")
            for p, r in resumos.items():
                g = r["geral"]
                print(f"📊 {p}: procuras {g['procuras']} · cotações {g['cotacoes']} · fechadas {g['fechadas']} · "
                      f"conv. cotação {g['conv_cotacao']} · conv. geral {g['conv_geral']} · perdas {g['perdas']}")
                print(f"   caminhos {r['caminhos']} · top {[(x['medida'], x['procuras']) for x in r['top_geral'][:5]]}")
            vendas = lista_vendas(com, sc)
            cartoes = lista_cartoes(com)
            print(f"🧾 Lista venda por venda: {len(vendas)} vendas de {len({v['lead_id'] for v in vendas})} cartões")
            DETALHES.update(vendas_lista=len(vendas), leads=len(leads), com_medida=len(com), conversas=len(conv), os=len(os_lista),
                            fechadas_90d=resumos["90d"]["geral"]["fechadas"])
            if DRY:
                print("TESTE: nada foi gravado."); return 0
            agora = datetime.now(timezone.utc).isoformat()
            H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
            cli.post(f"{cv.SUPABASE_URL}/rest/v1/mercado_resumo?on_conflict=periodo", headers=H,
                     json=[{"periodo": p, "dados": d, "atualizado_em": agora} for p, d in resumos.items()]).raise_for_status()
            cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/mercado_limpar", headers=cv._sb_headers(chave), json={})
            gravar_vendas(cli, chave, vendas)
            gravar_cartoes(cli, chave, cartoes)
        print("✅ Gravado.")
        registrar(chave, True, None, inicio)
        return 0
    except Exception as e:
        msg = f"{type(e).__name__}: {str(e)[:200]}"
        print("❌ Erro:", msg)
        registrar(chave, False, msg, inicio)
        return 1


if __name__ == "__main__":
    sys.exit(main())
