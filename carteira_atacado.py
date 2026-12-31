"""Diagnóstico 5 (só leitura, branch de teste, não vai para o main): onde a API mostra a tabela de preço do cliente. Só nomes de campos e contagens."""
import collections, os, re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import httpx
import movere_api as ma
B = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
RX = re.compile(r"tabela|preco|categ|classif|premium|segment|tipocli|perfil", re.I)
def plano(x, pre=""):
    if isinstance(x, dict):
        for k, v in x.items(): yield from plano(v, f"{pre}.{k}" if pre else k)
    elif isinstance(x, list):
        for v in x[:30]: yield from plano(v, pre + "[]")
    else: yield pre, x
def resumo(nome, regs):
    campos, val, prem = collections.Counter(), collections.defaultdict(collections.Counter), collections.Counter()
    for r in regs:
        for k, v in plano(r):
            campos[k] += v not in (None, "", 0, "0")
            if RX.search(k.split(".")[-1]) and "custo" not in k.lower(): val[k][str(v)[:40]] += 1
            if isinstance(v, str) and "PREMIUM" in v.upper() and len(v) < 60: prem[k] += 1
    print(f"== {nome}: {len(regs)} registros\n campos:", ", ".join(f"{k}({n})" for k, n in sorted(campos.items()))[:3500])
    for k, c in val.items():
        if "[]" in k and len(c) > 25: continue
        print("  >", k, c.most_common(14) if len(c) <= 40 else f"{len(c)} valores diferentes")
    print("  PREMIUM aparece em:", dict(prem))
with httpx.Client(timeout=60) as cli:
    ch = os.environ["SUPABASE_SERVICE_KEY"].strip(); h = {"apikey": ch, "Authorization": f"Bearer {ch}"}
    dono, ini = {}, 0
    while True:
        l = cli.get(B + "carteira_atacado?select=cod_cliente,vendedor_cod&na_carteira=is.true&order=cod_cliente", headers={**h, "Range": f"{ini}-{ini+999}"}).json()
        dono.update({x["cod_cliente"]: x["vendedor_cod"] for x in l}); ini += 1000
        if len(l) < 1000: break
    tok = ma.login(cli)
    for d in ("v1",):
        try:
            s = cli.get(f"{ma.BASE}/swagger/docs/{d}", headers={"Authorization": f"Bearer {tok}"}).json()
            for c, ms in s.get("paths", {}).items():
                if re.search(r"client|tabela|preco|parceir", c, re.I):
                    for m, op in ms.items(): print(m.upper(), c, [p.get("name") for p in op.get("parameters") or []])
            for n, e in ((s.get("components") or {}).get("schemas") or s.get("definitions") or {}).items():
                ks = [k for k in (e.get("properties") or {}) if re.search("tabela", k, re.I)]
                if ks: print("  modelo", n, ks)
            break
        except Exception as e: print("swagger", d, type(e).__name__)
    try: print("TABELAS:", [(t.get("codigo"), t.get("nome")) for t in ma._lista(ma._get(cli, tok, "/api/TabelasDePrecos"))])
    except Exception as e: print("tabelas", type(e).__name__)
    def pg(p):
        try: return ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": p, "somenteModificados": "false"}))
        except Exception: return []
    with ThreadPoolExecutor(4) as ex: cl = [c for l in ex.map(pg, range(100, 4100, 200)) for c in l]
    resumo("CLIENTES (amostra)", cl)
    hoje = date(2026, 12, 30)
    est = [x["codigoEstabelecimento"] for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos"))]
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", hoje - timedelta(days=1), hoje, lojas_=est, dias_por_parte=2, trabalhadores=6)
    meus = []
    for x in notas:
        n = x.get("NF") or x.get("nf") or x; c = str((n.get("Cliente") or n.get("cliente") or {}).get("idclifor") or "")
        if c.isdigit() and int(c) in dono:
            meus.append({k: v for k, v in n.items() if k not in ("NFe", "nfe")})
    resumo("NOTAS dos clientes da carteira", meus)
