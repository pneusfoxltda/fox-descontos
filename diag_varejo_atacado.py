"""Diagnóstico (só leitura, TI 04/12/2026): vendas da equipe do Atacado que caem no Varejo pela API.
Mostra só nomes de funcionários, lojas, nº de nota, dias e valores (nada de cliente: o registro é público)."""
import os
from datetime import date, timedelta
import httpx
import movere_api as ma
import conferir_vendas_movere as cv
import conferencia_bi as cb
from resultados_atacado import da_equipe, apelido
from resultados_varejo import cadastro_carro
from varejo_filtros import LOJAS_VAREJO, TIPOS_VAREJO

INI, FIM = date(2026, 11, 1), date(2026, 12, 3)
with httpx.Client(timeout=180) as cli:
    tok = ma.login(cli)
    cad = cadastro_carro(cli, tok)
    notas = []
    for cod in LOJAS_VAREJO:
        for x in ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", INI, FIM, lojas_=[cod]):
            x["_loja"] = cod
            notas.append(x)
print(f"notas lidas: {len(notas)}")

# 1) Todos os vendedores que venderam no Varejo (tipo 1/11, 8 lojas), com o total; marca quem é do Atacado
api = cb.notas_varejo(notas, cad, INI, FIM)          # já é a regra do Varejo (main: ainda SEM o filtro novo)
porv = {}
for x in api:
    if x["cancelada"]:
        continue
    k = (x["grupo"], x["vendedor"])
    r = porv.setdefault(k, [0, 0.0]); r[0] += 1; r[1] += x["valor"]
print("\n== Vendedores da EQUIPE DO ATACADO no Varejo (nov + dez até 03/12) ==")
equipe = [x for x in api if not x["cancelada"] and da_equipe(x["vendedor"])]
for x in sorted(equipe, key=lambda x: x["dia"]):
    print(f"ATAC {x['dia']} · {x['grupo']} · {apelido(x['vendedor'])} · nota {x['nota']} · O.S. {x['os']} · R$ {x['valor']:.2f}")
for mes in ("2026-11", "2026-12"):
    s = [x for x in equipe if x["dia"].startswith(mes)]
    print(f"TOTAL {mes}: {len(s)} notas · R$ {sum(x['valor'] for x in s):.2f}")

# 2) Códigos de vendedor (idvendedor) da equipe do Atacado em TODAS as notas lidas
cods = {}
for x in notas:
    cm = (x.get("NF") or x).get("Comercial") or {}
    if da_equipe(cm.get("nomevendedor")):
        cods.setdefault(apelido(cm.get("nomevendedor")), set()).add(str(cm.get("idvendedor")))
print("\ncódigos dos vendedores do Atacado nas notas:", {k: sorted(v) for k, v in cods.items()})

# 3) Lista de todos os vendedores do Varejo por loja (para achar outros "de fora")
print("\n== Vendedores no Varejo por loja (nov + dez) ==")
for (loja, v), (n, val) in sorted(porv.items()):
    print(f"VEND {loja} · {v} · {n} notas · R$ {val:.2f}{'  <-- ATACADO' if da_equipe(v) else ''}")

# 4) O BI oficial do Varejo (1111480) tem essas vendas? (cliente × dia na mesma loja)
for ini, ate in ((date(2026, 11, 1), date(2026, 11, 30)), (date(2026, 12, 1), date(2026, 12, 3))):
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = cb.bi_por_cliente_dia(cli, tt, cb.REL_VAREJO, ini, ate, attr_grupo=cb.A_ESTAB)
    chaves = {(b["grupo"], b["cliente"], b["dia"]) for b in bi}
    for x in equipe:
        if ini.isoformat() <= x["dia"] <= ate.isoformat():
            print(f"BI {x['dia']} · {x['grupo']} · {apelido(x['vendedor'])} · nota {x['nota']} · "
                  f"{'ESTÁ no BI do Varejo' if (x['grupo'], x['cliente'], x['dia']) in chaves else 'NÃO está no BI do Varejo'}")
