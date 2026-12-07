"""
conferencia_bi.py · Conferência API do Movere × BI (Analytics), até ontem, com o MOTIVO de cada diferença (TI, 29/11/2026)
===========================================================================================================================
O BI só tem até ontem (atualiza de madrugada): a venda do dia 30 só entra na conferência quando virar o dia 1º.
Compara CLIENTE × DIA (o código do cliente é o mesmo nos dois) e, onde não bate, diz o porquê:
  · "Cancelada no Movere e ainda no BI"   → a nota foi cancelada depois que o BI atualizou (ou o BI não tirou)
  · "Venda no Movere que não foi para o BI"
  · "No BI e não na API"                 → venda que o BI conta e o Movere não (ex.: cancelada, outra loja/operador)
  · "Frete"                              → a diferença é o frete da nota
  · "Valor diferente"                    → desconto/ajuste/devolução lançados depois
Cada motivo leva: cliente (código e nome), dia, nº da nota, nº da O.S., valor na API, valor no BI e a diferença.
Nada disso vai para o registro público do GitHub: só contagens. Fica no banco (conferencia_bi, só quem tem login lê).
"""
import os, unicodedata
from datetime import date, timedelta

import conferir_vendas_movere as cv

MD = lambda: f"/gdc/md/{cv.PID}"
A_COD_CLIENTE, A_NOTA, A_ESTAB = 1513, 1550, 1583
A_OPERADOR = 410825   # NomeOperador (o operador do televendas da venda; conferido 29/11/2026)


def _norm(s) -> str:
    return " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper().split())


def _num(x) -> float:
    try:
        return round(float(str(x).replace(",", "")), 2)
    except (TypeError, ValueError):
        return 0.0


def _df(cli, tt, attr_uri: str) -> str:
    return cv._gd_json(cli, tt, attr_uri)["attribute"]["content"]["displayForms"][0]["meta"]["uri"]


def _iso(d) -> str:
    """'13/11/2026' → '2026-11-13' (o BI devolve o dia como no título do elemento)."""
    x = cv.data_br(d)
    return x.isoformat() if x else str(d)[:10]


def _df_dia(cli, tt) -> str:
    """Forma do dia 'yyyy-mm-dd' (a 1ª forma do atributo é a americana mm/dd/yyyy)."""
    fs = cv._gd_json(cli, tt, f"{MD()}/obj/{cv.ATTR_DIA}")["attribute"]["content"]["displayForms"]
    return next((d["meta"]["uri"] for d in fs if d["meta"]["title"].startswith("yyyy-mm-dd")), fs[0]["meta"]["uri"])


def bi_por_cliente_dia(cli, tt, rel_id: int, ini: date, fim: date, attr_grupo=None, log=print, filtros=()) -> list:
    """Linhas do BI: [{cliente, dia, nota, grupo, valor}] com o relatório do BI (e os filtros dele), quebrado por
    cliente × dia (+ grupo, ex.: NomeOperador) × nota."""
    from analytics_varejo_diag import executar
    rep = cv._gd_json(cli, tt, f"{MD()}/obj/{rel_id}")["report"]
    base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    metricas = [m["uri"] for m in (base.get("grid") or {}).get("metrics") or [] if m.get("uri")]
    if not metricas:
        raise RuntimeError(f"relatório {rel_id} sem métrica")
    dias = [cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((fim - ini).days + 1)]
    dias = [u for u in dias if u]
    if not dias:
        return []
    extras = (f"[{MD()}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias)})",) + tuple(filtros)
    fixos = [_df(cli, tt, f"{MD()}/obj/{A_COD_CLIENTE}"), _df_dia(cli, tt)]
    grupo = [_df(cli, tt, f"{MD()}/obj/{attr_grupo}")] if attr_grupo else []
    nota = [_df(cli, tt, f"{MD()}/obj/{A_NOTA}")]
    r = executar(cli, tt, base, fixos + grupo + nota, metricas[:1], (), extras)
    if not isinstance(r, list):   # sem a nota fiscal, se o BI recusar
        log(f"   BI recusou com a nota ({r}); tentando sem a nota")
        nota = []
        r = executar(cli, tt, base, fixos + grupo, metricas[:1], (), extras)
    if not isinstance(r, list):
        raise RuntimeError(f"BI recusou a conferência: {r}")
    n = len(fixos) + len(grupo) + len(nota)
    out = [{"cliente": str(l[0]).strip(), "dia": _iso(l[1]), "nota": str(l[n - 1]).strip() if nota else "",
            "grupo": str(l[2]).strip() if grupo else "", "valor": cv.numero_br(l[n])} for l in r[1:] if len(l) > n]
    log(f"   BI: {len(out)} linhas (cliente × dia × nota)")
    return out


def casar_nome(nome_bi: str, nomes: list):
    """Nome do BI ('SABRINA ROCHA PARDO') → nome do painel ('Sabrina Rocha') se TODAS as palavras do painel estão nele
    (a outra Sabrina, 'SABRINA DUARTE MOREIRA', não casa)."""
    pal = set(_norm(nome_bi).split())
    for n in nomes:
        if set(_norm(n).split()) <= pal:
            return n
    return None


def notas_para_conferir(notas_brutas: list, os_op: dict, nomes: dict, ini: date, fim: date) -> list:
    """Notas da API (venda +, devolução −) das O.S. de cada grupo, INCLUSIVE as canceladas (marcadas), de ini a fim.
    os_op = {nº O.S.: código}; nomes = {código: nome do grupo}."""
    import movere_api as ma
    out = []
    for x in notas_brutas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        from televendas_api import chave_os
        cod = os_op.get(chave_os(x.get("_loja"), cm.get("idorcamento")))
        if not cod:
            continue
        d = ma._dia(nf.get("dtaemissao"))
        if not d or not (ini <= d <= fim):
            continue
        canc = ma.cancelada(nf)
        tipo = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
        if tipo == "outra":
            continue
        cl = nf.get("Cliente") or {}
        sinal = 1 if tipo == "venda" else -1
        out.append({"grupo": nomes.get(cod, cod), "cliente": str(cl.get("idclifor") or "").strip(),
                    "nome": str(cl.get("razaosocial") or cl.get("nome") or "").strip(), "dia": d.isoformat(),
                    "nota": str(nf.get("idnotafiscal") or nf.get("numeronota") or "").strip(),
                    "os": str(cm.get("idorcamento") or ""), "valor": sinal * float(nf.get("valortotalnota") or 0),
                    "frete": float((nf.get("Frete") or {}).get("valorfrete") or 0), "cancelada": canc})
    return out


def comparar(api: list, bi: list, grupo_do_bi=None) -> dict:
    """api = [{grupo, cliente, nome, dia, nota, os, valor, cancelada, frete}] (venda +, devolução −; cancelada com valor dela).
    bi  = [{cliente, dia, nota, grupo, valor}]. grupo_do_bi(linha) → grupo (para o que só está no BI).
    Devolve {grupo: {"api", "bi", "diferenca", "motivos": [...]}} comparando cliente × dia."""
    chaves = {}
    for x in api:
        k = (str(x["cliente"]), x["dia"])
        c = chaves.setdefault(k, {"api": [], "bi": []})
        c["api"].append(x)
    for x in bi:
        k = (str(x["cliente"]), x["dia"])
        chaves.setdefault(k, {"api": [], "bi": []})["bi"].append(x)
    out = {}

    def g(nome):
        return out.setdefault(nome, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})

    api_cli = {}
    for x in api:
        api_cli.setdefault(str(x["cliente"]), []).append(x)
    for (cli_, dia), c in sorted(chaves.items(), key=lambda kv: kv[0][1]):
        validas = [x for x in c["api"] if not x.get("cancelada")]
        canceladas = [x for x in c["api"] if x.get("cancelada")]
        a = round(sum(x["valor"] for x in validas), 2)
        b = round(sum(x["valor"] for x in c["bi"]), 2)
        grupo = (validas or canceladas or [{}])[0].get("grupo") or ((grupo_do_bi(c["bi"][0]) if grupo_do_bi else c["bi"][0].get("grupo")) if c["bi"] else "") or "Sem grupo"
        G = g(grupo)
        G["api"] += a
        G["bi"] += b
        dif = round(a - b, 2)
        if abs(dif) < 0.05:
            continue
        frete = round(sum(x.get("frete") or 0 for x in validas), 2)
        devs = round(sum(x["valor"] for x in validas if x["valor"] < 0), 2)
        if not c["api"]:
            m, e = "No BI e não na API", "O BI conta esta venda e o Movere não tem nota de venda para este cliente neste dia (cancelada, de outra loja/operador ou trocada)."
        elif not validas and canceladas and b:
            m, e = "Cancelada no Movere e ainda no BI", "A nota foi cancelada no Movere; o BI ainda conta (ele atualiza de madrugada)."
        elif validas and all(x["valor"] < 0 for x in validas) and not c["bi"] or devs and abs(dif - devs) < 0.05:
            # 30/11/2026 (TI): devolução (nota negativa) aparecia como "No BI com outro operador"
            orig = sorted({x["dia"] for x in api_cli.get(cli_, []) if x["valor"] > 0 and x["dia"] < dia})
            m, e = "Devolução", (f"Devolução em {dia[8:10]}/{dia[5:7]}" + (f" de uma venda de {orig[-1][8:10]}/{orig[-1][5:7]}" if orig else "") +
                                 ". O painel e a rotina 553 descontam a devolução; o BI não desconta deste grupo (no BI ela fica sem operador, "
                                 "com outro ou de fora).")
        elif not c["bi"]:
            m, e = "Venda no Movere que não foi para o BI", "A nota está no Movere e o BI não tem venda deste cliente neste dia (o BI não pegou ou filtra diferente)."
        elif frete and abs(abs(dif) - frete) < 0.05:
            m, e = "Frete", "A diferença é o frete da nota (um soma o frete e o outro não)."
        else:
            m, e = "Valor diferente", "Os dois têm a venda, com valores diferentes (desconto, devolução ou ajuste lançado depois)."
        ref = (validas or canceladas or [{}])[0]
        G["motivos"].append({"motivo": m, "explica": e, "cliente": cli_, "nome": ref.get("nome") or "", "dia": dia,
                             "nota": ", ".join(sorted({str(x.get("nota")) for x in c["api"] if x.get("nota")} | {x["nota"] for x in c["bi"] if x.get("nota")})),
                             "os": ", ".join(sorted({str(x.get("os")) for x in c["api"] if x.get("os")})),
                             "api": a, "bi": b, "diferenca": dif})
    for G in out.values():
        G["api"], G["bi"] = round(G["api"], 2), round(G["bi"], 2)
        G["diferenca"] = round(G["api"] - G["bi"], 2)
        G["motivos"].sort(key=lambda m: -abs(m["diferenca"]))
    return out


def gravar(cli, chave: str, sistema: str, mes: date, ate: date, conf: dict):
    """Troca a conferência do sistema/mês pela calculada agora (tabela conferencia_bi, SQL 36)."""
    from datetime import datetime, timezone
    H = cv._sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})
    url = f"{cv.SUPABASE_URL}/rest/v1/conferencia_bi"
    cli.delete(f"{url}?sistema=eq.{sistema}&mes=eq.{mes.isoformat()}", headers=cv._sb_headers(chave)).raise_for_status()
    agora = datetime.now(timezone.utc).isoformat()
    rows = [{"sistema": sistema, "mes": mes.isoformat(), "grupo": k, "ate": ate.isoformat(), "api": v["api"], "bi": v["bi"],
             "diferenca": v["diferenca"], "motivos": v["motivos"][:300], "atualizado_em": agora} for k, v in conf.items()]
    if rows:
        cli.post(f"{url}?on_conflict=sistema,mes,grupo", headers=H, json=rows).raise_for_status()


# ── Televendas ────────────────────────────────────────────────────────────────
def periodo(hoje: date):
    """(1º dia do mês, ontem): sempre até ONTEM (o BI só tem até ontem). No dia 1º, o mês anterior inteiro."""
    ate = hoje - timedelta(days=1)
    return ate.replace(day=1), ate


def conferir_televendas(notas_brutas: list, os_lista: list, operadores: list, hoje: date, chave: str = "", log=print,
                        gravar_no_banco: bool = True) -> dict:
    """Compara o televendas da API (notas → O.S. → operador) com o BI (relatório 742591 com os filtros dele, quebrado por NomeOperador),
    do dia 1º até ontem, cliente × dia. Grava em conferencia_bi (sistema 'televendas', grupo = operador).
    O registro público só recebe contagens e totais por operador."""
    import httpx
    from televendas_api import operador_das_os
    ini, ate = periodo(hoje)
    nomes = {o["codigo"]: o["nome"] for o in operadores}
    os_op = operador_das_os(os_lista, set(nomes))
    api = notas_para_conferir(notas_brutas, os_op, nomes, ini, ate)
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = bi_por_cliente_dia(cli, tt, cv.REL_VENDAS, ini, ate, attr_grupo=A_OPERADOR, log=log)
    fora = 0
    for x in bi:   # nome do BI → nome do painel; venda de quem não é do painel (loja, outro operador) fica fora
        x["op_bi"] = x["grupo"]
        x["grupo"] = casar_nome(x["grupo"], list(nomes.values()))
        fora += not x["grupo"]
    outros = {}
    for x in bi:
        if not x["grupo"]:
            o = outros.setdefault((x["cliente"], x["dia"]), {"op": x.get("op_bi") or "", "valor": 0.0})
            o["valor"] += x["valor"]
    bi = [x for x in bi if x["grupo"]]
    log(f"   BI: {len(bi)} linhas dos operadores do painel ({fora} de outros ficaram fora)")
    conf = comparar(api, bi)
    for v in conf.values():   # a venda está no BI, mas com outro operador (ou sem operador)
        for m in v["motivos"]:
            o = outros.get((m["cliente"], m["dia"]))
            if m["motivo"] == "Venda no Movere que não foi para o BI" and o:
                quem = o["op"] if o["op"] and _norm(o["op"]) not in ("NAO INFORMADO", "") else ""
                m["motivo"] = "No BI com outro operador" if quem else "No BI sem operador"
                m["explica"] = (f"O BI tem esta venda (R$ {o['valor']:,.2f}) com o operador {quem.title()}; no Movere a O.S. é desta operadora."
                                if quem else f"O BI tem esta venda (R$ {o['valor']:,.2f}) sem operador (Não informado); no Movere a O.S. é desta operadora.")
    for o in operadores:
        conf.setdefault(o["nome"], {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})
    log(f"🔎 Conferência com o BI de {ini:%d/%m} a {ate:%d/%m}: API {len(api)} notas · BI {len(bi)} linhas")
    for g, v in sorted(conf.items()):
        pct = (v["api"] / v["bi"] - 1) * 100 if v["bi"] else 0
        cont = {}
        for m in v["motivos"]:
            cont[m["motivo"]] = cont.get(m["motivo"], 0) + 1
        log(f"   {g:16} API R$ {v['api']:>12,.2f} · BI R$ {v['bi']:>12,.2f} · {pct:+.2f}% · " +
            (", ".join(f"{k}: {n}" for k, n in cont.items()) or "tudo bate"))
    if gravar_no_banco and chave:
        with httpx.Client(timeout=60) as cli:
            gravar(cli, chave, "televendas", ini, ate, conf)
        log("✅ Conferência gravada (conferencia_bi).")
    return conf


# ── Varejo ────────────────────────────────────────────────────────────────────
REL_VAREJO = 1111480        # "Jonathan - Faturamento Varejo"
A_SEGMENTO = 1539


def notas_varejo(notas_brutas: list, cad: set, ini: date, fim: date, so_atacado: bool = False) -> list:
    """Notas do Varejo (8 lojas, tipo de preço 1/11) nota por nota, com o valor só da parte do varejo (igual ao
    montar_varejo), INCLUSIVE as canceladas (marcadas). Grupo = loja. O.S. = Comercial.idorcamento.
    so_atacado=True: o contrário, só as da equipe do Atacado (ficam fora do Varejo; aparecem na conferência como motivo)."""
    import movere_api as ma
    from varejo_filtros import LOJAS_VAREJO, TIPOS_VAREJO, fora_do_varejo, vendedor_do_atacado
    out = []
    for x in notas_brutas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        loja = LOJAS_VAREJO.get(str(x.get("_loja", "")))
        d = ma._dia(nf.get("dtaemissao"))
        if not loja or cm.get("tipopreco") not in TIPOS_VAREJO or not d or not (ini <= d <= fim):
            continue
        if vendedor_do_atacado(cm.get("nomevendedor"), cm.get("idvendedor")) != so_atacado:   # equipe do Atacado: fora do Varejo
            continue
        tipo = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
        if tipo == "outra":
            continue
        prods = nf.get("Produtos") or []
        tot = sum(float(p.get("valortotalitem") or 0) for p in prods)
        dentro = [p for p in prods if not fora_do_varejo(p.get("codigo"), p.get("descricao"), cad)]
        if prods and not dentro:
            continue
        parte = (sum(float(p.get("valortotalitem") or 0) for p in dentro) / tot) if tot else 1.0
        s = 1 if tipo == "venda" else -1
        cl = nf.get("Cliente") or {}
        out.append({"grupo": loja, "cliente": str(cl.get("idclifor") or "").strip(),
                    "nome": str(cl.get("razaosocial") or cl.get("nome") or "").strip(), "dia": d.isoformat(),
                    "nota": str(nf.get("idnotafiscal") or "").strip(), "os": str(cm.get("idorcamento") or ""),
                    "vendedor": " ".join(str(cm.get("nomevendedor") or "").split()).title(),
                    "valor": round(s * float(nf.get("valortotalnota") or 0) * parte, 2),
                    "frete": float((nf.get("Frete") or {}).get("valorfrete") or 0) * parte, "cancelada": ma.cancelada(nf),
                    "_loja": str(x.get("_loja", ""))})
    return out


MOTIVO_ATACADO = "Venda da equipe do Atacado (não conta no Varejo)"


def operadores_das_os(chaves: set, log=print) -> dict:
    """{(loja, nº da O.S.): código do operador} das O.S. (status 2) dessas lojas, desde 30 dias antes da 1ª nota. Só se houver chaves."""
    if not chaves:
        return {}
    import httpx, movere_api as ma
    from televendas_api import chave_os
    lojas_ = sorted({l for l, _ in chaves})
    try:
        with httpx.Client(timeout=120) as cli:
            tok = ma.login(cli)
            ini = date.today().replace(day=1) - timedelta(days=60)
            os_ = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", ini, date.today(), {"status": 2}, lojas_=lojas_)
    except Exception as e:
        log(f"   operador das O.S. não lido ({type(e).__name__})")
        return {}
    out = {}
    for x in os_:
        o = x.get("orcamento") or x
        k = chave_os(x.get("_loja"), o.get("idorcamento"))
        if k in chaves:
            out[k] = str((o.get("comercial") or {}).get("idoperador") or "")
    return out


def motivos_atacado_no_varejo(atac: list, operador: dict) -> dict:
    """{loja: [motivo informativo]}: venda de alguém da equipe do Atacado numa loja do Varejo (TI, 05/12/2026). Não conta no Varejo
    (conta só no Resultado Atacado); aparece aqui para a equipe saber o que houve. Se a O.S. tiver operador do televendas, mostra quem."""
    from televendas_api import chave_os
    from televendas_config import OPERADORES
    nomes = {str(o["codigo"]): o["nome"] for o in OPERADORES}
    out = {}
    for x in atac:
        if x.get("cancelada"):
            continue
        op = operador.get(chave_os(x.get("_loja"), x.get("os")), "")
        quem = nomes.get(op)
        txt = (f"{x.get('vendedor') or 'Vendedor'} é da equipe do Atacado: a venda conta só no Resultado Atacado, não no Varejo."
               + (f" A O.S. tem o operador do televendas {quem}: conta também no Televendas dela." if quem else
                  f" Operador na O.S.: código {op} (não é do televendas)." if op else " A O.S. não tem operador do televendas."))
        out.setdefault(x["grupo"], []).append({
            "motivo": MOTIVO_ATACADO, "explica": txt, "cliente": x["cliente"], "nome": x.get("nome") or "", "dia": x["dia"],
            "nota": x["nota"], "os": x["os"], "vendedor": x.get("vendedor") or "", "operador": quem or "",
            "api": round(x["valor"], 2), "bi": 0.0, "diferenca": 0.0})
    return out


def notas_das_lojas(cods: list, ini: date, fim: date) -> tuple:
    """(notas com _loja, cadastro de pneus de carro) direto da API (usado quando a rodada não leu este período)."""
    import httpx, movere_api as ma
    from resultados_varejo import cadastro_carro
    with httpx.Client(timeout=120) as cli:
        tok = ma.login(cli)
        cad = cadastro_carro(cli, tok)
        notas = []
        for cod in cods:
            for x in ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=[cod]):
                x["_loja"] = cod
                notas.append(x)
    return notas, cad


def conferir_varejo(hoje: date, notas=None, cad=None, chave: str = "", log=print, gravar_no_banco: bool = True) -> dict:
    """Varejo da API × BI "Jonathan - Faturamento Varejo" (1111480), do dia 1º até ontem, cliente × dia, por loja.
    Lojas do BI fora das 8 do Varejo (ex.: Guajará-Mirim, só revenda/caminhão/atacado) aparecem à parte, sem contar.
    Venda na API de cliente REVENDA (o BI tira esse segmento) vira o motivo "Cliente REVENDA"."""
    import httpx
    from analytics_varejo_diag import executar
    from varejo_filtros import LOJAS_VAREJO
    ini, ate = periodo(hoje)
    if notas is None or ini.month != hoje.month or ini.year != hoje.year:
        notas, cad = notas_das_lojas(list(LOJAS_VAREJO), ini, ate)
    api = notas_varejo(notas, cad, ini, ate)
    lojas = set(LOJAS_VAREJO.values())
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = bi_por_cliente_dia(cli, tt, REL_VAREJO, ini, ate, attr_grupo=A_ESTAB, log=log)
        # segmento REVENDA: o BI tira; para explicar a venda que está na API e não no BI
        revenda = set()
        try:
            rep = cv._gd_json(cli, tt, f"{MD()}/obj/{REL_VAREJO}")["report"]
            base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
            dias = [u for u in (cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((ate - ini).days + 1)) if u]
            r = executar(cli, tt, base, [_df(cli, tt, f"{MD()}/obj/{A_COD_CLIENTE}"), _df_dia(cli, tt), _df(cli, tt, f"{MD()}/obj/{A_SEGMENTO}")],
                         [f"{MD()}/obj/2160"], (f"obj/{A_SEGMENTO}]",),
                         (f"[{MD()}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias)})",))
            if isinstance(r, list):
                revenda = {(str(l[0]).strip(), _iso(l[1])) for l in r[1:] if len(l) >= 3 and "REVENDA" in _norm(l[2])}
        except Exception as e:
            log(f"   segmento REVENDA não lido ({type(e).__name__})")
    fora = {}
    for x in bi:
        if x["grupo"] not in lojas:
            fora[x["grupo"]] = fora.get(x["grupo"], 0.0) + x["valor"]
    bi = [x for x in bi if x["grupo"] in lojas]
    conf = comparar(api, bi)
    for v in conf.values():
        for m in v["motivos"]:
            if m["motivo"] == "Venda no Movere que não foi para o BI" and (m["cliente"], m["dia"]) in revenda:
                m["motivo"] = "Cliente REVENDA"
                m["explica"] = "O cliente é do segmento REVENDA: o relatório do Jonathan tira; a API conta como varejo (tipo de preço varejo)."
    vend = {}
    for x in api:
        vend.setdefault((x["cliente"], x["dia"]), x.get("vendedor") or "")
    for v in conf.values():
        for m in v["motivos"]:
            if vend.get((m["cliente"], m["dia"])):
                m["vendedor"] = vend[(m["cliente"], m["dia"])]
    for loja in lojas:
        conf.setdefault(loja, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})
    # Vendas da equipe do Atacado nas lojas do Varejo: não contam (API e BI sem elas), só o motivo informativo, com o operador da O.S.
    atac = notas_varejo(notas, cad, ini, ate, so_atacado=True)
    if atac:
        from televendas_api import chave_os
        ops = operadores_das_os({chave_os(x["_loja"], x["os"]) for x in atac if x.get("os")}, log)
        for loja, ms in motivos_atacado_no_varejo(atac, ops).items():
            conf.setdefault(loja, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})["motivos"] += ms
    for loja, val in fora.items():
        if abs(val) >= 0.05:
            conf[f"{loja} (fora do Varejo)"] = {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": [{
                "motivo": "Loja fora do Varejo", "explica": f"O BI tem R$ {val:,.2f} desta loja no período; ela não conta no Varejo (só revenda, caminhão e atacado).",
                "cliente": "", "nome": "", "dia": "", "nota": "", "os": "", "api": 0.0, "bi": round(val, 2), "diferenca": 0.0}]}
    log(f"🔎 Varejo × BI de {ini:%d/%m} a {ate:%d/%m}: API {len(api)} notas · BI {len(bi)} linhas · lojas fora do varejo no BI: {len(fora)}")
    for g, v in sorted(conf.items()):
        pct = (v["api"] / v["bi"] - 1) * 100 if v["bi"] else 0
        cont = {}
        for m in v["motivos"]:
            cont[m["motivo"]] = cont.get(m["motivo"], 0) + 1
        log(f"   {g:22} {pct:+.2f}% · " + (", ".join(f"{k}: {n}" for k, n in cont.items()) or "tudo bate"))
    if gravar_no_banco and chave:
        with httpx.Client(timeout=60) as cli:
            gravar(cli, chave, "varejo", ini, ate, conf)
        log("✅ Conferência do Varejo gravada (conferencia_bi).")
    return conf


# ── Atacado ───────────────────────────────────────────────────────────────────
REL_ATACADO = 1186672       # "Faturamento LOJAS" do painel do Kleber (1186670): faturamento por vendedor, todas as lojas
A_VENDEDOR = 1669
TIPOS_PRECO = {1: "VAREJO", 11: "VAREJO", 2: "SUPERMERCADO", 3: "LICITAÇÃO", 4: "ATACADO", 5: "FROTA", 6: "FROTISTA",
               12: "FROTISTA", 7: "INTERNO", 8: "B2 FLEET", 13: "PROJETO SISTEMA"}


def notas_atacado(notas_brutas: list, ini: date, fim: date) -> list:
    """Notas da equipe do Atacado (TODOS os tipos de preço, TI 29/11/2026), com o tipo de preço de cada uma.
    Grupo = nome curto do vendedor (EQUIPE_ATACADO). Canceladas entram marcadas."""
    import movere_api as ma
    from resultados_atacado import apelido
    api = []
    for x in notas_brutas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        nome = apelido(cm.get("nomevendedor") or "")
        d = ma._dia(nf.get("dtaemissao"))
        if not nome or not d or not (ini <= d <= fim):
            continue
        tipo = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
        if tipo == "outra":
            continue
        cl = nf.get("Cliente") or {}
        s = 1 if tipo == "venda" else -1
        api.append({"grupo": nome, "cliente": str(cl.get("idclifor") or "").strip(),
                    "nome": str(cl.get("razaosocial") or cl.get("nome") or "").strip(),
                    "dia": d.isoformat(), "nota": str(nf.get("idnotafiscal") or "").strip(), "os": str(cm.get("idorcamento") or ""),
                    "valor": s * float(nf.get("valortotalnota") or 0), "frete": float((nf.get("Frete") or {}).get("valorfrete") or 0),
                    "cancelada": ma.cancelada(nf), "tipopreco": cm.get("tipopreco"), "terceiros": bool(nf.get(TERCEIROS))})
    return api


def motivos_outro_tipo(api: list) -> dict:
    """{vendedor: [motivo informativo]} das vendas (não canceladas) com tipo de preço diferente de 4 ATACADO: contam no
    Atacado e no BI (diferença 0), só ficam marcadas para a equipe ver e corrigir no Movere se for o caso."""
    from resultados_atacado import TIPO_ATACADO
    out = {}
    for x in api:
        if x.get("cancelada") or x.get("tipopreco") == TIPO_ATACADO:
            continue
        nome_t = TIPOS_PRECO.get(x.get("tipopreco"), f"código {x.get('tipopreco')}")
        out.setdefault(x["grupo"], []).append({
            "motivo": "Outro tipo de preço (conta)", "cliente": x["cliente"], "nome": x["nome"], "dia": x["dia"], "nota": x["nota"],
            "os": x["os"], "api": round(x["valor"], 2), "bi": round(x["valor"], 2), "diferenca": 0.0,
            "explica": f"Venda lançada com o tipo de preço {nome_t} (o do Atacado é o 4 ATACADO). Conta no Resultado Atacado porque é da "
                       "equipe; se o tipo estiver errado, corrigir no Movere."})
    return out


def _filtro_equipe_atacado(cli, tt, log=print) -> tuple:
    """Filtro do BI com os vendedores da equipe do Atacado (sem ele o BI devolve os clientes de todos os vendedores)."""
    from resultados_atacado import apelido, EQUIPE_ATACADO
    dfv = _df(cli, tt, f"{MD()}/obj/{A_VENDEDOR}")
    els = set()
    for completo in EQUIPE_ATACADO:
        j = cv._gd_json(cli, tt, f"{dfv}/elements?filter={completo.split()[0]}")
        els |= {e["uri"] for e in (j.get("attributeElements") or {}).get("elements") or [] if apelido(e.get("title", ""))}
    log(f"   BI: filtro com {len(els)} vendedor(es) da equipe")
    return (f"[{MD()}/obj/{A_VENDEDOR}] IN ({', '.join('[' + u + ']' for u in sorted(els))})",) if els else ()


def bi_atacado(ini: date, fim: date, log=print) -> list:
    """Linhas do BI do Atacado (Faturamento LOJAS do Kleber), só a equipe: [{cliente, dia, nota, grupo (nome curto), valor}]."""
    import httpx
    from resultados_atacado import apelido
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = bi_por_cliente_dia(cli, tt, REL_ATACADO, ini, fim, attr_grupo=A_VENDEDOR, log=log,
                                filtros=_filtro_equipe_atacado(cli, tt, log))
    for x in bi:
        x["grupo_bi"] = x["grupo"]
        x["grupo"] = apelido(x["grupo"]) or ""
    return [x for x in bi if x["grupo"]]


TERCEIROS = "_devolucao_do_cliente"


def devolucoes_do_cliente(notas_brutas: list, bi: list) -> list:
    """Devoluções que o CLIENTE emitiu (nota de entrada de terceiros: cliente empresa devolve com a nota DELE, ex.: 7480 e 10040 em
    JI-PARANA, nov/2026). A API do Movere só tem as notas que a Fox emite (NotasFiscaisEmitidas; não há rota de notas de entrada),
    então elas só existem no BI. Devolve notas no formato da API (DEVOLUÇÃO DE VENDA, valor positivo, marcadas com TERCEIROS) para
    somar às notas da API: assim o painel desconta a devolução igual ao BI e à rotina 553.
    Entra só a linha NEGATIVA do BI cuja nota não é uma nota da API deste cliente e sem devolução da API igual no mesmo dia."""
    import movere_api as ma
    api_notas, api_devs = set(), set()
    for x in notas_brutas:
        nf = x.get("NF") or x
        c = str((nf.get("Cliente") or {}).get("idclifor") or "").strip()
        api_notas.add((c, str(nf.get("idnotafiscal") or "").strip()))
        if ma.tipo_nota(nf) == "devolucao":
            api_devs.add((c, str(ma._dia(nf.get("dtaemissao"))), round(float(nf.get("valortotalnota") or 0), 2)))
    junta = {}
    for x in bi:
        if x["valor"] >= 0 or not x.get("nota") or (x["cliente"], x["nota"]) in api_notas:
            continue
        k = (x["cliente"], x["dia"], x["nota"], x.get("grupo_bi") or x["grupo"])
        junta[k] = junta.get(k, 0.0) + x["valor"]
    out = []
    for (c, dia, nota, vend), v in sorted(junta.items()):
        v = round(-v, 2)
        if v <= 0 or (c, dia, v) in api_devs:
            continue
        out.append({"NF": {TERCEIROS: True, "idnotafiscal": nota, "dtaemissao": f"{dia}T00:00:00", "descricaoentradaesaida": "DEVOLUÇÃO DE VENDA",
                           "valortotalnota": v, "Cliente": {"idclifor": c}, "Comercial": {"nomevendedor": vend, "tipopreco": 4},
                           "Produtos": []}})
    return out


def motivos_devolucao_cliente(api: list) -> dict:
    """{vendedor: [motivo informativo]} das devoluções emitidas pelo cliente (vieram do BI e já estão descontadas no painel)."""
    out = {}
    for x in api:
        if x.get("terceiros"):
            out.setdefault(x["grupo"], []).append({
                "motivo": "Devolução emitida pelo cliente (desconta)", "cliente": x["cliente"], "nome": x.get("nome") or "", "dia": x["dia"],
                "nota": x["nota"], "os": "", "api": x["valor"], "bi": x["valor"], "diferenca": 0.0,
                "explica": f"O cliente devolveu com a nota dele ({x['nota']}). A API do Movere não traz notas de entrada; o painel pega "
                           f"esta devolução do BI e desconta de quem vendeu, igual ao BI e à rotina 553."})
    return out


def conferir_atacado(hoje: date, notas=None, chave: str = "", log=print, gravar_no_banco: bool = True) -> dict:
    """Atacado da API (equipe, todos os tipos de preço) × BI "Faturamento LOJAS" do painel do Kleber (por vendedor, todas as
    lojas, inclusive Guajará-Mirim), do dia 1º até ontem, cliente × dia. As vendas com tipo de preço que não é 4 ATACADO contam
    nos dois e aparecem como motivo informativo "Outro tipo de preço (conta)"."""
    import httpx
    from resultados_atacado import apelido, EQUIPE_ATACADO
    ini, ate = periodo(hoje)
    if notas is None:
        import movere_api as ma
        with httpx.Client(timeout=120) as c:
            notas = ma.buscar_paralelo(c, ma.login(c), "/api/NotasFiscaisEmitidas", ini, ate)
    bi = bi_atacado(ini, ate, log)
    if not any((x.get("NF") or x).get(TERCEIROS) for x in notas):   # a rodada não trouxe as devoluções do cliente: põe agora
        notas = list(notas) + devolucoes_do_cliente(notas, bi)
    api = notas_atacado(notas, ini, ate)
    conf = comparar(api, bi)
    for nome in set(EQUIPE_ATACADO.values()):
        conf.setdefault(nome, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})
    for nome, ms in motivos_outro_tipo(api).items():   # informativo, depois dos motivos de verdade
        conf.setdefault(nome, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})["motivos"] += ms
    for nome, ms in motivos_devolucao_cliente(api).items():
        conf.setdefault(nome, {"api": 0.0, "bi": 0.0, "diferenca": 0.0, "motivos": []})["motivos"] += ms
    log(f"🔎 Atacado × BI (Kleber) de {ini:%d/%m} a {ate:%d/%m}: API {len(api)} notas · BI {len(bi)} linhas")
    for g, v in sorted(conf.items()):
        pct = (v["api"] / v["bi"] - 1) * 100 if v["bi"] else 0
        cont = {}
        for m in v["motivos"]:
            cont[m["motivo"]] = cont.get(m["motivo"], 0) + 1
        log(f"   {g:14} API R$ {v['api']:>12,.2f} · BI R$ {v['bi']:>12,.2f} · {pct:+.2f}% · " +
            (", ".join(f"{k}: {n}" for k, n in cont.items()) or "tudo bate"))
    if gravar_no_banco and chave:
        with httpx.Client(timeout=60) as cli:
            gravar(cli, chave, "atacado", ini, ate, conf)
        log("✅ Conferência do Atacado gravada (conferencia_bi).")
    return conf
