"""Diagnóstico da conferência do Televendas com o BI (só leitura). Registro público: só títulos e totais por operador
(nomes de funcionários do televendas), nada de cliente."""
import os, re
from datetime import date
import httpx
import conferir_vendas_movere as cv
from analytics_varejo_diag import executar

MD = f"/gdc/md/{cv.PID}"
OPS = ("GRAZIELE", "KESSYA", "SABRINA", "ANA CLARA")
with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    q = lambda u: cv._gd_json(cli, tt, u)
    for a in (4043, 1633, 1583):
        print(f"atributo {a}:", q(f"{MD}/obj/{a}")["attribute"]["meta"]["title"])
    at = q(f"{MD}/query/attributes")["query"]["entries"]
    cand = [(e["title"], e["link"].split("/")[-1]) for e in at if re.search(r"operador|telemark|televend|atendente|usu[aá]rio", e["title"], re.I)]
    print("candidatos:", cand)
    rep = q(f"{MD}/obj/{cv.REL_VENDAS}")["report"]
    base = q(rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    dias = [cv.elemento_dia(cli, tt, date(2026, 11, d)) for d in range(1, 29)]
    fdia = f"[{MD}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias if u)})"
    for t, i in cand:
        dfu = q(f"{MD}/obj/{i}")["attribute"]["content"]["displayForms"][0]["meta"]["uri"]
        for nome, tirar in (("com filtros do relatório", ()), ("sem filtros do relatório", ("obj/",))):
            r = executar(cli, tt, base, [dfu], [f"{MD}/obj/2160"], tirar, (fdia,))
            if not isinstance(r, list):
                print(f"  {t} ({i}) {nome}: {r}"); continue
            ops = [l for l in r[1:] if any(o in str(l[0]).upper() for o in OPS)]
            print(f"  {t} ({i}) {nome}: {len(r) - 1} valores · do televendas: {ops}")
