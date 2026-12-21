"""Diag 97 (só leitura): o que o "Faturamento LOJAS" (1186672) do painel do Kleber traz, de 01 a 19/12/2026. Só totais por coluna de agrupamento."""
import os, httpx
from collections import defaultdict
from datetime import date
import conferir_vendas_movere as cv, ligacoes_lojas as ll, inteligencia_mercado as im
with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    rep = cv._gd_json(cli, tt, f"{cv._md()}/obj/1186672")["report"]
    c = cv._gd_json(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    print("título:", rep["meta"]["title"])
    print("grade:", {k: c["grid"].get(k) for k in ("rows", "columns")})
    print("filtros do relatório:", [f.get("expression") for f in c.get("filters") or []])
    print("filtros do painel:", cv._filtros_dash(cli, tt, 1186670))
    els = im._filtro(cli, tt, date(2026, 12, 1), date(2026, 12, 19))
    linhas = cv.relatorio(cli, tt, 1186672, 1186670, ll.filtro_dias(els))
print("cabeçalho:", linhas[0] if linhas else None, "· linhas:", len(linhas) - 1)
for r in linhas[1:60]:
    print("  ", r)
