"""Diagnóstico (só leitura): os relatórios do painel do Kleber (Analytics 1186670) para conferir o Atacado.
Registro público: títulos, atributos, filtros e totais por vendedor da equipe do Atacado (funcionários), nada de cliente."""
import os, re
from datetime import date
import httpx
import conferir_vendas_movere as cv
from analytics_varejo_diag import executar

MD = f"/gdc/md/{cv.PID}"
DASH = 1186670
EQUIPE = ("RAFAELA", "NIORRANA", "CAMILA", "ALYSSANDRA", "NAYZA", "KLEBER")
with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    q = lambda u: cv._gd_json(cli, tt, u)
    tit = lambda u: next(iter(q(u).values()))["meta"]["title"]
    pd = q(f"{MD}/obj/{DASH}")["projectDashboard"]
    print("Painel:", pd["meta"]["title"])
    for f in pd["content"].get("filters") or []:
        c = f.get("filterItemContent") or {}
        els = (c.get("default") or {}).get("elements") or []
        print("  filtro do painel:", c.get("type"), (c.get("obj") or "").split("/")[-1], "elementos:", len(els))
    rels = []
    for tab in pd["content"].get("tabs") or []:
        print(" aba:", tab.get("title"))
        for it in tab.get("items") or []:
            r = (it.get("reportItem") or {}).get("obj")
            if r and r not in rels:
                rels.append(r)
    dias = [cv.elemento_dia(cli, tt, date(2026, 11, d)) for d in range(1, 29)]
    fdia = f"[{MD}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias if u)})"
    vend = q(f"{MD}/obj/1669")["attribute"]["content"]["displayForms"][0]["meta"]["uri"]
    for r in rels:
        rep = q(r)["report"]
        base = q(rep["content"]["definitions"][-1])["reportDefinition"]["content"]
        g = base.get("grid") or {}
        print(f"\n📄 relatório {r.split('/')[-1]}: {rep['meta']['title']}")
        for x in g.get("rows") or []:
            u = (x.get("attribute") or {}).get("uri") if isinstance(x, dict) else None
            if u: print("   linha:", u.split("/")[-1], tit(u))
        for m in g.get("metrics") or []:
            print("   métrica:", m["uri"].split("/")[-1], tit(m["uri"]))
        for f in base.get("filters") or []:
            e = f.get("expression", "")
            ats = sorted(set(re.findall(r"obj/(\d+)\]", e)))
            print("   filtro:", e[:12], [f"{a} {tit(f'{MD}/obj/{a}')}" for a in ats[:3]], "elementos:", e.count("elements"))
        mets = [m["uri"] for m in g.get("metrics") or []][:1]
        if mets:
            res = executar(cli, tt, base, [vend], mets, (), (fdia,))
            if isinstance(res, list):
                print("   total 01–28/11 por vendedor da equipe:", [l for l in res[1:] if any(n in str(l[0]).upper() for n in EQUIPE)])
                print("   vendedores no relatório:", len(res) - 1)
            else:
                print("   erro:", res)
