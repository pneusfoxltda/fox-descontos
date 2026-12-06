"""Diagnóstico (só leitura) para a seção 12 · Inteligência de mercado. Não grava nada no Kommo nem no Movere.
Mostra só nomes de campos, contagens e medidas de pneu (nada de cliente: sem nome, sem telefone)."""
import os, sys, time, collections
from datetime import date, timedelta, datetime
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv
import ligacoes_lojas as ll
import movere_api as ma

H = {"Authorization": "Bearer " + os.environ["KOMMO_TOKEN"].strip()}
c = httpx.Client(timeout=90)

def get(rota):
    for t in range(6):
        try:
            r = c.get(ll.KOMMO + rota, headers=H)
            if r.status_code == 204: return None
            if r.status_code != 429:
                r.raise_for_status(); return r.json()
        except httpx.TransportError:
            pass
        time.sleep(3 * (t + 1))
    raise RuntimeError("Kommo não respondeu")

print("== 1. Kommo: funis, campos Produtos/Segmento/Lojas, motivos")
for p in (get("/leads/pipelines") or {}).get("_embedded", {}).get("pipelines", []):
    print("FUNIL", p["id"], p["name"], "etapas:", [(s["id"], s["name"]) for s in p["_embedded"]["statuses"]])
for fid in (829923, 829925, 776466, 783662):
    f = get(f"/leads/custom_fields/{fid}") or {}
    print("CAMPO", fid, f.get("name"), f.get("type"), [e.get("value") for e in (f.get("enums") or [])][:40])
print("MOTIVOS", [(x["id"], x["name"]) for x in (get("/leads/loss_reasons") or {}).get("_embedded", {}).get("loss_reasons", [])])

t0 = time.time()
desde = int(datetime(2026, 9, 1, tzinfo=cv.TZ_LOJA).timestamp())
leads, pg = [], 1
while True:
    j = get(f"/leads?filter%5Bcreated_at%5D%5Bfrom%5D={desde}&limit=250&page={pg}&with=loss_reason")
    if not j: break
    leads += j["_embedded"]["leads"]
    if not j.get("_links", {}).get("next"): break
    pg += 1
print(f"LEADS desde 01/09: {len(leads)} em {time.time()-t0:.0f}s")
def val(l, fid):
    for f in l.get("custom_fields_values") or []:
        if f.get("field_id") == fid:
            return (f.get("values") or [{}])[0].get("value")
com_p = [l for l in leads if val(l, 829923)]
com_s = [l for l in leads if val(l, 829925)]
print(f"Produtos preenchido: {len(com_p)} · Segmento preenchido: {len(com_s)}")
print("SEGMENTO valores:", collections.Counter(str(val(l, 829925)) for l in com_s).most_common(10))
print("PRODUTOS top 25:", collections.Counter(str(val(l, 829923)) for l in com_p).most_common(25))
print("PRODUTOS formatos (com ' / '):", sum(1 for l in com_p if " / " in str(val(l, 829923))))
print("LOJA:", collections.Counter(str(val(l, 776466)) for l in leads).most_common(15))
print("FUNIL por lead:", collections.Counter(l.get("pipeline_id") for l in leads).most_common(10))
print("STATUS 142/143:", collections.Counter(l.get("status_id") for l in leads if l.get("status_id") in (142, 143)))
print("MOTIVO campo 783662:", collections.Counter(str(val(l, 783662)) for l in leads if val(l, 783662)).most_common(20))
lr = collections.Counter(((l.get("_embedded") or {}).get("loss_reason") or [{}])[0].get("name") for l in leads if (l.get("_embedded") or {}).get("loss_reason"))
print("MOTIVO etapa:", lr.most_common(20))
co = sum(1 for l in leads if val(l, 586966) or val(l, 798926))
print(f"Marcados cotou (campo 2 ou 3): {co}")
print("Contatos por lead (com):", sum(1 for l in leads if (l.get("_embedded") or {}).get("contacts")))

print("== 2. Movere API: campos de cliente na cotação e na nota")
try:
    tok = ma.login(c)
    lj = ma.lojas(c, tok)[:2]
    hoje = date.today()
    for st in (0, 1, 2, None):
        p = {"codigoLoja": lj[0], "emissaoInicial": (hoje - timedelta(days=5)).isoformat(), "emissaoFinal": hoje.isoformat(), "pagina": 1}
        if st is not None: p["status"] = st
        try:
            l = ma._lista(ma._get(c, tok, "/api/ConsultaOrcamentos", p))
        except Exception as e:
            print("COT status", st, "erro", type(e).__name__, str(e)[:120]); continue
        print("COT status", st, "qtd", len(l))
        if l:
            x = l[0]
            print("  chaves topo:", sorted(x.keys()))
            for k, v in x.items():
                if isinstance(v, dict): print("  bloco", k, sorted(v.keys()))
            o = x.get("orcamento") or x
            for k in sorted(o):
                if "client" in k.lower() or "idcli" in k.lower() or "codcli" in k.lower():
                    print("  campo cliente:", k, "tem valor" if o.get(k) not in (None, "", 0) else "vazio")
            cl = x.get("cliente") or o.get("cliente")
            if isinstance(cl, dict): print("  cliente bloco chaves:", sorted(cl.keys()))
            print("  com idcotacao:", sum(1 for y in l if (y.get("orcamento") or y).get("idcotacao")))
    n = ma._lista(ma._get(c, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": lj[0], "emissaoInicial": (hoje - timedelta(days=2)).isoformat(), "emissaoFinal": hoje.isoformat(), "pagina": 1}))
    if n:
        nf = n[0].get("NF") or n[0]
        print("NOTA chaves:", sorted(nf.keys()))
        cl = nf.get("Cliente") or {}
        print("NOTA Cliente chaves:", sorted(cl.keys()) if isinstance(cl, dict) else type(cl))
except Exception as e:
    print("API erro", type(e).__name__, str(e)[:200])

print("== 3. Analytics: colunas das cotações (782403) e das vendas (742591)")
try:
    tt = cv.login_analytics(c, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    d = date.today() - timedelta(days=1)
    u = cv.elemento_dia(c, tt, d) or cv.elemento_dia(c, tt, d - timedelta(days=1))
    for rel, dash in ((ll.REL_COT, ll.DASH_COT), (cv.REL_VENDAS, None)):
        rows = cv.relatorio(c, tt, rel, dash, ll.filtro_dias([u]))
        print("REL", rel, "linhas", len(rows), "colunas", rows[0] if rows else None)
except Exception as e:
    print("Analytics erro", type(e).__name__, str(e)[:200])
