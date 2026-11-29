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


def _attrs_do_dash(cli, tt, dash_id) -> list:
    """Atributos dos filtros de lista do painel (ex.: a operadora), na ordem."""
    pd = cv._gd_json(cli, tt, f"{MD()}/obj/{dash_id}")["projectDashboard"]
    out = []
    for f in pd["content"].get("filters") or []:
        c = f.get("filterItemContent") or {}
        els = (c.get("default") or {}).get("elements") or []
        if c.get("type") == "list" and els:
            out.append(els[0].split("/elements")[0])
    return out


def bi_por_cliente_dia(cli, tt, rel_id: int, dash_id, ini: date, fim: date, grupos=None, log=print) -> list:
    """Linhas do BI: [{cliente, dia, nota, grupo, valor}] usando o relatório (e os filtros do painel) do BI, quebrado por
    cliente × dia × nota + os atributos dos filtros do painel. grupos = nomes esperados (ex.: as operadoras): a coluna
    cujos valores batem com eles vira o "grupo"."""
    from analytics_varejo_diag import executar
    rep = cv._gd_json(cli, tt, f"{MD()}/obj/{rel_id}")["report"]
    base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    metricas = [m["uri"] for m in (base.get("grid") or {}).get("metrics") or [] if m.get("uri")]
    if not metricas:
        raise RuntimeError(f"relatório {rel_id} sem métrica")
    extras = [f["expression"] for f in (cv._filtros_dash(cli, tt, dash_id) if dash_id else [])]
    dias = [cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((fim - ini).days + 1)]
    dias = [u for u in dias if u]
    if not dias:
        return []
    extras.append(f"[{MD()}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias)})")
    fixos = [_df(cli, tt, f"{MD()}/obj/{A_COD_CLIENTE}"), _df(cli, tt, f"{MD()}/obj/{cv.ATTR_DIA}")]
    do_dash = [_df(cli, tt, a) for a in (_attrs_do_dash(cli, tt, dash_id) if dash_id else [])]
    nota = [_df(cli, tt, f"{MD()}/obj/{A_NOTA}")]
    r = executar(cli, tt, base, fixos + do_dash + nota, metricas[:1], (), tuple(extras))
    if not isinstance(r, list):   # sem a nota fiscal, se o BI recusar
        log(f"   BI recusou com a nota ({r}); tentando sem a nota")
        nota = []
        r = executar(cli, tt, base, fixos + do_dash, metricas[:1], (), tuple(extras))
    if not isinstance(r, list):
        raise RuntimeError(f"BI recusou a conferência: {r}")
    n = len(fixos) + len(do_dash) + len(nota)
    linhas = [l for l in r[1:] if len(l) > n]
    # qual coluna do painel é o "grupo" (a que mais bate com os nomes esperados)
    col = None
    if grupos and do_dash:
        esperados = {_norm(g).split(" ")[0] for g in grupos}
        placar = [sum(1 for l in linhas if _norm(l[2 + i]).split(" ")[0] in esperados) for i in range(len(do_dash))]
        if max(placar) > 0:
            col = 2 + placar.index(max(placar))
    out = []
    for l in linhas:
        out.append({"cliente": str(l[0]).strip(), "dia": _iso(l[1]), "nota": str(l[n - 1]).strip() if nota else "",
                    "grupo": str(l[col]).strip() if col is not None else "", "valor": cv.numero_br(l[n])})
    log(f"   BI: {len(out)} linhas (cliente × dia × nota) · coluna da operadora: {'achada' if col is not None else 'não achada'}")
    return out


def notas_para_conferir(notas_brutas: list, os_op: dict, nomes: dict, ini: date, fim: date) -> list:
    """Notas da API (venda +, devolução −) das O.S. de cada grupo, INCLUSIVE as canceladas (marcadas), de ini a fim.
    os_op = {nº O.S.: código}; nomes = {código: nome do grupo}."""
    import movere_api as ma
    out = []
    for x in notas_brutas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        cod = os_op.get(str(cm.get("idorcamento") or ""))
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
        if not c["api"]:
            m, e = "No BI e não na API", "O BI conta esta venda e o Movere não tem nota de venda para este cliente neste dia (cancelada, de outra loja/operador ou trocada)."
        elif not validas and canceladas and b:
            m, e = "Cancelada no Movere e ainda no BI", "A nota foi cancelada no Movere; o BI ainda conta (ele atualiza de madrugada)."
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
    """Compara o televendas da API (notas → O.S. → operador) com o BI (relatório 742591 + filtros do painel 744813),
    do dia 1º até ontem, cliente × dia. Grava em conferencia_bi (sistema 'televendas', grupo = operador).
    O registro público só recebe contagens e totais por operador."""
    import httpx
    from televendas_api import operador_das_os
    ini, ate = periodo(hoje)
    nomes = {o["codigo"]: o["nome"] for o in operadores}
    os_op = operador_das_os(os_lista, set(nomes))
    api = notas_para_conferir(notas_brutas, os_op, nomes, ini, ate)
    por_primeiro = {_norm(n).split(" ")[0]: n for n in nomes.values()}
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = bi_por_cliente_dia(cli, tt, cv.REL_VENDAS, cv.DASH_VENDAS, ini, ate, grupos=list(nomes.values()), log=log)
    for x in bi:   # nome do BI → nome do painel (pelo primeiro nome); quem não é do painel fica "Outros no BI"
        x["grupo"] = por_primeiro.get(_norm(x["grupo"]).split(" ")[0], "Outros no BI") if x["grupo"] else ""
    conf = comparar(api, bi, grupo_do_bi=lambda l: l.get("grupo") or "Sem operador no BI")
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
