"""Diagnóstico 5 (só leitura): campos do cliente na nota (cidade?) e filtros de cidade dos relatórios Vendas Guajará. Sem dados de cliente."""
import os, re
from datetime import date
import httpx
import movere_api as ma
import conferir_vendas_movere as cv
with httpx.Client(timeout=120) as cli:
    tok = ma.login(cli)
    ns = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", date(2026, 11, 20), date(2026, 11, 21), lojas_=["10"])
    nf = ns[0].get("NF") or ns[0]
    print("campos Cliente:", sorted((nf.get("Cliente") or {}).keys()))
    print("campos NF:", sorted(nf.keys()))
    c = nf.get("Cliente") or {}
    for k in c:
        if re.search(r"cid|munic|uf|ender|bairro", k, re.I):
            print("  ", k, "=", (str(c[k])[:3] + "…") if "ender" in k.lower() else c[k])
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    md = f"/gdc/md/{cv.PID}"
    pd = cv._gd_json(cli, tt, f"{md}/obj/1186670")["projectDashboard"]
    rels = [it["reportItem"]["obj"] for tab in pd["content"]["tabs"] for it in tab["items"] if it.get("reportItem")]
    dfc = cv._gd_json(cli, tt, f"{md}/obj/1527")["attribute"]["content"]["displayForms"][0]["meta"]["uri"]
    dfe = cv._gd_json(cli, tt, f"{md}/obj/1583")["attribute"]["content"]["displayForms"][0]["meta"]["uri"]
    for r in rels:
        rep = cv._gd_json(cli, tt, r)["report"]
        base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
        out = [rep["meta"]["title"]]
        for f in base.get("filters") or []:
            e = f.get("expression", "")
            for attr, df in (("1527", dfc), ("1583", dfe)):
                ids = re.findall(rf"obj/{attr}/elements\?id=(\d+)", e)
                if ids:
                    nomes = []
                    for x in ids:
                        j = cv._gd_json(cli, tt, f"{df}/elements?id={x}")
                        nomes += [el["title"] for el in (j.get("attributeElements") or {}).get("elements") or []]
                    out.append(("NÃO " if e.strip().upper().startswith("NOT") else "") + {"1527": "cidades", "1583": "estab"}[attr] + ": " + ", ".join(nomes))
        print(" | ".join(out))
