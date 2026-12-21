"""
ligacoes_lojas.py
=================
Monta a lista de "Ligações das lojas" no FOXNET (tabela ligacoes do Supabase).
Mesma lógica do Apps Script das planilhas — que CONTINUA funcionando igual.

Roda TODOS os dias (inclusive sábado e domingo) às 7h, 10h, 15h e 18h de Porto Velho.
Toda rodada:
  1. IMPORTA as cotações dos dias ainda não importados (até ontem; no máximo 7),
     tirando quem já comprou (no dia da cotação ou depois), quem está nas duas
     colunas de agendados do Kommo (etapas 6 e 7, com ou sem data) e telefones
     repetidos (fica a cotação mais antiga). Normalmente o dia anterior entra às 7h;
     se o Analytics ainda não atualizou, entra na rodada seguinte.
  2. RECONFERE a lista dos últimos 30 dias:
       comprou (telefone nas vendas do Analytics) e a loja NÃO marcou
       "Venda ganha" (com a O.S.)                        → "Venda ganha televendas"
       agendado no Kommo depois                          → "agendou"
  3. DIVIDE os clientes sem responsável entre os vendedores ativos de cada loja
     (função distribuir_ligacoes do SQL 15; a sobra vai para quem ficou com menos).
  A lista começa nas cotações de 17/11/2026 (os 5 dias antes de 22/11; decisão do TI).

Aviso de erro: se a rodada falhar, ou se às 18h o dia anterior ainda não tiver
entrado na lista, a rodada termina com erro → o GitHub manda e-mail ao dono do
repositório, e o admin vê o aviso na tela das Ligações.

Segredos (GitHub → Settings → Secrets → Actions):
  ANALYTICS_LOGIN, ANALYTICS_SENHA, SUPABASE_SERVICE_KEY, KOMMO_TOKEN

Opcional: DRY_RUN=1 mostra o que faria, sem gravar nada.

⚠️ O registro do GitHub Actions é PÚBLICO: este script nunca escreve nome,
   telefone ou número de cotação de cliente no registro — só contagens.
"""

import os
import sys
from datetime import date, datetime, timedelta, timezone

import re as _re

import time
import httpx
from urllib.parse import quote

import conferir_vendas_movere as cv   # login/relatórios do Analytics e utilidades

ROBO = "ligacoes_lojas"
REL_COT, DASH_COT = 782403, 782276       # "Validação Cotações rápidas televendas"
REL_VENDAS = cv.REL_VENDAS               # vendas de todas as lojas (sem filtro do dashboard)
KOMMO = "https://foxpneusltda.kommo.com/api/v4"
FUNIL = 11611467
ETAPAS = [112913852, 89179011]           # 6 - AGENDADOS (IA), 7 - AGENDADO
LOJAS_IGNORADAS = {"ATACADO"}            # igual ao Apps Script
DIAS_RECONFERIR = 30
MAX_DIAS_IMPORTAR = 7
INICIO = date(2026, 11, 17)              # primeiras cotações da lista (decisão do TI: os últimos 5 dias)
DIAS_REVISAR = 5                         # toda rodada confere de novo os últimos 5 dias de cotação
# Se o cliente comprou e a loja não marcou "Venda ganha" → "Venda ganha televendas"
ABERTOS = ("pendente", "nao_atende", "retornar", "aguardando_wa", "sem_interesse", "agendou", "venda_perdida")
SEM_CONTATO = ("pendente", "nao_atende", "retornar", "aguardando_wa")                 # podem virar "agendou"
ROBO_MOVERE, ROBO_KOMMO = "Robô (Movere)", "Robô (Kommo)"

RESUMO = {"inicio": None, "inseridas": 0, "comprou": 0, "agendou": 0, "abertas": 0, "divididos": 0}
# Detalhes da rodada para o 🩺 Monitor (só contagens e etapas; nunca nome ou telefone de cliente)
DETALHES = {}
HORA_ULTIMA_RODADA = 17     # a rodada das 18h (com folga de atraso do GitHub) é a última do dia
# O dia D só é importado a partir das 6h de D+1: de madrugada o Analytics ainda está carregando o dia
# (em 21/11, à 1h30, o 20/11 tinha só 3 cotações). A data existe no calendário do Analytics mesmo sem
# dados, então "a data existe" não serve para saber se o dia chegou.
HORA_MIN_IMPORTAR = 6
STATUS_COMPROU = "venda_televendas"
# Cotações dos VENDEDORES DAS LOJAS (decisão do TI, 25/11/2026): mesmo relatório SEM o filtro do televendas;
# quem cotou (coluna "Vendedor") é o responsável. Só as 8 lojas das Ligações. Gerente, férias, desativado ou
# não cadastrado → divisão automática. SQL 31 (ligacoes.origem, perfis.nome_movere, ligacoes_nomes_movere).
LOJAS_COTACAO_LOJA = {"MATRIZ", "C.AUTO PVH", "ARIQUEMES", "JI-PARANA", "CACOAL", "C.AUTO VLH", "PARINTINS", "XAPURI"}
INICIO_LOJA = date(2026, 11, 24)          # primeiras cotações das lojas na lista (decisão do TI: desde 24/11)
# Decisão do TI (01/12/2026): a partir de hoje NENHUMA cotação do televendas entra na lista (só as das lojas). As que já estão
# na lista continuam (com a reconferência de venda e Kommo). O relatório do televendas ainda é lido: separa as cotações das lojas.
SEM_TELEVENDAS_DESDE = date(2026, 12, 1)


def entra_na_lista(c: dict, hoje: date, tv_desde: date = None) -> bool:
    """Cotação do televendas só entra na lista em rodadas antes de SEM_TELEVENDAS_DESDE ou, com o interruptor do
    /admin em "Sim" (SQL 45), as cotações do dia `tv_desde` em diante; as das lojas sempre."""
    if c.get("origem") == "loja" or hoje < SEM_TELEVENDAS_DESDE:
        return True
    return tv_desde is not None and c["data"] >= tv_desde


def televendas_desde(cli, chave):
    """Interruptor "Cotações do televendas vão para as Ligações" (SQL 45): a data a partir da qual entram,
    ou None (Não, ou o SQL 45 ainda não rodou)."""
    try:
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_config?select=ligado,desde&chave=eq.televendas_nas_ligacoes",
                    headers=cv._sb_headers(chave))
        if r.status_code != 200 or not r.json():
            return None
        c = r.json()[0]
        return date.fromisoformat(c["desde"]) if c.get("ligado") and c.get("desde") else None
    except Exception:
        return None


# ── Kommo ─────────────────────────────────────────────────────────────────────
def data_do_campo(f: dict):
    """Data de um campo do Kommo (data, data e hora, ou texto como 26/11 ou 26/11/2026)."""
    for v in f.get("values") or []:
        x = v.get("value")
        if x in (None, ""):
            continue
        if isinstance(x, (int, float)) or (isinstance(x, str) and x.strip().isdigit()):
            return datetime.fromtimestamp(int(x), cv.TZ_LOJA).date()
        t = str(x).strip()
        m = _re.match(r"(\d{4})-(\d{2})-(\d{2})", t)
        if m:
            return date(int(m[1]), int(m[2]), int(m[3]))
        m = _re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)
        if m:
            hoje = datetime.now(cv.TZ_LOJA).date()
            ano = int(m[3]) if m[3] else hoje.year
            ano += 2000 if ano < 100 else 0
            try:
                d = date(ano, int(m[2]), int(m[1]))
            except ValueError:
                return None
            if not m[3] and d < hoje - timedelta(days=60):   # 05/01 escrito em dezembro → ano que vem
                d = date(ano + 1, d.month, d.day)
            return d
    return None


def prioridade_campo(f: dict):
    """Campo do lead com a data do agendamento: "Data da visita" (o certo, confirmado pelo TI);
    na falta dele, outro campo de data com "visita" ou "agend" no nome. None = não serve."""
    nome = str(f.get("field_name") or "").strip().lower()
    if nome == "data da visita":
        return 0
    if f.get("field_type") in ("date", "date_time") and ("visita" in nome or "agend" in nome):
        return 1
    return None


def eh_campo_agendamento(f: dict) -> bool:
    return prioridade_campo(f) is not None


def telefones_kommo(cli: httpx.Client, token: str):
    """Leads nas etapas de agendamento → (telefones, {telefone: data do agendamento}).
    Telefone = últimos 8 dígitos. A data vem do campo do lead com "agend" no nome."""
    h = {"Authorization": "Bearer " + token.strip()}

    def get(url):
        r = cli.get(url, headers=h)
        if r.status_code == 204:
            return None
        if r.status_code == 401:
            raise RuntimeError("token do Kommo expirado ou inválido (401)")
        if r.status_code >= 300:
            raise RuntimeError(f"Kommo respondeu {r.status_code}")
        return r.json()

    contatos, data_contato, campos_data, com_data, leads, usados = set(), {}, set(), 0, 0, {}
    for etapa in ETAPAS:
        pagina = 1
        while True:
            d = get(f"{KOMMO}/leads?filter%5Bstatuses%5D%5B0%5D%5Bpipeline_id%5D={FUNIL}"
                    f"&filter%5Bstatuses%5D%5B0%5D%5Bstatus_id%5D={etapa}&with=contacts&limit=250&page={pagina}")
            if not d:
                break
            for lead in (d.get("_embedded") or {}).get("leads") or []:
                leads += 1
                quando, melhor, campo = None, 9, ""
                for f in lead.get("custom_fields_values") or []:
                    if f.get("field_type") in ("date", "date_time"):
                        campos_data.add(str(f.get("field_name") or ""))   # só o NOME do campo (sem dados do cliente)
                    pr = prioridade_campo(f)
                    if pr is not None and pr < melhor:
                        d_ = data_do_campo(f)
                        if d_:
                            quando, melhor, campo = d_, pr, str(f.get("field_name") or "")
                if quando:
                    com_data += 1
                    usados[campo] = usados.get(campo, 0) + 1
                for c in ((lead.get("_embedded") or {}).get("contacts") or []):
                    contatos.add(c["id"])
                    if quando and (c["id"] not in data_contato or quando > data_contato[c["id"]]):
                        data_contato[c["id"]] = quando
            if not (d.get("_links") or {}).get("next"):
                break
            pagina += 1
    print(f"📅 Kommo: {leads} lead(s) agendado(s), {com_data} com data de agendamento"
          + (" (" + ", ".join(f"{n}: {q}" for n, q in sorted(usados.items())) + ")" if usados else "")
          + (f" · campos de data nos leads: {', '.join(sorted(campos_data))}" if campos_data else " · nenhum campo de data nos leads"))

    tels, datas, ids = set(), {}, sorted(contatos)
    for i in range(0, len(ids), 40):          # lotes de 40 (limite de tamanho da URL)
        q = "&".join(f"filter%5Bid%5D%5B%5D={x}" for x in ids[i:i + 40])
        d = get(f"{KOMMO}/contacts?{q}&limit=250")
        if not d:
            continue
        for c in (d.get("_embedded") or {}).get("contacts") or []:
            quando = data_contato.get(c.get("id"))
            for f in c.get("custom_fields_values") or []:
                if f.get("field_code") == "PHONE":
                    for v in f.get("values") or []:
                        for k in cv.chaves_tel(v.get("value")):
                            tels.add(k)
                            if quando and (k not in datas or quando > datas[k]):
                                datas[k] = quando
    return tels, datas


# ── Analytics ─────────────────────────────────────────────────────────────────
def filtro_dias(uris: list) -> str:
    return f"[{cv._md()}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in uris)})"


_MEDIDA = [_re.compile(r"(\d{3})\s*/\s*(\d{2})\s*Z?R\s*(\d{2}(?:[.,]5)?)", _re.I),
           _re.compile(r"(\d{1,2}[.,]\d{2})\s*[-–]\s*(\d{2})"),
           _re.compile(r"(\d{2,3})\s*[xX]\s*(\d{1,2}[.,]\d{2})\s*R\s*(\d{2})", _re.I)]


def medida_de(texto: str):
    """Medida do pneu na descrição do item: '255/50R20 LISO ALENZA' → '255/50R20'."""
    t = str(texto or "")
    m = _MEDIDA[0].search(t)
    if m:
        return f"{m.group(1)}/{m.group(2)}R{m.group(3).replace(',', '.')}"
    m = _MEDIDA[1].search(t)
    if m:
        return f"{m.group(1).replace(',', '.')}-{m.group(2)}"
    m = _MEDIDA[2].search(t)
    if m:
        return f"{m.group(1)}X{m.group(2).replace(',', '.')}R{m.group(3)}"
    return None


def cotacoes(linhas: list) -> list:
    """CSV de cotações → uma linha por cotação (valor somado), mais antigas primeiro.
    Colunas (igual ao Apps Script): Cotação, Cliente, Telefone, Período,
    Estabelecimento, NomeOperador, Vendedor, Item, Valor Total."""
    grupos = {}
    for r in linhas[1:]:
        if len(r) < 9:
            continue
        cot, cli_, tel, per, est, op, _, item, val = r[:9]
        d = cv.data_br(per)
        if not cot or d is None:
            continue
        g = grupos.setdefault(cot, {"cotacao": cot.strip(), "cliente": cli_.strip(), "telefone": tel.strip(),
                                    "data": d, "loja": est.strip(), "operador": op.strip(), "vendedor": r[6].strip(),
                                    "valor": 0.0})
        g["valor"] += cv.numero_br(val)
        if not g.get("medida"):
            g["medida"] = medida_de(item)
    lista = sorted(grupos.values(), key=lambda x: (x["data"], x["cotacao"]))
    for g in lista:
        g["valor"] = round(g["valor"], 2)
    return lista


def comprou_desde(tel: str, desde: date, vendas: dict):
    """Primeira data de compra do telefone no dia `desde` ou depois (None se não comprou)."""
    datas = [d for k in cv.chaves_tel(tel) for (d, _) in vendas.get(k, []) if d >= desde]
    return min(datas) if datas else None


# ── Regras (testáveis sem rede) ───────────────────────────────────────────────
def usa_kommo(c: dict) -> bool:
    """O agendamento do Kommo é do televendas (TI, 11/12/2026): só vale para as cotações do televendas. Nas da loja
    (e nas ligações não atendidas) só conta o "Agendou" que o próprio vendedor marcar."""
    return (c.get("origem") or "televendas") == "televendas"


def escolher_novas(cots: list, vendas: dict, agendados: set, ja_existem: set, tel_abertos: set, cot_vendidas: set = frozenset(),
                   tel_vendidos: dict = None):
    """Decide quais cotações entram na lista. Devolve (novas, contagem dos motivos).
    cot_vendidas = nº das cotações que já viraram O.S. com nota de venda (API do Movere): não entram.
    tel_vendidos = {tel_chave: [vendida da lista]}: o mesmo cliente já comprou com outra cotação da lista, no dia desta
    cotação ou depois → entra já fechada como "Mesma venda da cotação N" (c["mesma_venda_de"]), nunca como pendente."""
    motivos = {"comprou": 0, "agendou": 0, "repetido": 0, "ja_importada": 0, "loja_ignorada": 0, "mesma_venda": 0}
    vistos, novas = set(), []
    for c in cots:
        if c["cotacao"] in ja_existem:
            motivos["ja_importada"] += 1
            continue
        if c["loja"].upper() in LOJAS_IGNORADAS:
            motivos["loja_ignorada"] += 1
            continue
        chaves = cv.chaves_tel(c["telefone"])
        irma = venda_da_irma(chaves, c["data"], c["cotacao"], tel_vendidos or {}, c.get("medida"))
        if irma:
            motivos["mesma_venda"] += 1
            vistos |= chaves
            novas.append({**c, "mesma_venda_de": irma["cotacao"], "mesma_venda_resp": irma.get("responsavel_id"),
                          "mesma_venda_resp_nome": irma.get("responsavel_nome")})
            continue
        if c["cotacao"] in cot_vendidas or (not outra_medida_comprada(chaves, c["data"], c.get("medida"), tel_vendidos or {})
                                            and comprou_desde(c["telefone"], c["data"], vendas)):
            motivos["comprou"] += 1
            continue
        if usa_kommo(c) and chaves & agendados:
            motivos["agendou"] += 1
            continue
        if chaves and (chaves & vistos or chaves & tel_abertos):
            motivos["repetido"] += 1
            continue
        vistos |= chaves
        novas.append(c)
    return novas, motivos


STATUS_VENDIDO = ("venda_ganha", STATUS_COMPROU, "comprou")
STATUS_MESMA = "mesma_venda"


def lotes_iguais(linhas, tamanho=500):
    """Separa as linhas em lotes em que todas têm os MESMOS campos (o PostgREST dá 400 "All object keys must
    match" quando um lote mistura, ex.: as "Mesma venda" com status e as novas sem; erro de 20/12/2026)."""
    grupos = {}
    for l in linhas:
        grupos.setdefault(tuple(sorted(l)), []).append(l)
    for g in grupos.values():
        for i in range(0, len(g), tamanho):
            yield g[i:i + tamanho]


def dia_da_venda(l: dict):
    """Dia da venda de uma linha vendida da lista: o dia da compra achada pelo robô ou o dia em que a loja marcou "Venda ganha"."""
    if l.get("comprou_em"):
        return date.fromisoformat(str(l["comprou_em"])[:10])
    if l.get("status_em"):
        return datetime.fromisoformat(str(l["status_em"]).replace("Z", "+00:00")).astimezone(cv.TZ_LOJA).date()
    return None


def _medidas(m) -> set:
    return {x for x in _re.split(r"[,;/]\s+|\s*\|\s*", str(m or "").upper().replace(" ", "")) if x} if m else set()


def mesma_medida(a, b) -> bool:
    """A cotação é do MESMO pneu (TI, 20/12/2026): só junta como "mesma venda" quando as duas têm medida e ela é a mesma.
    Cliente que cotou 175/70R14 e comprou 205/55R16 tem outra necessidade: a cotação continua aberta."""
    ma, mb = _medidas(a), _medidas(b)
    return bool(ma and mb and ma & mb)


def mapa_vendidos(vendidas: list) -> dict:
    """Linhas vendidas da lista → {tel_chave: [{cotacao, dia, responsavel_id, responsavel_nome}]}."""
    m = {}
    for l in vendidas:
        dia = dia_da_venda(l)
        if l.get("tel_chave") and dia:
            m.setdefault(l["tel_chave"], []).append({"cotacao": l["cotacao"], "dia": dia, "medida": l.get("medida"), "responsavel_id": l.get("responsavel_id"),
                                                     "responsavel_nome": l.get("responsavel_nome")})
    return m


def venda_da_irma(chaves, data_cot: date, cotacao: str, tel_vendidos: dict, medida=None):
    """A venda do mesmo cliente (outra cotação) da MESMA medida, no dia desta cotação ou depois; a 1ª que serve. None se não tem."""
    cands = [v for k in chaves for v in tel_vendidos.get(k, []) if v["cotacao"] != cotacao and v["dia"] >= data_cot
             and mesma_medida(medida, v.get("medida"))]
    return min(cands, key=lambda v: (v["dia"], v["cotacao"])) if cands else None


def juntar_mesma_venda(abertas: list, vendidas: list, mudancas: list, cot_vendidas=frozenset()):
    """Cliente com várias cotações que comprou: conta UMA venda só, por MEDIDA (TI, 20/12/2026).
    Ex.: cotação 1 175/75R14 · cotação 2 265/65R18 · cotação 3 265/65R18 e comprou com a 3:
      a 3 vira a venda, a 2 vira "Mesma venda da cotação 3" e a 1 (outra medida) CONTINUA PENDENTE.
    · Compra achada pelo robô (pelo telefone): a venda é a cotação que virou a O.S. (cot_vendidas) ou, sem saber, a mais nova;
      se a venda já estava na lista (a loja marcou ou o robô achou antes), vale aquela.
    · As outras cotações abertas do mesmo telefone feitas até o dia da venda: mesma medida → "Mesma venda da cotação N";
      medida diferente → continuam abertas (o robô não marca "Venda televendas"); sem medida → como antes.
    · Cotação feita DEPOIS da compra é negociação nova: continua aberta.
    Devolve (mudancas sem as que viraram mesma venda nem as de outra medida, [{"id", "de"}])."""
    por_id = {l["id"]: l for l in abertas}
    ja = mapa_vendidos(vendidas)
    comp = [m for m in mudancas if m["status"] == STATUS_COMPROU and por_id.get(m["id"], {}).get("tel_chave")]
    grupos = {}
    for m in comp:
        grupos.setdefault((por_id[m["id"]]["tel_chave"], m["comprou_em"]), []).append(m)
    mesmas, tirar, vend = {}, set(), list(vendidas)
    for (tel, dia), ms in grupos.items():
        ls = [por_id[m["id"]] for m in ms]
        d = date.fromisoformat(str(dia)[:10])
        existentes = [v for v in ja.get(tel, []) if v["dia"] >= d]       # a venda já está na lista
        ganhas = [l for l in ls if l["cotacao"] in cot_vendidas]
        if not ganhas and not existentes:
            ganhas = [max(ls, key=lambda l: (l["data_cotacao"], l["cotacao"]))]
        refs = [{"cotacao": l["cotacao"], "medida": l.get("medida")} for l in ganhas] + existentes
        for l in ganhas:
            vend.append({"cotacao": l["cotacao"], "tel_chave": tel, "comprou_em": dia, "medida": l.get("medida"),
                         "responsavel_id": l.get("responsavel_id"), "responsavel_nome": l.get("responsavel_nome")})
        for l in ls:
            if l in ganhas:
                continue
            igual = next((r for r in refs if mesma_medida(l.get("medida"), r.get("medida"))), None)
            if igual:
                mesmas[l["id"]] = igual["cotacao"]
            elif _medidas(l.get("medida")) and any(_medidas(r.get("medida")) for r in refs):
                tirar.add(l["id"])          # outra medida: o cliente não comprou ESTE pneu, continua aberta
    tv = mapa_vendidos(vend)
    em_comp = {m["id"] for m in comp}
    for l in abertas:
        if l["id"] in em_comp or not l.get("tel_chave"):
            continue
        irma = venda_da_irma({l["tel_chave"]}, date.fromisoformat(l["data_cotacao"]), l["cotacao"], tv, l.get("medida"))
        if irma:
            mesmas[l["id"]] = irma["cotacao"]
    return ([m for m in mudancas if m["id"] not in mesmas and m["id"] not in tirar],
            [{"id": i, "de": d} for i, d in mesmas.items()])


def outra_medida_comprada(chaves, data_cot: date, medida, tel_vendidos: dict) -> bool:
    """O cliente comprou depois desta cotação, mas a venda na lista é de OUTRA medida: esta cotação continua valendo."""
    vs = [v for k in chaves for v in tel_vendidos.get(k, []) if v["dia"] >= data_cot]
    return bool(_medidas(medida) and vs and all(_medidas(v.get("medida")) and not mesma_medida(medida, v.get("medida")) for v in vs))


def _palavras(nome) -> list:
    import unicodedata
    t = unicodedata.normalize("NFD", str(nome or "")).encode("ascii", "ignore").decode().upper()
    return [w for w in _re.split(r"[^A-Z]+", t) if w and w not in ("DA", "DE", "DO", "DAS", "DOS", "E")]


def casar_vendedor(nome_movere: str, loja: str, perfis: list):
    """Quem é, nas Ligações, o vendedor do Movere? 1º pelo "Nome no Movere" do /admin; senão, se TODAS as
    palavras do nome cadastrado (ex.: "Edileia Brito") estão no nome do Movere ("EDILEIA BRITO DA SILVA")
    e só uma pessoa da loja bate. Devolve o perfil (qualquer função) ou None."""
    alvo = _palavras(nome_movere)
    if not alvo:
        return None
    da_loja = [p for p in perfis if (p.get("loja") or "").upper() == loja.upper()]
    for p in da_loja:
        if p.get("nome_movere") and _palavras(p["nome_movere"]) == alvo:
            return p
    batem = [p for p in da_loja if not p.get("nome_movere") and _palavras(p.get("nome"))
             and set(_palavras(p.get("nome"))) <= set(alvo) and _palavras(p.get("nome"))[0] == alvo[0]]
    return batem[0] if len(batem) == 1 else None


def quem_cotou(c: dict, perfis: list):
    """Cotação da loja (TI, 03/12/2026): ("vendedor", perfil) = do próprio vendedor da loja, vai para ele ·
    ("divisao", perfil) = do GERENTE da loja (ou vendedor de férias/desativado), dividida entre os vendedores ·
    ("fora", perfil|None) = de quem não é vendedor nem gerente da loja (atacado, televendas, outro setor): NÃO entra.
    Loja sem nenhum vendedor/gerente cadastrado nas Ligações: tudo vai para a divisão (como antes), para não perder cotações."""
    p = casar_vendedor(c.get("vendedor"), c["loja"], perfis)
    if p and p.get("papel_ligacoes") == "vendedor":
        return ("vendedor" if p.get("ativo") and not p.get("ferias") else "divisao"), p
    if p and p.get("papel_ligacoes") == "gerente":
        return "divisao", p
    equipe = [x for x in perfis if (x.get("loja") or "").upper() == c["loja"].upper() and x.get("papel_ligacoes") in ("vendedor", "gerente")]
    return ("fora" if equipe else "divisao"), p


def responsavel_loja(c: dict, perfis: list):
    """Cotação da loja → (perfil responsável ou None = divisão automática, perfil reconhecido ou None)."""
    sit, p = quem_cotou(c, perfis)
    return (p if sit == "vendedor" else None), p


def apelido(p: dict) -> str:
    return (p.get("apelido") or "").strip() or (str(p.get("nome") or "").strip().split(" ")[0].capitalize())


def separar_loja(sem_filtro: list, televendas: list) -> list:
    """Do relatório sem o filtro do televendas, só as cotações feitas nas 8 lojas pelos vendedores."""
    cot_tv = {c["cotacao"] for c in televendas}
    ops_tv = {c["operador"] for c in televendas if c["operador"]}
    out = []
    for c in sem_filtro:
        if c["cotacao"] in cot_tv or (c["operador"] and c["operador"] in ops_tv):
            continue
        if c["loja"].upper() not in LOJAS_COTACAO_LOJA or c["data"] < INICIO_LOJA:
            continue
        out.append({**c, "origem": "loja"})
    return out


def data_kommo(tel, datas: dict):
    ds = [datas[k] for k in cv.chaves_tel(tel) if k in datas]
    return max(ds) if ds else None


def reconferir(abertas: list, vendas: dict, agendados: set, datas: dict = None) -> list:
    """Lista aberta → mudanças: comprou (prioridade), agendou no Kommo, ou data do agendamento do Kommo.
    A data do Kommo entra quando a lista está sem data ou com uma data mais antiga (fica a mais recente)."""
    datas, mudancas = datas or {}, []
    for l in abertas:
        dia = comprou_desde(l.get("telefone"), date.fromisoformat(l["data_cotacao"]), vendas)
        quando = data_kommo(l.get("telefone"), datas) if usa_kommo(l) else None
        if dia:
            mudancas.append({"id": l["id"], "status": STATUS_COMPROU, "comprou_em": dia.isoformat(), "quem": ROBO_MOVERE})
        elif usa_kommo(l) and l["status"] in SEM_CONTATO and cv.chaves_tel(l.get("telefone")) & agendados:
            m = {"id": l["id"], "status": "agendou", "quem": ROBO_KOMMO}
            if quando:
                m["agendado_para"] = quando.isoformat()
            mudancas.append(m)
        elif l["status"] == "agendou" and quando and (not l.get("agendado_para") or quando.isoformat() > l["agendado_para"]):
            mudancas.append({"id": l["id"], "status": "agendou", "agendado_para": quando.isoformat(),
                             "so_data": True, "quem": ROBO_KOMMO})
    return mudancas


def dias_para_importar(ultima, hoje: date) -> list:
    """Dias depois do último importado até ontem (no máximo 7, nunca antes do INICIO).
    Primeira vez: desde o INICIO."""
    ontem = hoje - timedelta(days=1)
    inicio = (ultima + timedelta(days=1)) if ultima else INICIO
    inicio = max(inicio, hoje - timedelta(days=MAX_DIAS_IMPORTAR), INICIO)
    return [inicio + timedelta(days=i) for i in range((ontem - inicio).days + 1)]


def dias_para_revisar(ultima, dias: list, hoje: date) -> list:
    """Os últimos DIAS_REVISAR dias de cotação que já passaram pela importação (até o último importado),
    para pegar cotações que chegaram atrasadas no Analytics ou dias que ficaram de fora. Sem repetir."""
    if not ultima:
        return []
    inicio = max(INICIO, hoje - timedelta(days=DIAS_REVISAR))
    return [inicio + timedelta(days=i) for i in range((ultima - inicio).days + 1)
            if inicio + timedelta(days=i) not in dias]


# ── Supabase ──────────────────────────────────────────────────────────────────
def sb_get(cli, chave, caminho):
    """GET no Supabase. O banco entrega no máximo 1000 linhas por vez: quando o caminho pede mais
    (limit > 1000), busca em partes até acabar."""
    m = _re.search(r"[?&]limit=(\d+)", caminho)
    if not m or int(m.group(1)) <= 1000:
        return _sb_get_parte(cli, chave, caminho)
    base, linhas = _re.sub(r"[?&]limit=\d+", "", caminho), []
    sep = "&" if "?" in base else "?"
    while True:
        parte = _sb_get_parte(cli, chave, f"{base}{sep}limit=1000&offset={len(linhas)}")
        linhas += parte
        if len(parte) < 1000:
            return linhas


def _sb_get_parte(cli, chave, caminho):
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/{caminho}", headers=cv._sb_headers(chave))
    if r.status_code == 404 or (r.status_code == 400 and "ligacoes" in r.text):
        raise RuntimeError("falta rodar o SQL 12_ligacoes.sql no Supabase")
    r.raise_for_status()
    return r.json()


def registrar_rodada(ok: bool, mensagem: str = None, teste: bool = False):
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        return
    agora = datetime.now(timezone.utc)
    corpo = {"robo": ROBO, "ok": ok, "teste": teste,
             "inicio": (RESUMO["inicio"] or agora).isoformat(), "fim": agora.isoformat(),
             "conferidos": RESUMO["abertas"], "encontrados": RESUMO["comprou"] + RESUMO["agendou"],
             "mensagem": (mensagem or "")[:300] or None, "detalhes": dict(DETALHES, **{k: v for k, v in RESUMO.items() if k != "inicio"})}
    try:
        with httpx.Client(timeout=20) as cli:
            r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes",
                         headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
            if r.status_code == 400:   # SQL 18 (coluna "detalhes") ainda não rodou: grava sem os detalhes
                corpo.pop("detalhes")
                cli.post(f"{cv.SUPABASE_URL}/rest/v1/robo_execucoes",
                         headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não consegui registrar a rodada: {type(e).__name__}")


# ── Principal ─────────────────────────────────────────────────────────────────
def main() -> int:
    segredos = {n: os.environ.get(n, "").strip() for n in
                ("SUPABASE_SERVICE_KEY", "ANALYTICS_LOGIN", "ANALYTICS_SENHA", "KOMMO_TOKEN")}
    segredos["ANALYTICS_SENHA"] = os.environ.get("ANALYTICS_SENHA", "")
    faltam = [n for n, v in segredos.items() if not v]
    if faltam:
        raise RuntimeError("faltam segredos no GitHub: " + ", ".join(faltam))
    chave = segredos["SUPABASE_SERVICE_KEY"]
    dry = os.environ.get("DRY_RUN", "") == "1"
    RESUMO["inicio"] = datetime.now(timezone.utc)
    hoje = datetime.now(cv.TZ_LOJA).date()

    with httpx.Client(timeout=60) as cli:
        # Coluna "medida" (SQL 14) já existe?
        tem_medida = cli.get(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?select=medida&limit=1",
                             headers=cv._sb_headers(chave)).status_code == 200
        if not tem_medida:
            print("⚠️ Falta rodar o SQL 14 (coluna da medida): sigo sem a medida do pneu.")
        # Cotações das lojas (SQL 31): coluna ligacoes.origem e perfis.nome_movere
        tem_origem = cli.get(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?select=origem&limit=1",
                             headers=cv._sb_headers(chave)).status_code == 200
        # "Mesma venda da cotação N" (SQL 77): cliente com várias cotações que comprou conta 1 venda só
        tem_mesma = cli.get(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?select=mesma_venda_de&limit=1",
                            headers=cv._sb_headers(chave)).status_code == 200
        if not tem_mesma:
            print("ℹ️ Falta rodar o SQL 77: as cotações do mesmo cliente que comprou ainda não são juntadas.")
        perfis = []
        if tem_origem:
            perfis = sb_get(cli, chave, "perfis?select=id,nome,apelido,loja,papel_ligacoes,ativo,ferias,nome_movere&limit=5000")
        else:
            print("ℹ️ Falta rodar o SQL 31: as cotações dos vendedores das lojas ainda não entram.")
        tv_desde = televendas_desde(cli, chave)
        print("📞 Cotações do televendas nas Ligações: " + (f"SIM (desde {tv_desde.strftime('%d/%m')})" if tv_desde else "não"))
        DETALHES.update(televendas_nas_ligacoes=tv_desde.isoformat() if tv_desde else None)
        # Estado atual da lista
        ult = sb_get(cli, chave, "ligacoes?select=data_cotacao&order=data_cotacao.desc&limit=1")
        ultima = date.fromisoformat(ult[0]["data_cotacao"]) if ult else None
        desde = (hoje - timedelta(days=DIAS_RECONFERIR)).isoformat()
        abertas = sb_get(cli, chave, "ligacoes?select=id,cotacao,telefone,tel_chave,data_cotacao,status,agendado_para" + (",medida" if tem_medida else "") +
                                     (",responsavel_id,responsavel_nome" if tem_mesma else "") +
                                     (",origem" if tem_origem else "") +
                                     f"&status=in.({','.join(ABERTOS)})&data_cotacao=gte.{desde}&limit=10000")
        # Já vendidas na lista (robô ou loja): a outra cotação do mesmo cliente, feita até o dia da venda, é a mesma venda
        vendidas = sb_get(cli, chave, "ligacoes?select=cotacao,tel_chave,status,comprou_em,status_em,responsavel_id,responsavel_nome,medida"
                                      f"&status=in.({','.join(STATUS_VENDIDO)})&data_cotacao=gte.{desde}&tel_chave=not.is.null&limit=20000") if tem_mesma else []
        # Cotações já na lista sem a medida (últimos 7 dias): completar com o relatório
        sem_medida = [l for l in abertas if tem_medida and not l.get("medida")
                      and date.fromisoformat(l["data_cotacao"]) >= hoje - timedelta(days=7)]
        RESUMO["abertas"] = len(abertas)
        dias = dias_para_importar(ultima, hoje)
        # Os últimos dias já importados são conferidos de novo: se o Analytics ainda não tinha o dia
        # inteiro quando foi importado, as cotações que faltaram entram agora (sem repetir as que já estão).
        revisar = dias_para_revisar(ultima, dias, hoje)
        DETALHES.update(etapa="supabase", dias_importar=[d.isoformat() for d in dias], dias_revisar=[d.isoformat() for d in revisar])
        print(f"📋 Lista aberta (últimos {DIAS_RECONFERIR} dias): {len(abertas)} · "
              f"dias para importar: {', '.join(d.strftime('%d/%m') for d in dias) or 'nenhum'}"
              f" · conferir de novo: {', '.join(d.strftime('%d/%m') for d in revisar) or 'nenhum'}")

        agendados, datas_kommo = telefones_kommo(cli, segredos["KOMMO_TOKEN"])
        print(f"📅 Telefones agendados no Kommo: {len(agendados)} · com data: {len(datas_kommo)}")
        DETALHES.update(etapa="kommo", kommo_agendados=len(agendados), kommo_com_data=len(datas_kommo))

        tt = cv.login_analytics(cli, segredos["ANALYTICS_LOGIN"], segredos["ANALYTICS_SENHA"])
        print("🔐 Login no Analytics OK")
        DETALHES.update(etapa="analytics", analytics_login=True)

        # Vendas desde a cotação aberta mais antiga (ou o 1º dia a importar) até hoje
        inicio_vendas = min([date.fromisoformat(l["data_cotacao"]) for l in abertas] + dias + revisar + [hoje])
        dias_vendas = [inicio_vendas + timedelta(days=i) for i in range((hoje - inicio_vendas).days + 1)]
        uris_vendas = {d: u for d in dias_vendas if (u := cv.elemento_dia(cli, tt, d))}
        vendas = {}
        if uris_vendas:
            vendas = cv.vendas_por_telefone(cv.relatorio(cli, tt, REL_VENDAS, None, filtro_dias(list(uris_vendas.values()))))
        print(f"🧾 Vendas: {len(uris_vendas)} dia(s) no Analytics · {len(vendas)} telefones")
        # API oficial do Movere: as vendas de hoje e de ontem (o Analytics só tem até ontem de madrugada)
        import movere_api
        api_tel, api_num = movere_api.buscar(max(inicio_vendas, hoje - timedelta(days=movere_api.DIAS_API)), hoje)
        if api_tel:
            vendas = movere_api.juntar(vendas, api_tel)
            print(f"🛰️ Com a API do Movere: {len(vendas)} telefones (vendas na hora)")
        DETALHES.update(etapa="vendas", vendas_dias=len(uris_vendas), vendas_telefones=len(vendas), api_telefones=len(api_tel),
                        **{k: v for k, v in movere_api.ESTADO.items() if k != "api_cotacoes_os"})

        # 1) Importar — só os dias que já existem no Analytics (senão, tenta na próxima rodada)
        agora = datetime.now(cv.TZ_LOJA).replace(tzinfo=None)
        prontos = []
        for d in dias:
            fechou = agora >= datetime(d.year, d.month, d.day) + timedelta(days=1, hours=HORA_MIN_IMPORTAR)
            if d not in uris_vendas or not fechou:
                break
            prontos.append(d)
        if dias and not prontos:
            print(f"⏳ {dias[0].strftime('%d/%m')} ainda não está pronto no Analytics: importo na próxima rodada.")
        prontos = sorted(set(prontos) | {d for d in revisar if d in uris_vendas})
        novas = []
        dias_cot = sorted(set(prontos) | {date.fromisoformat(l["data_cotacao"]) for l in sem_medida} & set(uris_vendas))
        # O token do Analytics vence em poucos minutos (a API do Movere e as vendas demoram): entra de novo antes das cotações
        tt = cv.login_analytics(cli, segredos["ANALYTICS_LOGIN"], segredos["ANALYTICS_SENHA"]) if dias_cot else tt
        todas_cots = cotacoes(cv.relatorio(cli, tt, REL_COT, DASH_COT, filtro_dias([uris_vendas[d] for d in dias_cot]))) if dias_cot else []
        # Cotações dos vendedores das lojas (SQL 31): o mesmo relatório sem o filtro do televendas
        cots_loja = []
        if tem_origem and dias_cot and max(dias_cot) >= INICIO_LOJA:
            tt = cv.login_analytics(cli, segredos["ANALYTICS_LOGIN"], segredos["ANALYTICS_SENHA"])
            cots_loja = separar_loja(cotacoes(cv.relatorio(cli, tt, REL_COT, None,
                                                           filtro_dias([uris_vendas[d] for d in dias_cot]))), todas_cots)
            print(f"🏪 Cotações dos vendedores das lojas: {len(cots_loja)}")
        DETALHES.update(cotacoes_loja=len(cots_loja))
        # Plano B (TI, 11/12/2026): o BI não atualizou (ou veio pela metade) → as cotações das lojas vêm direto do Movere
        # (API + Rotina 11). Só nos dias em que o BI tem bem menos que o Movere; nunca derruba a rodada.
        fechados = sorted({d for d in dias + revisar if d >= INICIO_LOJA and
                           agora >= datetime(d.year, d.month, d.day) + timedelta(days=1, hours=HORA_MIN_IMPORTAR)})
        dias_b = []
        if tem_origem and fechados:
            import cotacoes_movere as cm
            reserva, dias_b = cm.plano_b(fechados, cots_loja, medida_de)
            if dias_b:
                cots_loja = cots_loja + reserva
                prontos = sorted(set(prontos) | set(dias_b))
            DETALHES.update(plano_b=dict(cm.ESTADO) or None)
        # Dia novo sem nenhuma cotação: ainda não chegou (fica para a próxima rodada; às 18h vira aviso)
        com_dados = {c["data"] for c in todas_cots} | set(dias_b)
        vazios = [d for d in prontos if d in dias and d not in com_dados]
        if vazios:
            print(f"⏳ Sem nenhuma cotação ainda em {', '.join(d.strftime('%d/%m') for d in vazios)}: importo na próxima rodada.")
            prontos = [d for d in prontos if d not in vazios]
        if sem_medida and not dry:
            medidas = {c["cotacao"]: c.get("medida") for c in todas_cots + cots_loja if c.get("medida")}
            completas = 0
            for l in sem_medida:
                med = medidas.get(l.get("cotacao"))
                if med:
                    cli.patch(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?id=eq.{l['id']}",
                              headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json={"medida": med}).raise_for_status()
                    completas += 1
            print(f"📏 Medida do pneu completada em {completas} cotação(ões) da lista")
        if prontos:
            # Mesmo telefone nas duas: fica a da loja (quem cotou já conhece o cliente)
            # Cotação da loja feita por quem não é vendedor nem gerente da loja não entra (TI, 03/12/2026)
            de_fora = [c for c in cots_loja if c["data"] in prontos and perfis and quem_cotou(c, perfis)[0] == "fora"]
            if de_fora:
                fora_cot = {c["cotacao"] for c in de_fora}
                print(f"🚫 Cotações das lojas de quem não é vendedor nem gerente da loja (não entram): {len(de_fora)}")
                DETALHES.update(cotacoes_loja_de_fora=len(de_fora))
            else:
                fora_cot = set()
            cots = sorted([c for c in todas_cots + cots_loja if c["data"] in prontos and entra_na_lista(c, hoje, tv_desde)
                           and c["cotacao"] not in fora_cot],
                          key=lambda c: (c["data"], c.get("origem") != "loja", c["cotacao"]))
            existentes = {c["cotacao"] for c in sb_get(
                cli, chave, "ligacoes?select=cotacao&limit=20000&data_cotacao=in.(" +
                ",".join(d.isoformat() for d in prontos) + ")")}
            tel_abertos = {l["tel_chave"] for l in abertas if l.get("tel_chave")}
            cot_vendidas = {n for (tipo, n) in api_num if tipo == "cotacao"}   # cotação que virou O.S. vendida (mesmo com outro telefone)
            novas, motivos = escolher_novas(cots, vendas, agendados, existentes, tel_abertos, cot_vendidas, mapa_vendidos(vendidas))
            por_loja = {}
            for c in novas:
                por_loja[c["loja"]] = por_loja.get(c["loja"], 0) + 1
            # Por dia: quantas cotações vieram do Analytics (para o monitor ver dia vazio ou pela metade)
            cot_dia = {}
            for c in cots:
                cot_dia[c["data"].isoformat()] = cot_dia.get(c["data"].isoformat(), 0) + 1
            DETALHES.update(etapa="importar", dias_prontos=[d.isoformat() for d in prontos], cotacoes=len(cots),
                            cotacoes_por_dia=cot_dia, novas=len(novas), fora=motivos, novas_por_loja=por_loja)
            print(f"📥 Cotações em {', '.join(d.strftime('%d/%m') for d in prontos)}: {len(cots)} · "
                  f"novas na lista: {len(novas)} · fora: comprou {motivos['comprou']}, agendou {motivos['agendou']}, "
                  f"telefone repetido {motivos['repetido']}, já importadas {motivos['ja_importada']}, "
                  f"mesma venda de outra cotação (entram já fechadas) {motivos['mesma_venda']}, "
                  f"atacado {motivos['loja_ignorada']}")
            if por_loja:
                print("   por loja: " + " · ".join(f"{l} {n}" for l, n in sorted(por_loja.items())))
            # Cotação da loja: o responsável é quem cotou (gerente, férias ou não reconhecido → divisão)
            agora_iso = datetime.now(timezone.utc).isoformat()
            dono = {}
            if tem_origem:
                for c in novas:
                    if c.get("origem") == "loja" and not c.get("mesma_venda_de"):
                        resp, _ = responsavel_loja(c, perfis)
                        if resp:
                            dono[c["cotacao"]] = resp
                n_loja = sum(1 for c in novas if c.get("origem") == "loja")
                DETALHES.update(novas_loja=n_loja, novas_loja_quem_cotou=len(dono), novas_loja_divisao=n_loja - len(dono))
                print(f"   das lojas: {n_loja} (para quem cotou {len(dono)} · divisão {n_loja - len(dono)})")
            if novas and not dry:
                corpo = [{"cotacao": c["cotacao"], "cliente": c["cliente"] or None, "telefone": c["telefone"] or None,
                          "tel_chave": cv.chave_tel(c["telefone"]) or None, "loja": c["loja"],
                          "operador": (c.get("vendedor") if c.get("origem") == "loja" else c["operador"]) or None,
                          "valor": c["valor"], "data_cotacao": c["data"].isoformat(),
                          **({"medida": c.get("medida")} if tem_medida else {}),
                          **({"origem": c.get("origem") or "televendas",
                              "responsavel_id": dono[c["cotacao"]]["id"] if c["cotacao"] in dono else None,
                              "responsavel_nome": apelido(dono[c["cotacao"]]) if c["cotacao"] in dono else None,
                              "distribuido_em": agora_iso if c["cotacao"] in dono else None} if tem_origem else {})}
                         for c in novas]
                for c, b in zip(novas, corpo):     # mesmo cliente que já comprou com outra cotação: entra já fechada
                    if c.get("mesma_venda_de"):
                        b.update(status=STATUS_MESMA, status_por=ROBO_MOVERE, status_em=agora_iso, mesma_venda_de=c["mesma_venda_de"],
                                 responsavel_id=c.get("mesma_venda_resp"), responsavel_nome=c.get("mesma_venda_resp_nome"),
                                 distribuido_em=agora_iso if c.get("mesma_venda_resp") else None)
                for parte in lotes_iguais(corpo):   # o banco recusa (400) um lote com linhas de campos diferentes
                    r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?on_conflict=cotacao",
                                 headers=cv._sb_headers(chave, {"Prefer": "resolution=ignore-duplicates,return=minimal"}),
                                 json=parte)
                    r.raise_for_status()
        RESUMO["inseridas"] = len(novas)
        # Nomes de vendedores do Movere vistos nas cotações das lojas (o /admin avisa os não reconhecidos)
        if cots_loja and not dry:
            nomes = {}
            for c in cots_loja:
                if not c.get("vendedor"):
                    continue
                k = (c["loja"], c["vendedor"])
                n = nomes.setdefault(k, {"loja": c["loja"], "nome": c["vendedor"], "cotacoes": 0, "ultima": c["data"].isoformat(),
                                         "perfil_id": (casar_vendedor(c["vendedor"], c["loja"], perfis) or {}).get("id"),
                                         "atualizado_em": datetime.now(timezone.utc).isoformat()})
                n["cotacoes"] += 1
                n["ultima"] = max(n["ultima"], c["data"].isoformat())
            if nomes:
                r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_nomes_movere?on_conflict=loja,nome",
                             headers=cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}),
                             json=list(nomes.values()))
                if r.status_code >= 300:
                    print(f"⚠️ Não gravei os nomes do Movere ({r.status_code})")
            DETALHES.update(nomes_movere=len(nomes), nomes_sem_ligacao=sum(1 for n in nomes.values() if not n["perfil_id"]))

        # 1a) Agendado pelo Kommo (televendas) numa cotação da loja ou ligação não atendida volta para Pendente: na loja só vale o
        #     "Agendou" que o próprio vendedor marcar (TI, 11/12/2026). Idempotente: só pega o que o robô do Kommo marcou.
        if tem_origem:
            try:
                kommo = sb_get(cli, chave, "ligacoes?select=id&status=eq.agendou&origem=in.(loja,ligacao)"
                                           f"&status_por=eq.{quote(ROBO_KOMMO)}&limit=20000")
                agora_k = datetime.now(timezone.utc).isoformat()
                for i in range(0, 0 if dry else len(kommo), 100):
                    ids = ",".join(str(l["id"]) for l in kommo[i:i + 100])
                    cli.patch(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?id=in.({ids})", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                              json={"status": "pendente", "agendado_para": None, "status_em": agora_k, "status_por": "Robô (Sistema)"}).raise_for_status()
                    cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_historico", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                             json=[{"ligacao_id": l["id"], "quem": "Robô (Sistema)", "status": "pendente",
                                    "obs": "Agendamento do televendas (Kommo) não vale na loja: voltou para Pendente"} for l in kommo[i:i + 100]])
                if kommo:
                    print(f"↩️ Voltaram para Pendente (agendados pelo Kommo, não pela loja): {len(kommo)}" + (" (teste, nada gravado)" if dry else ""))
                DETALHES.update(kommo_desfeitos=len(kommo))
            except Exception as e:
                print(f"⚠️ Não desfiz os agendados do Kommo nas cotações da loja ({type(e).__name__})")

        # 1b) Já na lista: cotação da loja de quem não é vendedor nem gerente da loja sai (fora_controle; o trabalho feito
        #     continua no Dashboard). TI, 03/12/2026.
        if tem_origem and perfis and not dry:
            try:
                ja = sb_get(cli, chave, "ligacoes?select=id,loja,operador,status&origem=eq.loja&fora_controle=eq.false&limit=20000")
                tirar = [l for l in ja if l.get("operador") and l["loja"].upper() in LOJAS_COTACAO_LOJA
                         and quem_cotou({"vendedor": l["operador"], "loja": l["loja"]}, perfis)[0] == "fora"]
                for i in range(0, len(tirar), 100):
                    ids = ",".join(str(l["id"]) for l in tirar[i:i + 100])
                    cli.patch(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?id=in.({ids})",
                              headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json={"fora_controle": True}).raise_for_status()
                    cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_historico", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                             json=[{"ligacao_id": l["id"], "quem": ROBO_MOVERE, "status": l.get("status") or "pendente",
                                    "obs": "Cotação de quem não é vendedor nem gerente da loja: saiu da lista"} for l in tirar[i:i + 100]])
                if tirar:
                    print(f"🚫 Saíram da lista (cotação de quem não é vendedor nem gerente da loja): {len(tirar)}")
                DETALHES.update(sairam_de_fora=len(tirar))
            except Exception as e:
                print(f"⚠️ Não tirei as cotações de fora da equipe ({type(e).__name__}; rodou o SQL 40?)")

        # 2) Reconferir a lista aberta
        bate = [l for l in abertas if cv.chaves_tel(l.get("telefone")) & agendados]
        por_st = {}
        for l in bate:
            por_st[l["status"]] = por_st.get(l["status"], 0) + 1
        print(f"🔎 Na lista e agendados no Kommo: {len(bate)}"
              + (" (" + ", ".join(f"{k} {v}" for k, v in sorted(por_st.items())) + ")" if por_st else "")
              + f" · com Data da visita: {sum(1 for l in bate if data_kommo(l.get('telefone'), datas_kommo))}")
        mudancas = reconferir(abertas, vendas, agendados, datas_kommo)
        mesmas = []
        if tem_mesma:
            mudancas, mesmas = juntar_mesma_venda(abertas, vendidas, mudancas, {n for (tipo, n) in api_num if tipo == "cotacao"})
        RESUMO["mesma_venda"] = len(mesmas)
        DETALHES.update(mesma_venda=len(mesmas))
        RESUMO["comprou"] = sum(1 for m in mudancas if m["status"] == STATUS_COMPROU)
        RESUMO["agendou"] = sum(1 for m in mudancas if m["status"] == "agendou" and not m.get("so_data"))
        so_data = sum(1 for m in mudancas if m.get("so_data"))
        print(f"🔁 Reconferência: venda ganha televendas {RESUMO['comprou']} · agendou no Kommo {RESUMO['agendou']}"
              f" · data do agendamento atualizada pelo Kommo {so_data}"
              + (" (teste, nada gravado)" if dry else ""))
        print(f"🔗 Mesma venda de outra cotação do cliente (saem da pendência, contam 1 venda só): {len(mesmas)}"
              + (" (teste, nada gravado)" if dry else ""))
        if not dry:
            agora = datetime.now(timezone.utc).isoformat()
            for m in mesmas:
                cli.patch(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?id=eq.{m['id']}", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                          json={"status": STATUS_MESMA, "mesma_venda_de": m["de"], "status_em": agora, "status_por": ROBO_MOVERE,
                                "agendado_para": None}).raise_for_status()
                cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_historico", headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                         json={"ligacao_id": m["id"], "quem": ROBO_MOVERE, "status": STATUS_MESMA,
                               "obs": f"Mesma venda da cotação {m['de']} (o cliente comprou com ela)"}).raise_for_status()
            for m in mudancas:
                corpo = {} if m.get("so_data") else {"status": m["status"], "status_em": agora, "status_por": m["quem"]}
                if m.get("comprou_em"):
                    corpo["comprou_em"] = m["comprou_em"]
                if m.get("agendado_para"):
                    corpo["agendado_para"] = m["agendado_para"]
                cli.patch(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?id=eq.{m['id']}",
                          headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo).raise_for_status()
                obs = (f"Comprou em {date.fromisoformat(m['comprou_em']).strftime('%d/%m/%Y')}"
                       if m.get("comprou_em") else
                       ("Data do agendamento no Kommo: " + date.fromisoformat(m["agendado_para"]).strftime("%d/%m/%Y")
                        if m.get("agendado_para") else "Agendado no Kommo"))
                cli.post(f"{cv.SUPABASE_URL}/rest/v1/ligacoes_historico",
                         headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}),
                         json={"ligacao_id": m["id"], "quem": m["quem"], "status": m["status"], "obs": obs}).raise_for_status()

        # 3) Dividir os clientes sem responsável entre os vendedores de cada loja
        if not dry:
            r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/distribuir_ligacoes",
                         headers=cv._sb_headers(chave), json={})
            if r.status_code == 404:
                print("⚠️ Falta rodar o SQL 15 (divisão entre vendedores): clientes ficam sem responsável.")
            else:
                r.raise_for_status()
                RESUMO["divididos"] = int(r.json() or 0)
                print(f"👥 Clientes divididos entre os vendedores: {RESUMO['divididos']}")

    faltando = [d for d in dias if d not in prontos]
    resumo = (f"novas {RESUMO['inseridas']} · divididos {RESUMO['divididos']} · "
              f"venda televendas {RESUMO['comprou']} · agendou {RESUMO['agendou']}")
    if faltando and datetime.now(cv.TZ_LOJA).hour >= HORA_ULTIMA_RODADA:
        msg = (f"lista de {', '.join(d.strftime('%d/%m') for d in faltando)} NÃO foi para as lojas: "
               f"o Analytics ainda não tinha esse dia na última rodada (18h). " + resumo)
        print(f"❌ {msg}")
        registrar_rodada(False, msg, teste=dry)
        return 1
    registrar_rodada(True, resumo, teste=dry)
    print("✅ Fim.")
    return 0


TENTATIVAS_QUEDA, ESPERA_QUEDA = 3, 60     # servidor caiu no meio ("Server disconnected"): espera 1 min e tenta de novo (TI, 14/12/2026)


def rodar() -> int:
    for t in range(1, TENTATIVAS_QUEDA + 1):
        try:
            return main()
        except httpx.TransportError as e:    # queda de conexão (Analytics, Supabase, Kommo, API): a rodada toda é segura de repetir
            if t < TENTATIVAS_QUEDA:
                print(f"⚠️ O servidor caiu no meio ({type(e).__name__}): tento de novo em {ESPERA_QUEDA} s ({t + 1}ª tentativa)")
                time.sleep(ESPERA_QUEDA)
                continue
            erro = e
        except Exception as e:   # mensagem curta, sem dados de clientes
            erro = e
        print(f"❌ Erro: {erro}")
        registrar_rodada(False, str(erro), teste=os.environ.get("DRY_RUN", "") == "1")
        return 1


if __name__ == "__main__":
    sys.exit(rodar())
