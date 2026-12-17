"""Diag (só leitura): baixa do BI a lista Cód cliente × Potencial × Cód. Vendedor Cliente (dataset TD_CLIENTE).
Só imprime contagens; nada de cliente."""
import os, io, csv, time, collections, httpx
import conferir_vendas_movere as cv
TRUCK = {"311580","201350","326482","326489","27185","314885","331988","247142","259861","187187","268859",
         "331986","326992","327707","317189","209208","321149"}
def df_de(cli, tt, aid):
    a = cv._gd_json(cli, tt, f"{cv._md()}/obj/{aid}")["attribute"]
    return a["content"]["displayForms"][0]["meta"]["uri"]
with httpx.Client(timeout=300) as cli:
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    dfs = [df_de(cli, tt, a) for a in (1513, 4576, 4578)]
    c = {"format": "grid", "filters": [], "grid": {"columns": [], "metrics": [], "sort": {"columns": [], "rows": []},
         "columnWidths": [], "rows": [{"attribute": {"uri": u, "alias": "", "totals": []}} for u in dfs]}}
    t0 = time.time()
    r = cli.post(f"{cv.GD}/gdc/app/projects/{cv.PID}/execute/raw",
                 headers={"Accept": "application/json", "X-GDC-AuthTT": tt},
                 json={"report_req": {"definitionContent": {
                     "content": {"reportDefinition": {"content": c, "meta": {"title": "auto"}}},
                     "projectMetadata": cv._md()}}})
    print("execute:", r.status_code)
    if r.status_code >= 300: print(r.text[:500]); raise SystemExit(1)
    uri = r.json()["uri"]; linhas = None
    for _ in range(200):
        g = cli.get(cv._abs(uri), headers={"X-GDC-AuthTT": tt}, follow_redirects=False)
        if 300 <= g.status_code < 400:
            loc = cv._abs(g.headers.get("Location", ""))
            g = cli.get(loc, headers={"X-GDC-AuthTT": tt} if loc.startswith(cv.GD) else {})
        if g.status_code == 200:
            linhas = list(csv.reader(io.StringIO(g.content.decode("utf-8-sig")))); break
        if g.status_code >= 400:
            print("download:", g.status_code); break
        time.sleep(2)
    print(f"tempo {time.time()-t0:.0f}s")
    if not linhas: raise SystemExit("sem linhas")
    print("cabeçalho:", linhas[0])
    corpo = linhas[1:]
    print("linhas:", len(corpo), "· clientes distintos:", len({l[0] for l in corpo}))
    print("potencial (todos):", collections.Counter(l[1] for l in corpo).most_common())
    tr = [l for l in corpo if l[2].strip() in TRUCK]
    print("clientes com vendedor do Truck:", len(tr))
    print("potencial (Truck):", collections.Counter(l[1] for l in tr).most_common())
    print("por vendedor do Truck:", sorted(collections.Counter(l[2] for l in tr).items()))
    rep = collections.Counter(l[0] for l in corpo)
    print("clientes repetidos (mais de 1 linha):", sum(1 for v in rep.values() if v > 1))
