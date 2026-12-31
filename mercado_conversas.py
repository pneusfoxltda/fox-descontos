"""
mercado_conversas.py · Lê as conversas do Kommo pela API (integração privada "Robô Fox Mercado", escopo "Histórico de chats externos";
segredo KOMMO_TOKEN_CHATS) e guarda SÓ o resumo de cada cartão em mercado_conversas (SQL 49), com as MESMAS regras da função
kommo-mensagens (supabase/functions/kommo-mensagens/index.ts): medidas do cliente, medidas orçadas pela IA com o segmento, preço, datas,
"sem estoque", tipo de frase e as 3 últimas frases curtas (números → ••••). O texto inteiro não é guardado.
TI, 07/12/2026: o webhook da tela do Kommo só manda as mensagens RECEBIDAS; pela API vêm as duas (incoming = cliente, outgoing = IA/equipe).
  · GET /api/v4/talks (conversa → lead, updated_at) e GET /api/v4/talks/{talk_id}/messages (250 por página).
  · Continua de onde parou: conversa cujo cartão já foi lido pela API (fonte carga) depois da última mensagem é pulada.
Registro público: só contagens.
"""
import re, threading, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

KOMMO = "https://foxpneusltda.kommo.com/api/v4"
SEGS = ("Liso", "Misto", "Lameiro")
RX_MED = [re.compile(r"(\d{3})\s*[/\sxX-]\s*(\d{2})\s*(?:[/\s-]\s*)?(?:z?r)\s*-?\s*(\d{2}(?:[.,]5)?)", re.I),
          re.compile(r"(\d{3})\s*/\s*(\d{2})\s*[/-]\s*(\d{2}(?:[.,]5)?)"),
          re.compile(r"(?<![\d/])(\d{3})\s*/\s*(\d{2})\s+(\d{2}(?:[.,]5)?)(?![\d/,.])")]   # "185/65 15" (TI, 08/12/2026)
# Medida sem barra (TI, 31/12/2026: "175 70 14 é o mesmo que 175/70R14 e 185.65.15 é o mesmo que 185/65R15"): só no texto do CLIENTE.
# Aceita espaço, ponto, traço, x, barra invertida ou nada entre os números, com ou sem R/aro. Não vale: preço ("R$ 185.65 15", "185,65"),
# pedaço de telefone (2 números antes ou mais números colados depois) nem "15 dias", "15x", "15 reais".
_E = r"[ \t\xa0]*"
_NAO = r"(?!\d)(?![.,/-]\d)(?!" + _E + r"(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))"
RX_SOLTA = re.compile(r"(?<!\d)(?<!\d\d[ .\-])(?<!R\$)(?<!R\$ )([1-3]\d5)" + _E + r"[./\\x*-]?" + _E + r"([2-8][05])" + _E + r"[./\\x*,-]?" + _E +
                      r"(?:z?r|zp|aro|ar)?" + _E + r"[.:-]?" + _E + r"((?:1[2-9]|2[0-4])(?:[.,]5)?)" + _NAO, re.I)
RX_SOLTA_R = re.compile(r"(?<!\d)(?<!R\$)(?<!R\$ )([1-3]\d5)" + _E + "," + _E + r"([2-8][05])" + _E + r",?" + _E + r"(?:z?r|aro)" + _E + r"-?" + _E +
                        r"((?:1[2-9]|2[0-4])(?:[.,]5)?)" + _NAO, re.I)        # vírgula ("185,65 r15"): só com o R ou aro escrito
# Medida em polegadas (TI, 31/12/2026): 31X10.5R15 e parecidas (33X12.5R18, 30X9.5R15). O cliente escreve "31 10.5 r15", "3110.5r15",
# "31x10,50 r15", "31x1050r15", "31x10 r15"... Sai sempre 31X10.5R15.
_D, _L, _A = r"(2[7-9]|3\d|40)", r"(8|9|1[0-4])", r"(1[4-9]|2[0-2])"
RX_POL = re.compile(r"(?<!\d)" + _D + r"\s*x\s*" + _L + r"[.,]50?\s*(?:/\s*)?z?r\s*-?\s*" + _A + r"(?!\d)", re.I)          # como no cadastro
RX_POL_CLI = [
    re.compile(r"(?<![\d.,])(?<!R\$)(?<!R\$ )" + _D + _E + r"[x*/\\.-]?" + _E + _L + r"[.,]50?" + _E + r"[x*/\\-]?" + _E + r"(?:z?r|aro)" + _E + "-?" + _E + _A + _NAO, re.I),
    re.compile(r"(?<![\d.,])(?<!R\$)(?<!R\$ )" + _D + r"(?:" + _E + r"[x*/\\-]" + _E + r"|[ \t\xa0]+)" + _L + r"[.,]50?(?:" + _E + r"[x*/\\-]" + _E + r"|[ \t\xa0]+)" + _A + _NAO, re.I),
    re.compile(r"(?<![\d.,])(?<!R\$)(?<!R\$ )" + _D + _E + r"[x*/\\-]?" + _E + _L + _E + r"50?" + _E + r"[/-]?" + _E + r"(?:z?r|aro)" + _E + "-?" + _E + _A + _NAO, re.I),
    re.compile(r"(?<![\d.,])" + _D + _E + r"[x*]" + _E + _L + _E + r"(?:z?r|aro)" + _E + "-?" + _E + _A + _NAO, re.I)]
# Medida em partes (TI, 08/12/2026: "185/65" numa mensagem e "15" / "ARO 15" nas seguintes)
RX_PARCIAL = re.compile(r"(?<![\d/])(\d{3})\s*/\s*(\d{2})(?![\d/,.])")
RX_ARO_SO = re.compile(r"^\s*(?:aro|r)?\s*(\d{2}(?:[.,]5)?)\s*(?:aro)?\s*[.!]?\s*$", re.I)
RX_ARO = re.compile(r"\b(?:aro|r)\s*(\d{2}(?:[.,]5)?)\b", re.I)
JANELA_PARTES = 30 * 60          # o aro vale se vier em até 30 min, nas próximas 4 mensagens do cliente
RX_EX = re.compile(r"ex(?:emplo)?\s*[:.]?\s*\d{3}\s*/\s*\d{2}\s*r?\s*\d{2}", re.I)


def _sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")


def polegadas(texto, solto=False) -> list:
    """Medidas em polegadas no formato 31X10.5R15. solto = também os jeitos que o cliente escreve."""
    out = []
    for rx in [RX_POL] + (RX_POL_CLI if solto else []):
        for m in rx.finditer(str(texto or "")):
            v = f"{m.group(1)}X{m.group(2)}.5R{m.group(3)}"
            if v not in out:
                out.append(v)
    return out


def medidas(texto, solto=True) -> list:
    """solto = texto do cliente (aceita sem barra); nas linhas de orçamento da IA vale só o formato certo."""
    t = RX_EX.sub(" ", str(texto or ""))                        # "Ex: 175/65R14" da IA não conta
    out = []
    for rx in RX_MED + ([RX_SOLTA, RX_SOLTA_R] if solto else []):
        for m in rx.finditer(t):
            l, p, a = int(m.group(1)), int(m.group(2)), m.group(3).replace(",", ".")
            if 135 <= l <= 335 and 25 <= p <= 85 and 12 <= float(a) <= 24:
                v = f"{l}/{p}R{a}"
                if v not in out:
                    out.append(v)
    return out + polegadas(t, solto)


def segmento_de(texto) -> list:
    t = " " + _sem_acento(texto) + " "
    s = []
    if re.search(r"\b(liso|lisos|h\s*/\s*t|asfalto)\b", t):
        s.append("Liso")
    if re.search(r"\b(misto|mistos|a\s*/\s*t)\b", t):
        s.append("Misto")
    if re.search(r"\b(lameiro|lameiros|m\s*/\s*t|borrachudo|borrachudos|off\s*-?\s*road)\b", t):
        s.append("Lameiro")
    return s


CAT = {
    "preco": re.compile(r"\b(caro|cara|carissimo|mais barato|barato em outro|outro lugar faz|outra loja faz|faz por|ta salgado|preco alto|valor alto|muito alto|desconto|abaixa)\b"),
    "comprou_outro": re.compile(r"\b(ja comprei|comprei em outro|comprei la|fechei com outr|ja fechei|ja resolvi|ja troquei|comprei no)\b"),
    "sem_interesse": re.compile(r"\b(depois vejo|agora nao|so pesquisando|so cotando|vou ver|vou pensar|mais pra frente|mais para frente|nao tenho interesse|nao quero|outro dia|semana que vem|mes que vem)\b"),
}


def categorias(texto) -> list:
    t = " " + _sem_acento(texto) + " "
    return [k for k, rx in CAT.items() if rx.search(t)]


def frase(texto) -> str:
    t = re.sub(r"\s+", " ", re.sub(r"\d[\d\s.\-()]{3,}\d", "••••", str(texto or ""))).strip()
    return t[:100] if len(t) >= 3 else ""


def resumir(msg: dict) -> dict:
    texto = str(msg.get("texto") or "")
    if msg.get("cliente"):
        return {"cliente": True, "medidas": medidas(texto), "medidas_ia": [], "segmentos": segmento_de(texto), "preco": False,
                "sem_estoque": False, "categorias": categorias(texto), "frase": frase(texto)}
    ia = []
    for l in (x for x in texto.split("\n") if "⦿" in x):          # medida e segmento da IA só das linhas de orçamento "⦿ …"
        seg = segmento_de(l)
        for m in medidas(l, solto=False):
            v = f"{m}|{seg[0] if len(seg) == 1 else ''}"
            if v not in ia:
                ia.append(v)
    t = _sem_acento(texto)
    return {"cliente": False, "medidas": [], "medidas_ia": ia, "segmentos": [],
            "preco": "⦿" in texto and bool(re.search(r"por\s*\*?\s*r\$", texto, re.I)),
            "sem_estoque": bool(re.search(r"no momento nao temos|^\s*infelizmente", t)), "categorias": [], "frase": None}


def _aro(texto, sozinho_ok=True):
    t = str(texto or "").strip()
    m = (RX_ARO_SO.match(t) if sozinho_ok else None) or RX_ARO.search(t)
    if not m:
        return None
    a = m.group(1).replace(",", ".")
    return a if 12 <= float(a) <= 24 else None


def medidas_em_partes(msgs: list) -> list:
    """O cliente escreve a medida aos pedaços: "185/65" e depois "15" ou "ARO 15" (ou "185/65 aro 15" na mesma mensagem).
    msgs = mensagens do cartão em ordem. Só do cliente; só quando a mensagem não tem a medida inteira."""
    out = []
    cli = [m for m in msgs if m.get("cliente")]
    for i, m in enumerate(cli):
        texto = RX_EX.sub(" ", str(m.get("texto") or ""))
        if medidas(texto):
            continue
        for p in RX_PARCIAL.finditer(texto):
            l, pf = int(p.group(1)), int(p.group(2))
            if not (135 <= l <= 335 and 25 <= pf <= 85):
                continue
            a = _aro(texto[p.end():], sozinho_ok=False)          # "185/65 aro 15" na mesma mensagem
            if not a:
                for n in cli[i + 1:i + 5]:
                    if int(n.get("em") or 0) - int(m.get("em") or 0) > JANELA_PARTES:
                        break
                    if medidas(n.get("texto")) or RX_PARCIAL.search(str(n.get("texto") or "")):
                        break                                    # outra medida: não mistura
                    a = _aro(n.get("texto"))
                    if a:
                        break
            if a:
                v = f"{l}/{pf}R{a}"
                if v not in out:
                    out.append(v)
    return out


def agregar(lead: int, msgs: list) -> dict:
    """Várias mensagens de um cartão → um registro para mercado_juntar_lote (o mesmo formato da função kommo-mensagens)."""
    r = {"lead": lead, "medidas": [], "medidas_ia": [], "segmentos": [], "categorias": [], "frases": [], "sem_estoque": False,
         "preco_prim": None, "preco_ult": None, "cli_prim": None, "cli_ult": None}
    add = lambda k, vs: [r[k].append(v) for v in vs if v not in r[k]]
    for m in sorted(msgs, key=lambda m: int(m.get("em") or 0)):
        x = resumir(m)
        em = datetime.fromtimestamp(int(m.get("em") or time.time()), timezone.utc).isoformat()
        add("medidas", x["medidas"]); add("medidas_ia", x["medidas_ia"]); add("segmentos", x["segmentos"]); add("categorias", x["categorias"])
        if x["frase"]:
            r["frases"].append(x["frase"])
        r["sem_estoque"] = r["sem_estoque"] or x["sem_estoque"]
        if x["preco"]:
            r["preco_prim"] = r["preco_prim"] or em
            r["preco_ult"] = em
        if x["cliente"]:
            r["cli_prim"] = r["cli_prim"] or em
            r["cli_ult"] = em
    add("medidas", medidas_em_partes(sorted(msgs, key=lambda m: int(m.get("em") or 0))))
    r["frases"] = list(dict.fromkeys(r["frases"]))[-3:]
    return r


# ── Leitura pela API ────────────────────────────────────────────────────────────────────────────────────────────────────
class Chats:
    INTERVALO = 0.2          # no máximo 5 pedidos por segundo: a IA do Kommo usa a mesma conta (limite do Kommo ≈ 7/s)

    def __init__(self, token: str):
        self.cli = httpx.Client(timeout=60, headers={"Authorization": "Bearer " + token.strip(), "Accept": "application/hal+json"})
        self._trava, self._ultimo = threading.Lock(), 0.0

    def _esperar_vez(self):
        with self._trava:
            agora = time.time()
            espera = self._ultimo + self.INTERVALO - agora
            if espera > 0:
                time.sleep(espera)
            self._ultimo = max(agora, self._ultimo + self.INTERVALO)

    def get(self, rota: str, params=None):
        for t in range(7):
            self._esperar_vez()
            try:
                r = self.cli.get(KOMMO + rota, params=params or {})
            except httpx.TransportError:
                time.sleep(2 * (t + 1)); continue
            if r.status_code == 429:
                time.sleep(2 * (t + 1)); continue
            if r.status_code == 204:
                return None
            if r.status_code in (401, 402, 403):
                raise RuntimeError(f"o Kommo recusou a leitura das conversas ({r.status_code}): confira o KOMMO_TOKEN_CHATS e o escopo")
            r.raise_for_status()
            return r.json()
        raise RuntimeError("Kommo não respondeu (conversas)")

    def conversas(self, desde_ts: int) -> list:
        """Conversas de cartões (lead) atualizadas desde desde_ts → [(talk_id, lead_id, updated_at)]. O Kommo devolve da mais nova
        para a mais antiga (talk_id decrescente) e SEM o link de próxima página (conferido 07/12/2026): segue até uma página inteira
        mais antiga que desde_ts, ou até não vir nada novo."""
        out, pg, vistos = [], 1, set()
        while pg <= 2000:
            d = self.get("/talks", {"limit": 250, "page": pg})
            ts = ((d or {}).get("_embedded") or {}).get("talks") or []
            novos = [t for t in ts if t.get("talk_id") not in vistos]
            if not novos:
                return out
            for t in novos:
                vistos.add(t.get("talk_id"))
                leads = ((t.get("_embedded") or {}).get("leads") or [])
                lid = (leads[0].get("id") if leads else None) or (t.get("entity_id") if t.get("entity_type") == "lead" else None)
                if lid and int(t.get("updated_at") or 0) >= desde_ts:
                    out.append((int(t["talk_id"]), int(lid), int(t.get("updated_at") or 0)))
            if len(ts) < 250 or max(int(t.get("updated_at") or 0) for t in ts) < desde_ts:
                return out
            pg += 1
        return out

    def mensagens(self, talk_id: int) -> list:
        out, pg = [], 1
        while True:
            d = self.get(f"/talks/{talk_id}/messages", {"limit": 250, "page": pg})
            ms = ((d or {}).get("_embedded") or {}).get("messages") or []
            out += [{"cliente": m.get("type") == "incoming", "em": int(m.get("created_at") or 0), "texto": m.get("text") or ""}
                    for m in ms if m.get("text")]
            if len(ms) < 250:
                return out
            pg += 1


REGRA_PARTES = datetime(2026, 12, 31, 20, tzinfo=timezone.utc).timestamp()   # última mudança na leitura das medidas (sem barra e polegadas)


def ja_lida(conv: dict, updated_at: int) -> bool:
    """O cartão já foi lido pela API (fonte carga) depois da última mensagem desta conversa?
    Cartão sem medida do cliente, mas com orçamento da IA ou preço, lido antes da última mudança na leitura das medidas: lê de novo."""
    if not conv or "carga" not in str(conv.get("fonte") or ""):
        return False
    if not conv.get("medidas") and (conv.get("medidas_ia") or conv.get("preco_em")):
        updated_at = max(updated_at, REGRA_PARTES)
    try:
        lido = datetime.fromisoformat(str(conv["atualizado_em"]).replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        return False
    return lido >= updated_at


def ler_e_gravar(token: str, gravar, conv_banco: dict, desde_ts: int, minutos: float, log=print) -> dict:
    """Lê as conversas novas ou mudadas (as mais recentes primeiro) por até `minutos` e grava em lotes de 50 cartões.
    gravar(lote) → grava a lista de registros (agregar) no banco. Devolve as contagens."""
    ch = Chats(token)
    fim = time.time() + minutos * 60
    todas = ch.conversas(desde_ts)
    fila = sorted([t for t in todas if not ja_lida(conv_banco.get(t[1]), t[2])], key=lambda t: -t[2])
    log(f"💬 Conversas do Kommo desde 01/09: {len(todas)} · para ler agora: {len(fila)}")
    feitos, msgs, lote, por_lead = 0, 0, [], {}

    def uma(t):
        return t, ch.mensagens(t[0])

    with ThreadPoolExecutor(max_workers=4) as ex:
        for i in range(0, len(fila), 20):
            if time.time() > fim:
                break
            for (tid, lid, _), ms in ex.map(uma, fila[i:i + 20]):
                if ms:
                    por_lead.setdefault(lid, []).extend(ms)
                    msgs += len(ms)
                feitos += 1
            if len(por_lead) >= 50:
                gravar([agregar(l, m) for l, m in por_lead.items()])
                por_lead = {}
    if por_lead:
        gravar([agregar(l, m) for l, m in por_lead.items()])
    falta = len(fila) - feitos
    log(f"💬 Conversas lidas pela API: {feitos} ({msgs} mensagens)" + (f" · faltam {falta} (continua na próxima rodada)" if falta else ""))
    return {"conversas": len(todas), "lidas": feitos, "mensagens": msgs, "faltam": falta}
