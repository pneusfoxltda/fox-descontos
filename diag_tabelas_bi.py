"""Diagnóstico (só leitura, TI 05/12/2026): as vendas das tabelas 17 FROTAS LEVE, 14 FROTAS TICKET LOG e 10 RECAPAGEM
DIFERENCIADA estão no BI do Jonathan ("Jonathan - Faturamento Varejo", 1111480)?
Quebra o BI (com os filtros dele) por loja × tabela de preço e por tabela × vendedor, em nov/2026 e 01 a 04/12.
Também mostra os filtros do relatório e o BI SEM o filtro de tabela (para ver se alguma tabela fica de fora).
Só lojas, tabelas, nomes de funcionários e valores (nada de cliente: o registro é público)."""
import os, re
from datetime import date, timedelta
import httpx
import conferir_vendas_movere as cv
from analytics_varejo_diag import executar, q, df, MD, REL, A_ESTAB, A_TABELA

PERIODOS = [(date(2026, 11, 1), date(2026, 11, 30)), (date(2026, 12, 1), date(2026, 12, 3))]   # o BI só tem até ontem
ALVO = ("FROTAS LEVE", "FROTAS TICKET LOG", "RECAPAGEM DIFERENCIADA")


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return 0.0


def nome_elem(cli, tt, uri):
    try:
        return q(cli, tt, uri)
    except Exception as e:
        return {"erro": type(e).__name__}


with httpx.Client(timeout=180) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    rep = q(cli, tt, f"{MD}/obj/{REL}")["report"]
    base = q(cli, tt, rep["content"]["definitions"][-1])["reportDefinition"]["content"]
    metr = [m["uri"] for m in (base.get("grid") or {}).get("metrics") or [] if m.get("uri")]
    print("relatório:", rep["meta"]["title"], "· métricas:", [m.split("/")[-1] for m in metr])
    print("\n== Filtros do relatório do BI ==")
    for f in base.get("filters") or []:
        ex = f.get("expression", "")
        print("FILTRO", ex[:400])
        # nomes dos elementos citados no filtro de tabela de preço (obj/3800)
        if "obj/3800]" in ex:
            dfv = df(cli, tt, A_TABELA)
            j = cv._gd_json(cli, tt, f"{dfv}/elements")
            elems = {e["uri"]: e["title"] for e in j["attributeElements"]["elements"]}
            ids = re.findall(r"\[([^\]]*elements\?id=\d+)\]", ex)
            print("   tabelas citadas no filtro:", [elems.get(i, i) for i in ids])
            print("   todas as tabelas do BI:", sorted(elems.values()))
    at = q(cli, tt, f"{MD}/query/attributes")["query"]["entries"]
    cand = [(e["title"], e["link"]) for e in at if re.search(r"vendedor", e["title"], re.I)]
    vend = next((l for t, l in cand if re.fullmatch(r"(nome )?vendedor( 1)?", t.strip(), re.I)), None) or \
        next((l for t, l in cand if "nome" in t.lower() and "vendedor" in t.lower()), None)
    print("atributo de vendedor:", vend)
    E, T = df(cli, tt, A_ESTAB), df(cli, tt, A_TABELA)
    V = df(cli, tt, vend) if vend else None
    for ini, fim in PERIODOS:
        dias = [cv.elemento_dia(cli, tt, ini + timedelta(days=i)) for i in range((fim - ini).days + 1)]
        fdia = f"[{MD}/obj/{cv.ATTR_DIA}] IN ({', '.join('[' + u + ']' for u in dias if u)})"
        for rotulo, tirar in (("com os filtros do BI", ()), ("SEM o filtro de tabela", ("obj/3800]",))):
            r = executar(cli, tt, base, [E, T], metr[:1], tirar, (fdia,))
            print(f"\n== BI {ini:%d/%m} a {fim:%d/%m} · loja × tabela · {rotulo} ==")
            if not isinstance(r, list):
                print("   erro:", r); continue
            tot_t = {}
            for l in r[1:]:
                if len(l) < 3:
                    continue
                v = num(l[2])
                tot_t[l[1]] = tot_t.get(l[1], 0) + v
                if any(a in l[1].upper() for a in ALVO):
                    print(f"BILT {ini:%m} · {rotulo} · {l[0]} · {l[1]} · {brl(v)}")
            for t, v in sorted(tot_t.items(), key=lambda z: -z[1]):
                print(f"BIT {ini:%m} · {rotulo} · {t} · {brl(v)}")
            print(f"BITOTAL {ini:%m} · {rotulo} · {brl(sum(tot_t.values()))}")
        if V:
            r = executar(cli, tt, base, [T, V], metr[:1], (), (fdia,))
            if isinstance(r, list):
                for l in r[1:]:
                    if len(l) >= 3 and any(a in l[0].upper() for a in ALVO):
                        print(f"BIV {ini:%m} · {l[0]} · {' '.join(l[1].split()).title()} · {brl(num(l[2]))}")
            else:
                print("   vendedor: erro", r)
