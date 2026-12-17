"""Diag (só leitura): procura no BI (Analytics/GoodData) o atributo 'Potencial' do cliente (rotina 43, P/M/G/AT).
Só imprime ids e títulos de atributos/datasets; os valores só dos atributos de potencial/classificação (P/M/G/AT)."""
import os, re, httpx
import conferir_vendas_movere as cv
ALVO = re.compile(r"potenc|classifica|porte|curva", re.I)
LISTA = re.compile(r"potenc|classifica|porte|curva|cliente|segment|perfil|categoria", re.I)
with httpx.Client(timeout=120) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    for tipo in ("datasets", "attributes"):
        j = cv._gd_json(cli, tt, f"{cv._md()}/query/{tipo}")
        itens = (j.get("query") or {}).get("entries") or []
        print(f"📚 {tipo}: {len(itens)}")
        for e in itens:
            t = e.get("title", "")
            if LISTA.search(t):
                print(f"   {e.get('link','').rsplit('/',1)[-1]} · {t}")
        if tipo != "attributes":
            continue
        for e in itens:
            t = e.get("title", "")
            if not ALVO.search(t):
                continue
            aid = e.get("link", "").rsplit("/", 1)[-1]
            a = cv._gd_json(cli, tt, e["link"])["attribute"]
            dim = (a.get("content") or {}).get("dimension")
            dset = ""
            if dim:
                try: dset = cv._gd_json(cli, tt, dim)["dimension"]["meta"]["title"]
                except Exception: dset = dim
            print(f"🎯 atributo {aid} '{t}' · dimensão/dataset: {dset}")
            for df in a["content"].get("displayForms", []):
                dfl = df["meta"]["uri"]
                print(f"     formato {dfl.rsplit('/',1)[-1]} · {df['meta'].get('title')}")
                try:
                    el = cv._gd_json(cli, tt, f"{dfl}/elements?limit=30")
                    ee = el.get("attributeElements", {}).get("elements", [])
                    tot = el.get("attributeElements", {}).get("paging", {}).get("total")
                    vals = [x.get("title", "") for x in ee]
                    if all(len(v) <= 25 for v in vals):
                        print(f"       valores ({tot}): {vals}")
                    else:
                        print(f"       {tot} valores (longos, não impressos)")
                except Exception as ex:
                    print("       valores: erro", type(ex).__name__)
