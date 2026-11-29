"""Diagnóstico da conferência do Televendas com o BI (só leitura). Registro público: só títulos de colunas/filtros,
formato mascarado (dígito → 9, letra → a) e totais. Nada de cliente."""
import os, re
from datetime import date
import httpx
import conferir_vendas_movere as cv
import conferencia_bi as cb
from analytics_varejo_diag import executar

MD = f"/gdc/md/{cv.PID}"
mask = lambda s: re.sub(r"[A-Za-zÀ-ú]", "a", re.sub(r"\d", "9", str(s)))[:40]
with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    q = lambda u: cv._gd_json(cli, tt, u)
    rep = q(f"{MD}/obj/{cv.REL_VENDAS}")["report"]
    print("Relatório:", rep["meta"]["title"])
    base = q(rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    g = base.get("grid") or {}
    for r in g.get("rows") or []:
        u = (r.get("attribute") or {}).get("uri") if isinstance(r, dict) else r
        if u: print("  linha:", u.split("/")[-1], q(u).get("attributeDisplayForm", {}).get("meta", {}).get("title"))
    for m in g.get("metrics") or []:
        print("  métrica:", m["uri"].split("/")[-1], q(m["uri"])["metric"]["meta"]["title"])
    for f in base.get("filters") or []:
        print("  filtro do relatório:", re.sub(r"/gdc/md/\w+/obj/", "", f.get("expression", ""))[:200])
    pd = q(f"{MD}/obj/{cv.DASH_VENDAS}")["projectDashboard"]
    print("Painel:", pd["meta"]["title"])
    for f in pd["content"].get("filters") or []:
        c = f.get("filterItemContent") or {}
        els = (c.get("default") or {}).get("elements") or []
        attr = c.get("obj") or (els[0].split("/elements")[0] if els else "")
        print("  filtro do painel:", c.get("type"), attr.split("/")[-1], (q(attr).get("attribute") or q(attr).get("attributeDisplayForm") or {}).get("meta", {}).get("title") if attr else "", "elementos:", len(els))
    for a in (cb.A_COD_CLIENTE, cb.A_NOTA, cv.ATTR_DIA):
        at = q(f"{MD}/obj/{a}")["attribute"]
        print(f"  atributo {a}: {at['meta']['title']} · formas: {[d['meta']['title'] for d in at['content']['displayForms']]}")
    ini, fim = date(2026, 11, 1), date(2026, 11, 28)
    dias = [cv.elemento_dia(cli, tt, date(2026, 11, d)) for d in range(1, 29)]
    fdia = f"[{MD}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias if u)})"
    dash = [f["expression"] for f in cv._filtros_dash(cli, tt, cv.DASH_VENDAS)]
    print("filtros do painel usados:", len(dash))
    mets = [m["uri"] for m in g.get("metrics") or []][:1]
    for nome, extra in (("sem filtro do painel", (fdia,)), ("com filtro do painel", tuple(dash) + (fdia,))):
        r = executar(cli, tt, base, [], mets, (), extra)
        print(f"TOTAL {nome}:", r[-1] if isinstance(r, list) and r else r)
    linhas = [cb._df(cli, tt, f"{MD}/obj/{cb.A_COD_CLIENTE}"), cb._df(cli, tt, f"{MD}/obj/{cv.ATTR_DIA}")]
    r = executar(cli, tt, base, linhas, mets, (), tuple(dash) + (fdia,))
    if isinstance(r, list):
        print("cabeçalho:", r[0]); [print("  formato:", [mask(c) for c in l]) for l in r[1:4]]
