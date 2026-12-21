"""Diag 100: filtro NOT do Faturamento LOJAS (qual segmento), campos do Cliente na nota e nomes dos estabelecimentos. Só nomes de campos."""
import os, re, httpx
from datetime import date
import conferir_vendas_movere as cv, movere_api as ma
md = f"/gdc/md/{cv.PID}"
with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    rep = cv._gd_json(cli, tt, f"{md}/obj/1186672")["report"]
    base = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    for f in base.get("filters") or []:
        e = f.get("expression", "")
        print("FILTRO", e)
        for a, i in re.findall(r"obj/(\d+)/elements\?id=(\d+)", e):
            att = cv._gd_json(cli, tt, f"{md}/obj/{a}")["attribute"]
            df = att["content"]["displayForms"][0]["meta"]["uri"]
            j = cv._gd_json(cli, tt, f"{df}/elements?id={i}")
            print("  ", att["meta"]["title"], i, [x["title"] for x in j["attributeElements"]["elements"]])
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos")):
        print("ESTAB", x.get("codigoEstabelecimento"), x.get("nome"), x.get("cidade"))
    l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": 1, "emissaoInicial": "2026-12-21", "emissaoFinal": "2026-12-21", "pagina": 1}))
    nf = (l[0].get("NF") or l[0])
    print("NF", sorted(nf.keys()))
    print("CLIENTE", sorted((nf.get("Cliente") or {}).keys()))
    seg = {}
    for y in l:
        c = (y.get("NF") or y).get("Cliente") or {}
        for k in c:
            if "seg" in k.lower() or "ramo" in k.lower() or "tipo" in k.lower():
                seg.setdefault(k, set()).add(str(c[k])[:30])
    print("SEG", {k: sorted(v)[:15] for k, v in seg.items()})
