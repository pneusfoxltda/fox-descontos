"""
validacao_televendas.py · Validação do televendas (TI Fox Pneus, 08/12/2026) · botão "✅ Validação" no painel do televendas (só o admin)
======================================================================================================================================
O cliente cota com o televendas, vai à loja e a loja faz OUTRA cotação, que vira a venda: a O.S. sai sem o operador do televendas e a
venda não conta para a operadora. Este robô faz o "PROCV" do TI, todo dia de manhã:
  · cotações do TELEVENDAS (relatório 782403 + painel 782276) desde o dia 1º de dois meses atrás até ontem (em dez/2026: 01/10 a ontem),
    que NÃO viraram venda (o nº da cotação não está em nenhuma O.S. da API, ConsultaOrcamentos status 2 e 1);
  · × vendas do VAREJO (tipo de preço 1 e 11) dos últimos 7 dias (com hoje) de todas as lojas (API, NotasFiscaisEmitidas, sem canceladas),
    pelos 8 últimos dígitos do telefone (celular ou comercial do cadastro da nota); a venda tem de ser no dia da cotação ou depois;
  · a O.S. da venda JÁ TEM operador (qualquer um) → fica como está; SEM operador → entra na lista com a operadora da 1ª cotação (quem atendeu primeiro).
  · 🪪 Validação pelo CÓDIGO DO CLIENTE (TI, 08/12/2026): o cliente já comprou com o televendas (O.S. com operador, a cotação já virou venda e
    não aparece no PROCV) e volta a comprar na loja sem operador: o mesmo código do cliente com venda do televendas desde o dia 1º de dois
    meses atrás → a operadora que vendeu PRIMEIRO para ele no período (TI, 08/12/2026: "já passou por ela"). Código de "consumidor final"
    (usado por mais de 5 telefones) fica fora. A mesma venda nas duas validações ("ambos"): vale a de quem vendeu primeiro (a cotação dele
    não foi usada; se tivesse sido, a O.S. já teria operador e a venda nem entraria).
  · 💬 Validação VIA KOMMO (TI, 11/12/2026): o cliente entrou no Kommo (Funil Principal, data de criação do cartão) e comprou em até
    60 dias (DIAS_KOMMO) → a operadora responsável pelo cartão (quem atendeu). Vários cartões: o que entrou por último antes da venda.
    Só quando as outras duas não acharam a venda (se acharam, a linha ganha o link do cartão). As mesmas regras (já com operador fica,
    proibido incluir). Na tela, link para o atendimento no Kommo (lead_id, SQL 60).
Grava em validacao_televendas (SQL 52). A API do Movere NÃO grava operador (conferido no Swagger em 08/12/2026); quem coloca é a rotina 348
(pela tela, robô em preparação). Registro público: só contagens. Sem gravar: DRY_RUN=1.
Segredos: ANALYTICS_LOGIN, ANALYTICS_SENHA, SUPABASE_SERVICE_KEY, MOVERE_API_*.
"""
import os, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv

ROBO = "validacao_televendas"
DRY = os.environ.get("DRY_RUN") == "1"
DIAS_VENDAS = 7                       # vendas dos últimos 7 dias (TI, 08/12/2026)
TIPOS_VAREJO = {1, 11}                # tipo de preço VAREJO (rotina 440)
REL_COT, DASH_COT = 782403, 782276    # cotações do televendas (as mesmas das Ligações e da seção 12)
DIAS_KOMMO = 60                       # 💬 compra até 60 dias depois de entrar no Kommo conta para a operadora do cartão (TI, 11/12/2026)


def inicio_janela(hoje: date) -> date:
    """Dia 1º de dois meses atrás (TI: em dezembro conta desde 01/10; em janeiro, desde 01/11)."""
    m, a = hoje.month - 2, hoje.year
    if m <= 0:
        m, a = m + 12, a - 1
    return date(a, m, 1)


def tels8(*textos) -> set:
    import inteligencia_mercado as im
    return set().union(*[im.tels_validos(t) for t in textos]) if textos else set()


def operador_da_cotacao(nome: str, operadores: list):
    """Nome do relatório ('KESSYA DIAS MARQUES') → {codigo, nome} da lista do painel (todas as palavras do painel no nome)."""
    import conferencia_bi as cb
    n = cb.casar_nome(nome or "", [o["nome"] for o in operadores])
    return next((o for o in operadores if o["nome"] == n), None)


def cruzar_validacao(cots: list, convertidas: set, os_info: dict, notas: list, ini_v: date, fim_v: date):
    """cots = [{cotacao, data, tels, op}] (op = {codigo, nome}) · convertidas = nºs de cotação que viraram O.S.
    os_info = {(loja, os): {"op": idoperador, "cot": idcotacao}} · notas = [{loja, loja_nome, os, nota, dia, valor, tels, tipo}]
    → (pendentes, resolvidas, contagens). Uma linha por (loja, O.S.)."""
    por_tel = defaultdict(list)
    for c in cots:
        if c["cotacao"] in convertidas or not c.get("op"):
            continue
        for t in c["tels"]:
            por_tel[t].append(c)
    cont = defaultdict(int)
    vendas = _juntar_notas(notas, ini_v, fim_v)
    pend, resol = [], []
    for k, v in vendas.items():
        cands = sorted({c["cotacao"]: c for t in v["tels"] for c in por_tel.get(t, []) if c["data"] <= v["dia"]}.values(),
                       key=lambda c: (c["data"], c["cotacao"]))
        if not cands:
            continue
        cont["batem"] += 1
        info = os_info.get(k) or {}
        if str(info.get("op") or "").strip() not in ("", "0", "None"):
            cont["ja_tem_operador"] += 1
            resol.append({"loja_cod": k[0], "os": k[1], "cliente": v.get("cliente")})
            continue
        c = cands[0]                                    # a 1ª cotação no período: quem atendeu primeiro (TI, 08/12/2026)
        cont["proibido" if v.get("motivo") else "sem_operador"] += 1
        pend.append(_linha(k, v, info, c["op"], {"cotacao": c["cotacao"], "cotacao_dia": c["data"].isoformat()}))
    return pend, resol, dict(cont)


def cruzar_codigo(ant: dict, genericos: set, os_info: dict, notas: list, ini_v: date, fim_v: date):
    """ant = {código do cliente: [{dia, op, os, loja, loja_nome, nota}]} (vendas com operador do televendas desde o início da janela)
    → (pendentes, resolvidas, contagens) da validação pelo código do cliente. Uma linha por (loja, O.S.)."""
    cont = defaultdict(int)
    vendas = _juntar_notas(notas, ini_v, fim_v)
    pend, resol = [], []
    for k, v in vendas.items():
        cod = str(v.get("cli") or "").strip()
        if not cod or cod in genericos:
            continue
        refs = [a for a in ant.get(cod, []) if a["dia"] <= v["dia"] and (a["loja"], a["os"]) != k]
        if not refs:
            continue
        cont["batem"] += 1
        if str((os_info.get(k) or {}).get("op") or "").strip() not in ("", "0", "None"):
            cont["ja_tem_operador"] += 1
            resol.append({"loja_cod": k[0], "os": k[1], "cliente": v.get("cliente")})
            continue
        a = min(refs, key=lambda a: (a["dia"], a["os"]))      # quem vendeu PRIMEIRO no período (TI, 08/12/2026)
        cont["proibido" if v.get("motivo") else "sem_operador"] += 1
        pend.append(_linha(k, v, os_info.get(k), a["op"], {"validacao": "codigo", "ref_os": a["os"], "ref_nota": a.get("nota") or None,
                                                           "ref_dia": a["dia"].isoformat(), "ref_loja": a.get("loja_nome") or a["loja"]}))
    return pend, resol, dict(cont)


def cruzar_kommo(leads: list, os_info: dict, notas: list, ini_v: date, fim_v: date, cots: list = ()):
    """leads = [{lead_id, entrou, op, tels}] (cartões do Kommo com operadora reconhecida) → (pendentes, resolvidas, contagens) da validação
    via Kommo: venda de 0 a DIAS_KOMMO dias depois de o cliente entrar no Kommo. Duas operadoras (TI, 11/12/2026): vale a que FEZ O
    ORÇAMENTO para o cliente (cotação do televendas pelo telefone, até o dia da venda); sem orçamento, a que recebeu o cliente PRIMEIRO
    (o cartão que entrou primeiro). cots = [{cotacao, data, tels, op}] (as cotações do televendas)."""
    cot_tel = defaultdict(list)
    for c in cots:
        if c.get("op"):
            for t in c["tels"]:
                cot_tel[t].append(c)
    por_tel = defaultdict(list)
    for l in leads:
        if l.get("op") and (l.get("entradas") or l.get("entrou")):
            for t in l["tels"]:
                por_tel[t].append(l)
    cont = defaultdict(int)
    vendas = _juntar_notas(notas, ini_v, fim_v)
    pend, resol = [], []
    for k, v in vendas.items():
        # entrada que vale = a última vez que o cliente entrou (cartão novo) ou voltou a conversar até o dia da venda, nos 60 dias
        cands, vistos = [], set()
        for t in v["tels"]:
            for l in por_tel.get(t, []):
                ents = [e for e in (l.get("entradas") or [l["entrou"]]) if e <= v["dia"] <= e + timedelta(days=DIAS_KOMMO)]
                if ents and l["lead_id"] not in vistos:
                    vistos.add(l["lead_id"])
                    cands.append(dict(l, entrou=max(ents)))
        if not cands:
            continue
        cont["batem"] += 1
        if str((os_info.get(k) or {}).get("op") or "").strip() not in ("", "0", "None"):
            cont["ja_tem_operador"] += 1
            resol.append({"loja_cod": k[0], "os": k[1], "cliente": v.get("cliente")})
            continue
        ops = {l["op"]["codigo"] for l in cands}
        if len(ops) > 1:
            cont["duas_operadoras"] += 1
            orc = sorted((c for t in v["tels"] for c in cot_tel.get(t, []) if c["op"]["codigo"] in ops and c["data"] <= v["dia"]),
                         key=lambda c: (c["data"], c["cotacao"]))
            if orc:
                cont["desempate_orcamento"] += 1
                cands = [l for l in cands if l["op"]["codigo"] == orc[0]["op"]["codigo"]]
        l = min(cands, key=lambda l: (l["entrou"], l["lead_id"]))     # quem recebeu o cliente primeiro
        cont["proibido" if v.get("motivo") else "sem_operador"] += 1
        pend.append(_linha(k, v, os_info.get(k), l["op"], {"validacao": "kommo", "lead_id": l["lead_id"], "lead_dia": l["entrou"].isoformat()}))
    return pend, resol, dict(cont)


def juntar(pend_tel: list, pend_cod: list, pend_kommo: list = ()) -> list:
    """A mesma venda nas duas validações ("ambos"): vale a operadora que VENDEU primeiro para o cliente (TI, 08/12/2026), com a cotação junto.
    💬 Kommo: só entra a venda que as outras duas não acharam; se acharam, a linha ganha o link do cartão do Kommo (TI, 11/12/2026)."""
    por = {(p["loja_cod"], p["os"]): dict(p, validacao="telefone") for p in pend_tel}
    for p in pend_cod:
        k = (p["loja_cod"], p["os"])
        if k in por:
            por[k].update(validacao="ambos", operador_cod=p["operador_cod"], operador_nome=p["operador_nome"],
                          ref_os=p["ref_os"], ref_nota=p["ref_nota"], ref_dia=p["ref_dia"], ref_loja=p["ref_loja"])
        else:
            por[k] = p
    for p in pend_kommo:
        k = (p["loja_cod"], p["os"])
        if k in por:
            por[k].update(lead_id=p["lead_id"], lead_dia=p["lead_dia"])
        else:
            por[k] = p
    return list(por.values())


def motivo_proibido(v: dict):
    """Só pode receber operador a venda que CONTA no Varejo do Jonathan (TI, 08/12/2026: "nunca" em RECAP-PVH, RECAP-VLH, FOX-GM…):
    loja do Varejo (8 lojas) · tipo de preço VAREJO (1/11) · não é da equipe do Atacado · tem item que conta no Varejo.
    → None (pode) ou o motivo (vai para "🚫 Proibido incluir", o robô da 348 nunca mexe)."""
    from varejo_filtros import LOJAS_VAREJO
    if str(v.get("loja")) not in LOJAS_VAREJO:
        return f"Loja fora do Varejo ({v.get('loja_nome') or v.get('loja')})"
    if v.get("tipo") not in TIPOS_VAREJO:
        return f"Tipo de preço não é Varejo ({v.get('tipo')})"
    if v.get("atacado"):
        return "Venda da equipe do Atacado"
    if v.get("sem_item_varejo"):
        return "Nenhum item conta no Varejo"
    return None


def _juntar_notas(notas: list, ini_v: date, fim_v: date) -> dict:
    """Notas → uma venda por (loja, O.S.). Conta no Varejo se ALGUMA nota da O.S. conta (motivo da 1ª, senão)."""
    vendas = {}
    for n in notas:
        if not (ini_v <= n["dia"] <= fim_v) or not n.get("os"):
            continue
        k = (n["loja"], n["os"])
        v = vendas.get(k)
        if v is None:
            v = vendas[k] = dict(n, valor=0.0, tels=set(n["tels"]), motivo=motivo_proibido(n))
        else:
            v["tels"] = set(v["tels"]) | set(n["tels"])
            v["dia"] = min(v["dia"], n["dia"])
            if v["motivo"] and not motivo_proibido(n):
                v["motivo"] = None
        v["valor"] += float(n["valor"] or 0)
    return vendas


def _linha(k, v, info, op, extra) -> dict:
    out = {"loja_cod": k[0], "os": k[1], "loja": v.get("loja_nome") or k[0], "nota": v.get("nota"), "dia": v["dia"].isoformat(),
           "valor": round(v["valor"], 2), "operador_cod": op["codigo"], "operador_nome": op["nome"],
           "cotacao_os": str((info or {}).get("cot") or "") or None, "cliente": v.get("cliente"), **extra}
    if v.get("motivo"):
        out.update(situacao="proibido", motivo_proibido=v["motivo"])
    return out


# ── Leitura ────────────────────────────────────────────────────────────────────────────────────────────────────────
def ler_cotacoes(cli, seg, ini: date, fim: date, operadores: list) -> list:
    import ligacoes_lojas as ll
    import inteligencia_mercado as im
    out = {}
    for a, b in im._pedacos(ini, fim):
        tt = cv.login_analytics(cli, seg["ANALYTICS_LOGIN"], seg["ANALYTICS_SENHA"])
        els = im._filtro(cli, tt, a, b)
        if not els:
            continue
        for c in ll.cotacoes(cv.relatorio(cli, tt, REL_COT, DASH_COT, ll.filtro_dias(els))):
            out[str(c["cotacao"])] = {"cotacao": str(c["cotacao"]), "data": c["data"], "tels": tels8(c["telefone"]),
                                      "op": operador_da_cotacao(c.get("operador"), operadores)}
        print(f"📄 Cotações do televendas {a:%d/%m} a {b:%d/%m}: {len(out)} até agora")
    return list(out.values())


def ler_movere(ini_os: date, ini_v: date, fim_v: date, operadores: list = ()):
    from varejo_filtros import fora_do_varejo, vendedor_do_atacado
    from resultados_varejo import cadastro_carro
    import movere_api as ma
    import inteligencia_mercado as im
    convertidas, os_info, notas = set(), {}, []
    ops = {o["codigo"]: o for o in operadores}
    ant, tel_por_cod = defaultdict(list), defaultdict(set)
    with httpx.Client(timeout=180) as c:
        tok = ma.login(c)
        lojas = ma.lojas(c, tok)
        nomes = im.nomes_lojas(ma, c, tok)
        cad = cadastro_carro(c, tok)                      # pneus de carro: a mesma regra do Varejo do Jonathan
        for st in (2, 1):
            for x in ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", ini_os, fim_v, {"status": st}, lojas_=lojas):
                o = x.get("orcamento") or x
                if o.get("idcotacao"):
                    convertidas.add(str(o["idcotacao"]))
                if o.get("idorcamento"):
                    lj, op = str(x.get("_loja") or ""), str((o.get("comercial") or {}).get("idoperador") or "")
                    os_info[(lj, str(o["idorcamento"]))] = {"op": op, "cot": str(o.get("idcotacao") or "")}
                    cl = o.get("cliente") or {}
                    cod = str(cl.get("idclifor") or "").strip()
                    if cod:
                        tel_por_cod[cod] |= tels8(cl.get("fonecelular"), cl.get("fonecom"))
                    d = ma._dia(o.get("dataemissaonf")) if st == 2 else None
                    if st == 2 and cod and op in ops and d:          # 🪪 venda anterior com operador do televendas
                        ant[cod].append({"dia": d, "op": ops[op], "os": str(o["idorcamento"]), "loja": lj, "loja_nome": nomes.get(lj, lj),
                                         "nota": str(o.get("idnotafiscal") or o.get("numeronf") or "") or None})
        for x in ma.buscar_paralelo(c, tok, "/api/NotasFiscaisEmitidas", ini_v, fim_v, lojas_=lojas):
            nf = x.get("NF") or x
            if ma.tipo_nota(nf) != "venda":
                continue
            cm, cl = nf.get("Comercial") or {}, nf.get("Cliente") or {}
            lj = str(x.get("_loja") or "")
            try:
                tipo = int(cm.get("tipopreco") or 0)
            except (TypeError, ValueError):
                tipo = 0
            notas.append({"loja": lj, "loja_nome": nomes.get(lj, lj), "os": str(cm.get("idorcamento") or ""),
                          "nota": str(nf.get("idnotafiscal") or ""), "dia": ma._dia(nf.get("dtaemissao")),
                          "valor": float(nf.get("valortotalnota") or 0), "tels": tels8(cl.get("fonecelular"), cl.get("fonecom")),
                          "cliente": str(cl.get("razaosocial") or cl.get("nome") or "").strip()[:120] or None,   # só no banco (admin), nunca no registro
                          "tipo": tipo, "cli": str(cl.get("idclifor") or "").strip(),
                          "atacado": vendedor_do_atacado(cm.get("nomevendedor"), cm.get("idvendedor")),
                          "sem_item_varejo": bool(nf.get("Produtos")) and all(fora_do_varejo(p.get("codigo"), p.get("descricao"), cad)
                                                                             for p in nf.get("Produtos") or [])})
            if str(cl.get("idclifor") or "").strip():
                tel_por_cod[str(cl.get("idclifor")).strip()] |= tels8(cl.get("fonecelular"), cl.get("fonecom"))
    notas = [n for n in notas if n["dia"]]
    genericos = {c for c, ts in tel_por_cod.items() if len(ts) > 5} | {"0", "1"}   # "consumidor final" e afins
    print(f"🧾 API do Movere: {len(convertidas)} cotações viraram O.S. · {len(os_info)} O.S. · {len(notas)} notas de venda desde {ini_v:%d/%m}"
          f" · {len(ant)} clientes com venda do televendas · {len(genericos)} códigos genéricos fora")
    return convertidas, os_info, notas, ant, genericos


def ler_kommo(cli, token: str, desde: date, operadores: list) -> list:
    """Cartões do Funil Principal do Kommo criados desde `desde` (fora os que estão nas etapas de disparo) com a operadora responsável
    reconhecida e os 8 últimos dígitos dos telefones. Nada de nome nem telefone vai para o banco ou para o registro."""
    import funil_televendas as ft
    import inteligencia_mercado as im
    import ligacoes_lojas as ll
    k = im.Kommo(cli, token)
    users = {u["id"]: u.get("name") or "" for u in k.todas("/users", "users")}
    brutos = [l for l in k.todas(f"/leads?filter%5Bcreated_at%5D%5Bfrom%5D={im._ts(desde)}&filter%5Bpipeline_id%5D={ll.FUNIL}&with=contacts", "leads")
              if l.get("pipeline_id") == ll.FUNIL and l.get("status_id") not in ft.DISPARO]
    # Cliente antigo que VOLTOU a conversar (TI, 13/12/2026: cartão de julho, voltou em 11/12 e comprou em 12/12): o dia em que ele abriu
    # uma conversa nova também vale como "entrou" para os 60 dias. Os cartões dessas conversas que não foram criados no período entram também.
    voltas = {}
    tok_chats = os.environ.get("KOMMO_TOKEN_CHATS", "").strip()
    if tok_chats:
        try:
            import kommo_venda_ganha as kv
            voltas = {lid: [d for d in ds if d >= desde] for lid, ds in kv.voltas_por_cartao(tok_chats).items()}
            voltas = {lid: ds for lid, ds in voltas.items() if ds}
            ja = {l["id"] for l in brutos}
            extra = [l for l in kv.buscar_cartoes(k, {lid for lid in voltas if lid not in ja}, contatos=True)
                     if l.get("pipeline_id") == ll.FUNIL and l.get("status_id") not in ft.DISPARO]
            brutos += extra
            print(f"💬 Clientes que voltaram a conversar desde {desde:%d/%m}: {len(voltas)} cartões · {len(extra)} cartões antigos entram pela volta")
        except Exception as e:
            print(f"⚠️ Não li as voltas dos clientes no Kommo ({type(e).__name__}): sigo só com a data de criação do cartão")
    ops = {uid: operador_da_cotacao(n, operadores) for uid, n in users.items()}
    leads, sem_op = [], 0
    for l in brutos:
        op = ops.get(l.get("responsible_user_id"))
        if not op:
            sem_op += 1
            continue
        criado = im._dia(l.get("created_at"))
        entradas = sorted({d for d in [criado] + voltas.get(l["id"], []) if d})
        leads.append({"lead_id": l["id"], "entrou": criado, "entradas": entradas, "op": op,
                      "_cids": [x["id"] for x in (l.get("_embedded") or {}).get("contacts") or []]})
    tel = im.telefones(k, {c for l in leads for c in l["_cids"]})
    for l in leads:
        l["tels"] = set().union(*[tel.get(c, set()) for c in l.pop("_cids")] or [set()])
    print(f"💬 Kommo: {len(brutos)} cartões desde {desde:%d/%m} · {len(leads)} com operadora do televendas responsável · {sem_op} com outra pessoa")
    return leads


def inicio_com_pendentes(ini_v: date, dias_pendentes: list, hoje: date) -> date:
    """A janela das vendas volta até a venda mais antiga ainda "para lançar"/"erro" (até 30 dias): assim a venda que saiu dos 7 dias
    antes de ser lançada é conferida de novo pela regra e o robô da 348 lança (TI, 08/12/2026: 2 vendas de 01/12 ficaram paradas)."""
    limite = hoje - timedelta(days=30)
    ds = [d for d in dias_pendentes if d and limite <= d < ini_v]
    return min(ds) if ds else ini_v


def dias_pendentes(cli, chave) -> list:
    try:
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=dia&situacao=in.(pendente,erro)",
                    headers=cv._sb_headers(chave))
        r.raise_for_status()
        return [date.fromisoformat(x["dia"]) for x in r.json() if x.get("dia")]
    except Exception as e:
        print(f"ℹ️ Não li as vendas ainda para lançar ({type(e).__name__}): sigo com os {DIAS_VENDAS} dias"); return []


def gravar(cli, chave, pend, resol):
    r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/validacao_gravar", headers=cv._sb_headers(chave),
                 json={"p_linhas": pend, "p_resolvidas": resol})
    if r.status_code == 404:
        print("ℹ️ Falta rodar o SQL 52 no Supabase: a lista não foi gravada"); return
    r.raise_for_status()
    print(f"✅ Gravado: {len(pend)} para validar · {len(resol)} já com operador")
    completar_cliente(cli, chave, pend + resol)


def completar_cliente(cli, chave, linhas):
    """Coluna "Cliente" (SQL 61): preenche o nome nas vendas da lista que ainda estão sem (as já lançadas ou já com operador não voltam
    como "para validar"). Só o admin lê; o registro mostra só a contagem."""
    nomes = {(x["loja_cod"], x["os"]): x.get("cliente") for x in linhas if x.get("cliente")}
    if not nomes:
        return
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os&cliente=is.null&limit=5000", headers=cv._sb_headers(chave))
    if r.status_code != 200:
        print("ℹ️ Falta rodar o SQL 61 (coluna Cliente)"); return
    n = 0
    for x in r.json():
        nome = nomes.get((x["loja_cod"], x["os"]))
        if nome:
            cli.patch(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?loja_cod=eq.{x['loja_cod']}&os=eq.{x['os']}",
                      headers=cv._sb_headers(chave, {"Prefer": "return=minimal"}), json={"cliente": nome}).raise_for_status()
            n += 1
    print(f"👤 Nome do cliente preenchido em {n} venda(s) da lista")


def vendas_televendas(notas, os_info, ini_v, fim_v, operadores) -> list:
    """As vendas (loja, O.S.) do período cuja O.S. JÁ tem operadora do televendas (a loja usou a cotação do televendas): vão para o
    Kommo como venda ganha mesmo sem passar pela Validação (TI, 13/12/2026)."""
    ops = {o["codigo"]: o["nome"] for o in operadores}
    out = []
    for k, v in _juntar_notas(notas, ini_v, fim_v).items():
        op = str((os_info.get(k) or {}).get("op") or "")
        if op in ops and v["valor"] > 0:
            out.append({"loja_cod": k[0], "os": k[1], "nota": v.get("nota"), "dia": v["dia"].isoformat(), "valor": round(v["valor"], 2),
                        "operador_nome": ops[op]})
    return out


def trocados(lancadas: list, os_info: dict, operadores: list) -> list:
    """⚠️ Operador trocado depois (TI, 13/12/2026): as vendas em que o robô da 348 colocou a operadora ('lancado') e que AGORA, na O.S. do
    Movere, estão com outro operador ou sem operador. Só confere as O.S. que a API leu nesta rodada (as outras ficam como estavam)."""
    nomes = {o["codigo"]: o["nome"] for o in operadores}
    out = []
    for x in lancadas:
        info = os_info.get((str(x.get("loja_cod")), str(x.get("os"))))
        if info is None:
            continue
        atual = str(info.get("op") or "")
        out.append({"loja_cod": str(x["loja_cod"]), "os": str(x["os"]), "atual_cod": atual,
                    "atual_nome": nomes.get(atual) or (f"código {atual}" if atual else None)})
    return out


def aviso_trocado(novas: list) -> dict:
    """O aviso no celular do admin. Sem nome nem telefone do cliente: nota, loja e as operadoras."""
    x = novas[0]
    agora = x.get("trocado_nome") or "SEM operador"
    if len(novas) == 1:
        corpo = (f"Nota {x.get('nota')} ({x.get('loja')}): o robô colocou {x.get('operador_nome')} na 348 e agora está {agora}. "
                 "Isso não era para acontecer. Toque para ver na Validação.")
    else:
        corpo = (f"{len(novas)} vendas que o robô lançou na 348 estão com outro operador agora (ex.: nota {x.get('nota')}, "
                 f"{x.get('operador_nome')} → {agora}). Toque para ver na Validação.")
    return {"titulo": "⚠️ Operador trocado depois do robô", "corpo": corpo, "url": "/televendas.html?validacao=1", "tag": "fox-op-trocado"}


def conferir_trocados(cli, chave, os_info: dict, operadores: list, dry: bool = False):
    """Confere as vendas lançadas pelo robô, grava quem está agora (SQL 64) e avisa o admin UMA vez por troca (celular + raposa)."""
    try:
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os,nota,loja,operador_cod,operador_nome,trocado_cod"
                    "&situacao=eq.lancado&limit=5000", headers=cv._sb_headers(chave))
        r.raise_for_status()
        lancadas = r.json()
    except Exception as e:
        print(f"ℹ️ Não conferi o operador das vendas lançadas ({type(e).__name__})"); return
    linhas = trocados(lancadas, os_info, operadores)
    agora = {(l["loja_cod"], l["os"]): l for l in linhas}
    errados = [x for x in lancadas if (str(x["loja_cod"]), str(x["os"])) in agora
               and agora[(str(x["loja_cod"]), str(x["os"]))]["atual_cod"] != str(x["operador_cod"])]
    print(f"🔒 Operador das vendas lançadas pelo robô: {len(linhas)} conferidas · {len(errados)} com outro operador agora")
    for x in errados:
        a = agora[(str(x["loja_cod"]), str(x["os"]))]
        print(f"   ⚠️ nota {x.get('nota')} · loja {x.get('loja')} · O.S. {x['os']}: o robô colocou {x.get('operador_nome')}, agora "
              f"{a['atual_nome'] or 'SEM operador'}")
    if dry or not linhas:
        return
    r = cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/validacao_trocado", headers=cv._sb_headers(chave), json={"p_linhas": linhas})
    if r.status_code == 404:
        print("ℹ️ Falta rodar o SQL 64 no Supabase: o aviso de operador trocado não foi gravado"); return
    r.raise_for_status()
    novas = r.json() or []
    if not novas:
        return
    try:
        import avisos_ligacoes as al
        adm = al.sb_get(cli, chave, "perfis?select=id&ativo=eq.true&funcoes=cs.%7Badmin%7D")
        a = aviso_trocado(novas)
        hoje = datetime.now(cv.TZ_LOJA).date().isoformat()
        cli.post(f"{cv.SUPABASE_URL}/rest/v1/avisos_fernanda?on_conflict=perfil_id,dia,turno",
                 headers=cv._sb_headers(chave) | {"Prefer": "resolution=merge-duplicates,return=minimal"},
                 json=[{"perfil_id": p["id"], "dia": hoje, "turno": f"trocado-{int(time.time())}", "titulo": a["titulo"], "texto": a["corpo"]}
                       for p in adm])
        out = al.mandar_avisos(cli, chave, {p["id"]: a for p in adm})
        print(f"📲 Aviso de operador trocado: {len(novas)} venda(s) nova(s) · enviado para {out.get('enviados', 0)} aparelho(s) do admin")
    except Exception as e:
        print(f"⚠️ Não consegui mandar o aviso de operador trocado ({type(e).__name__}); ele está na tela da Validação")


def venda_ganha_kommo(cli, chave, tels_por_os, modo, vendas_tv=()):
    """🟢 A venda que já recebeu a operadora vai para o Kommo como VENDA GANHA (TI, 11/12/2026; kommo_venda_ganha.py, SQL 62) e, desde
    13/12/2026, também toda venda com operadora do televendas (a loja usou a cotação; SQL 63)."""
    tok = os.environ.get("KOMMO_TOKEN", "").strip()
    if not tok:
        return
    import kommo_venda_ganha as kv
    for nome, fn in (("Validação", lambda: kv.processar(cli, chave, tok, tels_por_os, modo)),
                     ("vendas do televendas", lambda: kv.processar_televendas(cli, chave, tok, list(vendas_tv), tels_por_os, modo))):
        try:
            fn()
        except Exception as e:
            print(f"⚠️ Kommo venda ganha ({nome}): {type(e).__name__}: {str(e)[:150]} (a validação já está gravada)")


def main() -> int:
    import televendas_config as tc
    hoje = datetime.now(cv.TZ_LOJA).date()
    ontem = hoje - timedelta(days=1)
    # 3 rodadas por dia (6h, 12h, 17h45; TI, 08/12/2026): as vendas vão até HOJE (a de manhã já aparece ao meio-dia). As cotações do
    # televendas de hoje só chegam no Analytics de madrugada: a validação pela cotação de uma venda de hoje sai na rodada das 6h de amanhã.
    ini_cot, ini_v, fim_v = inicio_janela(hoje), hoje - timedelta(days=DIAS_VENDAS - 1), hoje
    seg = {n: os.environ.get(n, "") for n in ("ANALYTICS_LOGIN", "ANALYTICS_SENHA", "SUPABASE_SERVICE_KEY")}
    if any(not v for v in seg.values()):
        print("❌ Faltam segredos"); return 1
    print(f"🔎 Cotações do televendas de {ini_cot:%d/%m/%Y} a {hoje:%d/%m/%Y} × vendas do Varejo de {ini_v:%d/%m} a {fim_v:%d/%m}")
    with httpx.Client(timeout=180) as cli:
        desde = os.environ.get("VENDAS_DESDE", "").strip()      # conferência de um período maior (ex.: o mês todo), à mão
        if desde:
            d = datetime.strptime(desde, "%d/%m/%Y").date() if "/" in desde else date.fromisoformat(desde)
            if d < ini_v:
                print(f"📅 Conferência pedida: vendas desde {d:%d/%m/%Y}")
                ini_v = d
        ini_p = inicio_com_pendentes(ini_v, dias_pendentes(cli, seg["SUPABASE_SERVICE_KEY"]), hoje)
        if ini_p < ini_v:
            print(f"⏪ Ainda há venda para lançar desde {ini_p:%d/%m}: as vendas são lidas desde esse dia")
            ini_v = ini_p
        cots = ler_cotacoes(cli, seg, ini_cot, hoje, tc.OPERADORES)
        print(f"📄 {len(cots)} cotações do televendas · {sum(1 for c in cots if c['op'])} com operadora reconhecida")
        convertidas, os_info, notas, ant, genericos = ler_movere(ini_cot, ini_v, fim_v, tc.OPERADORES)
        p1, r1, c1 = cruzar_validacao(cots, convertidas, os_info, notas, ini_v, fim_v)
        p2, r2, c2 = cruzar_codigo(ant, genericos, os_info, notas, ini_v, fim_v)
        p3, r3, c3 = [], [], {}
        tok_k = os.environ.get("KOMMO_TOKEN", "").strip()
        if tok_k:
            try:
                p3, r3, c3 = cruzar_kommo(ler_kommo(cli, tok_k, ini_v - timedelta(days=DIAS_KOMMO), tc.OPERADORES), os_info, notas, ini_v, fim_v, cots)
            except Exception as e:
                print(f"⚠️ Validação via Kommo: {type(e).__name__}: {str(e)[:120]} (segue com as outras duas)")
        else:
            print("ℹ️ Sem o segredo KOMMO_TOKEN: a validação via Kommo fica de fora")
        for nome, p_, c_ in (("📞 8 dígitos (cotação)", p1, c1), ("🪪 código do cliente (venda anterior)", p2, c2), ("💬 via Kommo (60 dias)", p3, c3)):
            print(f"📊 {nome}: batem {c_.get('batem', 0)} · já com operador {c_.get('ja_tem_operador', 0)} · SEM operador (para validar): "
                  f"{c_.get('sem_operador', 0)} · R$ {sum(p['valor'] for p in p_ if p.get('situacao') != 'proibido'):,.2f} · "
                  f"🚫 proibido incluir (não conta no Varejo): {c_.get('proibido', 0)}")
        pend = juntar(p1, p2, p3)
        resol = [r for r in {(x["loja_cod"], x["os"]): x for x in r1 + r2 + r3}.values()]
        ok = [p for p in pend if p.get("situacao") != "proibido"]
        print(f"📊 lista: {len(ok)} vendas para validar (nas duas: {sum(1 for p in ok if p['validacao'] == 'ambos')} · só via Kommo: "
              f"{sum(1 for p in ok if p['validacao'] == 'kommo')} · com cartão do Kommo: {sum(1 for p in ok if p.get('lead_id'))}) · "
              f"R$ {sum(p['valor'] for p in ok):,.2f} · 🚫 proibido incluir: {len(pend) - len(ok)}")
        por = defaultdict(lambda: [0, 0.0])
        for p in ok:
            por[(p["validacao"], p["operador_nome"])][0] += 1
            por[(p["validacao"], p["operador_nome"])][1] += p["valor"]
        for (va, op), (n, v) in sorted(por.items()):
            print(f"   {va:9} · {op}: {n} venda(s) · R$ {v:,.2f}")
        pd = defaultdict(int)
        for p in ok:
            pd[p["dia"]] += 1
        print("   por dia da venda: " + " · ".join(f"{d[8:10]}/{d[5:7]} {n}" for d, n in sorted(pd.items())))
        if c3.get("duas_operadoras"):
            print(f"   💬 duas operadoras no mesmo cliente: {c3['duas_operadoras']} (resolvido pelo orçamento: {c3.get('desempate_orcamento', 0)},"
                  f" o resto pela entrada mais antiga)")
        if DRY:   # teste: lista as vendas que a regra do Kommo acharia (só números e nomes das operadoras)
            for p in sorted((p for p in p3 if p.get("situacao") != "proibido"), key=lambda p: p["dia"]):
                print(f"   💬 KOMMO nota {p.get('nota')} · loja {p.get('loja')} · O.S. {p['os']} · {p['dia']} · R$ {p['valor']:,.2f} · "
                      f"{p['operador_nome']} · cartão {p.get('lead_id')} · entrou/voltou em {p.get('lead_dia')}")
        tels_por_os = {k: set(v["tels"]) for k, v in _juntar_notas(notas, ini_v, fim_v).items()}
        if DRY:
            print("TESTE: nada foi gravado.")
            conferir_trocados(cli, seg["SUPABASE_SERVICE_KEY"], os_info, tc.OPERADORES, dry=True)
            venda_ganha_kommo(cli, seg["SUPABASE_SERVICE_KEY"], tels_por_os, "teste", vendas_televendas(notas, os_info, ini_v, fim_v, tc.OPERADORES))
            return 0
        gravar(cli, seg["SUPABASE_SERVICE_KEY"], pend, resol)
        conferir_trocados(cli, seg["SUPABASE_SERVICE_KEY"], os_info, tc.OPERADORES)
        venda_ganha_kommo(cli, seg["SUPABASE_SERVICE_KEY"], tels_por_os, os.environ.get("KOMMO_VENDA", "teste"),
                          vendas_televendas(notas, os_info, ini_v, fim_v, tc.OPERADORES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
