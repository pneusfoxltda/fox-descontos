"""Diagnóstico (só leitura, TI 05/12/2026): as vendas das tabelas de preço 17 FROTAS LEVE, 14 FROTAS TICKET LOG e
10 RECAPAGEM DIFERENCIADA estão contando no Resultado Varejo de hoje (API, tipo de preço 1/11)?
  A) 553 com cada tabela sozinha (8 lojas do Varejo, famílias do Varejo): total por loja e por vendedor.
  B) API: notas das 8 lojas por TIPO DE PREÇO; as que ficam fora do Varejo (tipo ≠ 1/11) por vendedor.
  C) BI do Varejo (1111480): as notas que a API deixa fora estão no BI?
Só nomes de funcionários, lojas, totais e contagens (o registro é público: nada de cliente)."""
import asyncio
import os
from datetime import date
import httpx
import movere_api as ma
import conferir_vendas_movere as cv
import conferencia_bi as cb
from varejo_filtros import LOJAS_VAREJO, TIPOS_VAREJO, FAMILIAS_VAREJO, vendedor_do_atacado

TABELAS = ["FROTAS LEVE", "FROTAS TICKET LOG", "RECAPAGEM DIFERENCIADA"]
PERIODOS = [(date(2026, 11, 1), date(2026, 11, 30)), (date(2026, 12, 1), date(2026, 12, 4))]
NOMES_T = cb.TIPOS_PRECO


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


async def parte_553():
    from playwright.async_api import async_playwright
    from sync_televendas import login
    from varejo_teste import gerar
    os.environ["FRETE"] = "1"
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True)
        page = await (await b.new_context(locale="pt-BR", timezone_id="America/Sao_Paulo",
                                          viewport={"width": 1400, "height": 2400})).new_page()
        await login(page)
        for tab in TABELAS:
            for ini, fim in PERIODOS:
                print(f"\n▶ 553 · tabela {tab} · {ini:%d/%m} a {fim:%d/%m}")
                r = None
                for t in (1, 2):
                    try:
                        r = await gerar(page, ini.strftime("%d/%m/%Y"), fim.strftime("%d/%m/%Y"), [tab], FAMILIAS_VAREJO,
                                        list(LOJAS_VAREJO.values()), espera_max=120)
                        if "erro" not in r:
                            break
                    except Exception as e:
                        r = {"erro": type(e).__name__}
                    await page.wait_for_timeout(15000)
                if not r or "erro" in r:
                    print(f"   T553 {tab} {ini:%m}: sem relatório ({(r or {}).get('erro')}) · {(r or {}).get('filtros')}")
                    continue
                t = r.get("totais") or {}
                print(f"   T553 {tab} {ini:%m} · TOTAL {brl(float(t.get('Valor Venda Líquida (Venda - Devolução)') or 0))} · "
                      f"vendas {t.get('Quantidade Clientes Atendidos')} · filtros {r.get('filtros')}")
                for e in r.get("estabelecimentos") or []:
                    print(f"   L553 {tab} {ini:%m} · {e.get('nome')} · {brl(float(e.get('venda') or 0))} · {e.get('vendas')} vendas")
                for v in r.get("vendedores") or []:
                    print(f"   V553 {tab} {ini:%m} · {' '.join(str(v.get('nome')).split()).title()} · "
                          f"{brl(float(v.get('venda') or 0))} · {v.get('vendas')} vendas")
        await b.close()


def parte_api():
    ini, fim = PERIODOS[0][0], PERIODOS[-1][1]
    with httpx.Client(timeout=180) as cli:
        tok = ma.login(cli)
        notas = []
        for cod in LOJAS_VAREJO:
            for x in ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=[cod]):
                x["_loja"] = cod
                notas.append(x)
    print(f"\nnotas lidas na API (8 lojas, 01/11 a 04/12): {len(notas)}")
    linhas = []
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        d = ma._dia(nf.get("dtaemissao"))
        if not d or ma.cancelada(nf):
            continue
        tipo = ma.tipo_nota({k: v for k, v in nf.items() if k not in ("Cancelamento", "NFe")})
        if tipo == "outra":
            continue
        cl = nf.get("Cliente") or {}
        linhas.append({"loja": LOJAS_VAREJO[str(x["_loja"])], "mes": d.strftime("%m"), "dia": d.isoformat(),
                       "tp": cm.get("tipopreco"), "vend": " ".join(str(cm.get("nomevendedor") or "").split()).title(),
                       "atac": vendedor_do_atacado(cm.get("nomevendedor"), cm.get("idvendedor")),
                       "cliente": str(cl.get("idclifor") or "").strip(),
                       "valor": (1 if tipo == "venda" else -1) * float(nf.get("valortotalnota") or 0)})
    print("\n== API: notas das 8 lojas por TIPO DE PREÇO (sem canceladas; equipe do Atacado à parte) ==")
    for mes in ("11", "12"):
        tot = {}
        for l in linhas:
            if l["mes"] == mes:
                k = (l["tp"], l["atac"])
                a = tot.setdefault(k, [0, 0.0]); a[0] += 1; a[1] += l["valor"]
        for (tp, atac), (n, v) in sorted(tot.items(), key=lambda z: -z[1][1]):
            conta = "CONTA no Varejo" if tp in TIPOS_VAREJO and not atac else "fora do Varejo"
            print(f"TIPO {mes} · {tp} {NOMES_T.get(tp, '?')}{' · equipe Atacado' if atac else ''} · {n} notas · {brl(v)} · {conta}")
    fora = [l for l in linhas if l["tp"] not in TIPOS_VAREJO and not l["atac"]]
    print("\n== API: notas FORA do Varejo (tipo ≠ 1/11, sem a equipe do Atacado), por loja × tipo × vendedor ==")
    agr = {}
    for l in fora:
        k = (l["mes"], l["loja"], l["tp"], l["vend"])
        a = agr.setdefault(k, [0, 0.0]); a[0] += 1; a[1] += l["valor"]
    for (mes, loja, tp, vend), (n, v) in sorted(agr.items()):
        print(f"FORA {mes} · {loja} · {tp} {NOMES_T.get(tp, '?')} · {vend} · {n} notas · {brl(v)}")
    return fora


def parte_bi(fora):
    print("\n== BI do Varejo (1111480): as notas que a API deixa fora estão no BI? (cliente × dia × loja) ==")
    for ini, fim in PERIODOS:
        with httpx.Client(timeout=180) as cli:
            tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
            bi = cb.bi_por_cliente_dia(cli, tt, cb.REL_VAREJO, ini, fim, attr_grupo=cb.A_ESTAB)
        chaves = {(b["grupo"], b["cliente"], b["dia"]) for b in bi}
        res = {}
        for l in fora:
            if ini.isoformat() <= l["dia"] <= fim.isoformat():
                k = (l["tp"], (l["loja"], l["cliente"], l["dia"]) in chaves)
                a = res.setdefault(k, [0, 0.0]); a[0] += 1; a[1] += l["valor"]
        for (tp, no_bi), (n, v) in sorted(res.items(), key=lambda z: (str(z[0][0]), z[0][1])):
            print(f"BI {ini:%m} · tipo {tp} {NOMES_T.get(tp, '?')} · {'ESTÁ no BI do Varejo' if no_bi else 'NÃO está no BI'} · "
                  f"{n} notas · {brl(v)}")


if __name__ == "__main__":
    if os.environ.get("SO_553"):
        asyncio.run(parte_553())
        raise SystemExit(0)
    fora = parte_api()
    try:
        parte_bi(fora)
    except Exception as e:
        print("BI falhou:", type(e).__name__, str(e)[:200])
    asyncio.run(parte_553())
