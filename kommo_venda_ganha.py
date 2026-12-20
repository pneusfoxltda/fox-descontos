"""
kommo_venda_ganha.py · Venda achada pela Validação vai para o Kommo como VENDA GANHA (TI Fox Pneus, 11/12/2026)
=================================================================================================================
Para cada venda da ✅ Validação que já recebeu a operadora (situação "lancado" ou "resolvido", das três abas; "proibido" nunca):
  1. acha o cartão do cliente no Kommo: o da validação via Kommo (lead_id) ou, pelos 8 últimos dígitos do telefone da nota, o cartão do
     Funil Principal que entrou por último até o dia da venda (busca no contato do Kommo);
  2. 🟢 VENDA GANHA (status 142) com a data da venda (closed_at), se ainda não estiver;
  3. a data da compra no primeiro campo vazio de "1ª Venda" … "6ª Venda" (aba Vendas). A data já estar num deles = já foi lançada (pula);
     as 6 cheias = não mexe e avisa;
  4. campo "Venda" (valor do cartão, aba Principal) = o valor da ÚLTIMA compra, sem os centavos (R$ 1.200,50 → 1200).
Cartão em outro funil não é mexido (avisa). Cada venda vai uma vez só: validacao_televendas.kommo_em (SQL 62).
⏳ Mensagem do cliente SEM RESPOSTA (TI, 11/12/2026: fechar como venda ganha tira o cliente da tela da operadora): a última mensagem da
conversa é do cliente (eventos incoming/outgoing_chat_message do cartão) → NÃO fecha ainda: grava a data e o valor, deixa o cartão na
etapa, cria uma TAREFA no Kommo para a operadora responsável ("cliente comprou na loja, responda") e marca "aguardando". As rodadas
seguintes conferem de novo; respondeu → fecha. Passou de PRAZO_DIAS (2) da compra sem resposta → fecha assim mesmo (a tarefa fica).
Modo (env KOMMO_VENDA): "teste" (padrão: mostra o que faria) · "um" (só a 1ª venda, para conferir) · "sim" (todas).
Registro público: só números de cartão, nota e O.S.; nunca nome nem telefone.
"""
from datetime import date, datetime

import conferir_vendas_movere as cv

FUNIL = 11611467                                   # Funil Principal (o mesmo do ligacoes_lojas.FUNIL)
GANHA, PERDIDA = 142, 143
CAMPOS_VENDA = [813604, 813606, 813608, 813610, 813612, 813614]   # 1ª Venda … 6ª Venda (data)
PRAZO_DIAS = 2                                     # sem resposta ao cliente: fecha 2 dias depois da compra (TI, 11/12/2026)


def valor_inteiro(v) -> int:
    """R$ 1.200,50 → 1200 (sem arredondar: os centavos saem)."""
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0


def ts_dia(d: date) -> int:
    """Data da venda → hora no meio do dia em Porto Velho (o Kommo mostra o mesmo dia em qualquer fuso do Brasil)."""
    return int(datetime(d.year, d.month, d.day, 12, tzinfo=cv.TZ_LOJA).timestamp())


def _dia(ts):
    try:
        return datetime.fromtimestamp(int(ts), cv.TZ_LOJA).date() if ts else None
    except (TypeError, ValueError, OSError):
        return None


def datas_vendas(lead: dict) -> dict:
    """{campo: data} dos campos 1ª … 6ª Venda já preenchidos no cartão."""
    out = {}
    for f in lead.get("custom_fields_values") or []:
        if f.get("field_id") in CAMPOS_VENDA:
            v = (f.get("values") or [{}])[0].get("value")
            d = _dia(v) if not isinstance(v, str) or v.isdigit() else _dia_texto(v)
            if d:
                out[f["field_id"]] = d
    return out


def _dia_texto(v: str):
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def plano(lead: dict, dia: date, valor, fechar: bool = True) -> tuple:
    """O que gravar no cartão para esta venda → (patch ou None, situação). Situação: 'ok' · 'ja_tinha' · motivo do aviso.
    fechar=False (cliente esperando resposta): grava a data e o valor, mas não muda a etapa."""
    if lead.get("pipeline_id") != FUNIL:
        return None, "cartão em outro funil (não mexi)"
    datas = datas_vendas(lead)
    patch, campos = {"id": lead["id"]}, []
    if dia in datas.values():
        sit = "ja_tinha"                                      # a data já está num dos campos: não repete
    else:
        livre = next((c for c in CAMPOS_VENDA if c not in datas), None)
        if livre is None:
            return None, "as 6 vendas do cartão já estão preenchidas"
        campos.append({"field_id": livre, "values": [{"value": ts_dia(dia)}]})
        sit = "ok"
    if fechar and lead.get("status_id") != GANHA:
        patch.update(status_id=GANHA, pipeline_id=FUNIL, closed_at=ts_dia(dia))
    if not datas or dia >= max(datas.values()):                  # o campo "Venda" fica com a ÚLTIMA compra
        patch["price"] = valor_inteiro(valor)
    if campos:
        patch["custom_fields_values"] = campos
    return (patch if len(patch) > 1 else None), sit


# ── Achar o cartão ─────────────────────────────────────────────────────────────────────────────────────────────────
def cartoes_por_telefone(k, tels: set) -> list:
    """Cartões ligados aos contatos do Kommo com algum desses telefones (8 últimos dígitos)."""
    ids = set()
    for t in sorted(tels)[:3]:
        d = k.pedir("GET", f"/contacts?query={t}&with=leads&limit=50")
        for c in (d or {}).get("_embedded", {}).get("contacts", []):
            if any(t in x for x in _tels_contato(c)):
                ids |= {l["id"] for l in (c.get("_embedded") or {}).get("leads") or []}
    return buscar_cartoes(k, ids)


def _tels_contato(c) -> set:
    import inteligencia_mercado as im
    return {kk for f in c.get("custom_fields_values") or [] if f.get("field_code") == "PHONE"
            for v in f.get("values") or [] for kk in im.tels_validos(v.get("value"))}


def buscar_cartoes(k, ids, contatos: bool = False) -> list:
    ids, out = sorted(ids), []
    for i in range(0, len(ids), 50):
        d = k.pedir("GET", "/leads?" + "&".join(f"filter%5Bid%5D%5B%5D={x}" for x in ids[i:i + 50]) + "&limit=250"
                    + ("&with=contacts" if contatos else ""))
        out += (d or {}).get("_embedded", {}).get("leads", [])
    return out


def escolher(cartoes: list, dia: date):
    """O cartão do Funil Principal que entrou por último até o dia da venda (senão o mais recente do Funil Principal)."""
    fp = [l for l in cartoes if l.get("pipeline_id") == FUNIL]
    antes = [l for l in fp if (_dia(l.get("created_at")) or date.max) <= dia]
    lista = antes or fp
    return max(lista, key=lambda l: l.get("created_at") or 0) if lista else (cartoes[0] if cartoes else None)


DIAS_CONVERSAS = 70        # conversas lidas: os 60 dias da regra do Kommo + folga (uma leitura só por rodada, usada nas duas coisas)
_TALKS = {}


def listar_conversas(token: str, dias: int = DIAS_CONVERSAS):
    """Conversas do Kommo mexidas nos últimos `dias` → (cliente de chats, [{tid, lid, criado, mexido}]). Lida UMA vez por rodada.
    Cada vez que o cliente volta a escrever, o Kommo abre uma conversa nova: `criado` é o dia em que ele voltou (TI, 13/12/2026)."""
    if token in _TALKS:
        return _TALKS[token]
    import time as _t
    import mercado_conversas as mc
    ch, out, vistos, desde = mc.Chats(token), [], set(), int(_t.time()) - dias * 86400
    for pg in range(1, 4000):
        d = ch.get("/talks", {"limit": 250, "page": pg})
        ts = ((d or {}).get("_embedded") or {}).get("talks") or []
        novos = [t for t in ts if t.get("talk_id") not in vistos]
        if not novos:
            break
        for t in novos:
            vistos.add(t.get("talk_id"))
            leads = (t.get("_embedded") or {}).get("leads") or []
            lid = (leads[0].get("id") if leads else None) or (t.get("entity_id") if t.get("entity_type") == "lead" else None)
            if lid and int(t.get("updated_at") or 0) >= desde:
                out.append({"tid": int(t["talk_id"]), "lid": int(lid), "criado": int(t.get("created_at") or 0),
                            "mexido": int(t.get("updated_at") or 0)})
        if len(ts) < 250 or max(int(t.get("updated_at") or 0) for t in ts) < desde:
            break
    _TALKS[token] = (ch, out)
    return ch, out


def voltas_por_cartao(token: str) -> dict:
    """{cartão: [dias em que o cliente abriu conversa]} (as voltas do cliente nos últimos DIAS_CONVERSAS dias)."""
    out = {}
    for t in listar_conversas(token)[1]:
        d = _dia(t["criado"])
        if d:
            out.setdefault(t["lid"], set()).add(d)
    return {k: sorted(v) for k, v in out.items()}


class Conversas:
    """Quem falou por último na conversa do cartão (TI, 11/12/2026). Os eventos do cartão NÃO trazem as mensagens do chat (conferido
    11/12/2026), então lê pelo histórico de conversas (KOMMO_TOKEN_CHATS, o mesmo da Seção 12). Sem o segredo ou se der erro: "não deu
    para conferir" (e aí não fecha ninguém)."""
    def __init__(self, token: str, dias: int = DIAS_CONVERSAS):
        self.ok, self.por_lead, self.ch = False, {}, None
        if not token:
            return
        try:
            self.ch, lista = listar_conversas(token, dias)
            for t in lista:
                self.por_lead.setdefault(t["lid"], []).append(t["tid"])
            self.ok = True
            print(f"💬 Conversas do Kommo dos últimos {dias} dias: {len(lista)} (de {len(self.por_lead)} cartões)")
        except Exception as e:
            print(f"⚠️ Não li as conversas do Kommo ({type(e).__name__}): cliente com mensagem não é conferido (não fecho ninguém sem ver)")

    def sem_resposta(self, lead_id: int):
        """A última mensagem da conversa é do CLIENTE? → data/hora dela; senão None. Não deu para conferir → agora (não fecha)."""
        if not self.ok:
            return datetime.now(cv.TZ_LOJA)
        msgs = []
        try:
            for tid in self.por_lead.get(lead_id, []):
                msgs += self.ch.mensagens(tid)
        except Exception:
            return datetime.now(cv.TZ_LOJA)
        if not msgs:
            return None
        ult = max(msgs, key=lambda m: m["em"])
        return datetime.fromtimestamp(ult["em"], cv.TZ_LOJA) if ult["cliente"] else None


def tarefa(k, lead: dict, dia: date, nota) -> None:
    """Tarefa no Kommo para a operadora responsável: responder o cliente que comprou na loja (vence no fim do dia seguinte)."""
    fim = datetime.now(cv.TZ_LOJA).replace(hour=18, minute=0, second=0, microsecond=0)
    k.pedir("POST", "/tasks", json=[{
        "text": f"Cliente comprou na loja em {dia:%d/%m} (nota {nota}). Ele mandou mensagem e está sem resposta: responda. "
                f"O sistema fecha como VENDA GANHA depois da resposta (ou em {PRAZO_DIAS} dias).",
        "complete_till": int(fim.timestamp()) + 86400, "entity_id": lead["id"], "entity_type": "leads",
        "responsible_user_id": lead.get("responsible_user_id"), "task_type_id": 1}])


# ── Rodada ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def texto_caminhao(l: dict, dia: date) -> str:
    """Anotação no cartão quando a venda tem pneu de caminhão (TI, 20/12/2026): vai como VENDA GANHA, mas não conta no painel do Televendas."""
    return (f"🚛 Venda com pneu de caminhão · nota {l.get('nota') or ''} · O.S. {l.get('os') or ''} · {dia:%d/%m/%Y}. "
            "Não conta no painel do Televendas (pneu de caminhão não é venda do setor).")


def anotar_caminhao(k, lead: dict, l: dict, dia: date) -> None:
    k.pedir("POST", "/leads/notes", json=[{"entity_id": lead["id"], "note_type": "common", "params": {"text": texto_caminhao(l, dia)}}])


def pendentes(cli, chave) -> list:
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os,nota,dia,valor,lead_id,kommo_lead,kommo_situacao"
                f"&situacao=in.(lancado,resolvido)&kommo_em=is.null&order=dia.asc&limit=2000", headers=cv._sb_headers(chave))
    if r.status_code != 200:
        print("ℹ️ Falta rodar o SQL 62 (Kommo venda ganha): nada foi para o Kommo"); return None
    return r.json()


def marcar(cli, chave, linha, lead_id, erro=None, situacao=None):
    """situacao: 'ganha' (fechou: kommo_em) · 'aguardando' (cliente sem resposta, tarefa criada) · 'aviso' (erro)."""
    agora = datetime.now().astimezone().isoformat()
    sit = situacao or ("aviso" if erro else "ganha")
    corpo = {"kommo_lead": lead_id, "kommo_erro": erro, "kommo_situacao": sit, "kommo_visto_em": agora}
    if sit == "ganha":
        corpo["kommo_em"] = agora
    cli.patch(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?loja_cod=eq.{linha['loja_cod']}&os=eq.{linha['os']}",
              headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo).raise_for_status()


_CONV = {}


def conversas() -> "Conversas":
    import os as _os
    tok = _os.environ.get("KOMMO_TOKEN_CHATS", "").strip()
    if tok not in _CONV:
        _CONV[tok] = Conversas(tok)
    return _CONV[tok]


def processar(cli, chave, token: str, tels_por_os: dict, modo: str = "teste") -> dict:
    """As vendas da ✅ Validação com operadora (lancado/resolvido) → Kommo. tels_por_os = {(loja_cod, os): {8 dígitos}} desta rodada."""
    import inteligencia_mercado as im
    linhas = pendentes(cli, chave)
    if linhas is None:
        return {}
    return _rodar(im.Kommo(cli, token), linhas, tels_por_os, modo,
                  lambda l, lid, erro=None, sit=None: marcar(cli, chave, l, lid, erro, sit), "Validação")


def _rodar(k, linhas, tels_por_os, modo, marcar_fn, rotulo) -> dict:
    modo = (modo or "teste").strip().lower()
    conv = conversas() if linhas else None
    cont = {"vendas": len(linhas), "ok": 0, "ja_tinha": 0, "aguardando": 0, "aviso": 0, "sem_cartao": 0, "sem_telefone": 0}
    feitos, sim = 0, {}
    for l in linhas:
        if modo == "um" and feitos >= 1:
            break
        dia = date.fromisoformat(l["dia"])
        if l.get("kommo_lead") or l.get("lead_id"):              # cartão já escolhido numa rodada anterior, ou o da validação via Kommo
            cards = buscar_cartoes(k, {l.get("kommo_lead") or l["lead_id"]})
        else:
            tels = tels_por_os.get((l["loja_cod"], l["os"]))
            if not tels:
                cont["sem_telefone"] += 1               # venda fora das notas lidas nesta rodada: fica para a próxima
                continue
            cards = cartoes_por_telefone(k, tels)
        lead = escolher(cards, dia)
        if lead and lead["id"] in sim:                                      # teste: o que já "gravaria" neste cartão nesta rodada
            lead = dict(lead, custom_fields_values=(lead.get("custom_fields_values") or []) + sim[lead["id"]]["campos"],
                        status_id=sim[lead["id"]].get("status_id", lead.get("status_id")))
        if not lead:
            cont["sem_cartao"] += 1
            if modo != "teste":
                marcar_fn(l, None, "cliente não encontrado no Kommo")
            continue
        # ⏳ cliente esperando resposta: não fecha (só depois da resposta ou do prazo)
        pend = conv.sem_resposta(lead["id"]) if lead.get("status_id") != GANHA else None
        prazo = (datetime.now(cv.TZ_LOJA).date() - dia).days >= PRAZO_DIAS
        fechar = not pend or prazo
        patch, sit = plano(lead, dia, l["valor"], fechar)
        acao = ("VENDA GANHA + " if patch and patch.get("status_id") else ("⏳ sem fechar (cliente sem resposta) + " if not fechar else "")) + \
               ("data na " + str(CAMPOS_VENDA.index(patch["custom_fields_values"][0]["field_id"]) + 1) + "ª Venda"
                if patch and patch.get("custom_fields_values") else "data já estava") + \
               (f" + Venda R$ {patch['price']}" if patch and "price" in patch else "") + \
               (" (prazo de 2 dias passou: fecha mesmo sem resposta)" if pend and prazo else "") + \
               (" + 🚛 anotação \"Venda com pneu de caminhão\"" if l.get("caminhao") and patch and patch.get("custom_fields_values") else "")
        if sit not in ("ok", "ja_tinha"):
            cont["aviso"] += 1
            print(f"   ⚠️ cartão {lead['id']} · nota {l['nota']} · O.S. {l['os']}: {sit}")
            if modo != "teste":
                marcar_fn(l, lead["id"], sit)
            continue
        cont["aguardando" if not fechar else sit] += 1
        print(f"   {'TESTE ' if modo == 'teste' else ''}cartão {lead['id']} · nota {l['nota']} · O.S. {l['os']} · {dia:%d/%m}: {acao}")
        if modo == "teste":
            if patch:
                m = sim.setdefault(lead["id"], {"campos": []})
                m["campos"] += patch.get("custom_fields_values") or []
                if patch.get("status_id"):
                    m["status_id"] = patch["status_id"]
            continue
        if patch:
            k.pedir("PATCH", "/leads", json=[patch])
            if l.get("caminhao") and patch.get("custom_fields_values"):    # a data da venda entrou agora: anota uma vez só
                anotar_caminhao(k, lead, l, dia)
        if not fechar:
            if l.get("kommo_situacao") != "aguardando":                       # a tarefa sai uma vez só
                tarefa(k, lead, dia, l.get("nota"))
            marcar_fn(l, lead["id"], None, "aguardando")
        else:
            marcar_fn(l, lead["id"])
        feitos += 1
    print(f"🟢 Kommo venda ganha · {rotulo} ({modo}): vendas {cont['vendas']} · gravadas {cont['ok']} · a data já estava {cont['ja_tinha']} · "
          f"⏳ aguardando resposta ao cliente {cont['aguardando']} · avisos {cont['aviso']} · cliente não achado {cont['sem_cartao']} · fora desta rodada {cont['sem_telefone']}")
    return cont


# ── Toda venda com operadora do televendas (TI, 13/12/2026) ────────────────────────────────────────────────────────
# A loja USOU a cotação do televendas: a O.S. já sai com a operadora, a Validação não precisa corrigir nada e não lista a venda. Mesmo
# assim o cliente comprou: o cartão vai para VENDA GANHA com a data e o valor (ex.: cartão 22643526, nota 88595 de 12/12, Ana Clara).
# Controle de "já foi" em kommo_vendas_tv (SQL 63). A venda que está na Validação fica com o passo de cima (não repete).
def processar_televendas(cli, chave, token: str, vendas: list, tels_por_os: dict, modo: str = "teste") -> dict:
    """vendas = [{loja_cod, os, nota, dia, valor, operador_nome}] das O.S. com operadora do televendas lidas nesta rodada."""
    import inteligencia_mercado as im
    H = cv._sb_headers(chave)
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os&limit=10000", headers=H)
    na_validacao = {(x["loja_cod"], x["os"]) for x in (r.json() if r.status_code == 200 else [])}
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/kommo_vendas_tv?select=loja_cod,os,kommo_em,kommo_lead,kommo_situacao&limit=20000", headers=H)
    tem_tabela = r.status_code == 200
    feitas = {(x["loja_cod"], x["os"]): x for x in (r.json() if tem_tabela else [])}
    modo = (modo or "teste").strip().lower()
    if not tem_tabela and modo != "teste":
        print("ℹ️ Falta rodar o SQL 63 (kommo_vendas_tv): as vendas do televendas só são mostradas (teste), nada vai para o Kommo")
        modo = "teste"
    linhas = []
    for v in sorted(vendas, key=lambda v: (v["dia"], v["os"])):
        kk = (v["loja_cod"], v["os"])
        if kk in na_validacao or (feitas.get(kk) or {}).get("kommo_em"):
            continue
        f = feitas.get(kk) or {}
        linhas.append(dict(v, kommo_lead=f.get("kommo_lead"), kommo_situacao=f.get("kommo_situacao")))
    print(f"📞 Vendas com operadora do televendas lidas: {len(vendas)} · já tratadas pela Validação "
          f"{sum(1 for v in vendas if (v['loja_cod'], v['os']) in na_validacao)} · já no Kommo "
          f"{sum(1 for v in vendas if (feitas.get((v['loja_cod'], v['os'])) or {}).get('kommo_em'))} · para conferir agora {len(linhas)}")

    def marcar_tv(l, lead_id, erro=None, sit=None):
        agora = datetime.now().astimezone().isoformat()
        sit = sit or ("aviso" if erro else "ganha")
        corpo = {"loja_cod": l["loja_cod"], "os": l["os"], "nota": l.get("nota"), "dia": l["dia"], "valor": l.get("valor"),
                 "operador_nome": l.get("operador_nome"), "kommo_lead": lead_id, "kommo_erro": erro, "kommo_situacao": sit,
                 "kommo_visto_em": agora}
        if sit == "ganha":
            corpo["kommo_em"] = agora
        cli.post(f"{cv.SUPABASE_URL}/rest/v1/kommo_vendas_tv?on_conflict=loja_cod,os",
                 headers=cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}), json=[corpo]).raise_for_status()

    return _rodar(im.Kommo(cli, token), linhas, tels_por_os, modo, marcar_tv, "vendas do televendas")
