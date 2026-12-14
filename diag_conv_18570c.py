"""Diagnóstico 3 (só leitura do banco): 185/70R14 LISO (grupos do BI) por loja e por dia, cotações x vendas."""
import os, collections, httpx
from datetime import datetime, timedelta, timezone
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
hoje = datetime.now(timezone(timedelta(hours=-4))).date(); ini = hoje.replace(day=1)
rows, a = [], 0
with httpx.Client(timeout=120) as cli:
    while True:
        r = cli.get(f"{SU}/rest/v1/conversao_cotacoes", params={"select": "cotacao,loja,dia,situacao,itens,dia_venda", "dia": f"gte.{ini}", "order": "cotacao", "offset": a, "limit": 1000}, headers=h)
        l = r.json(); rows += l; a += 1000
        if len(l) < 1000: break
sel = [x for x in rows if any(i["m"] == "185/70R14" and i["s"] == "LISO" and i["g"] in ("20084", "20088") for i in x["itens"])]
pl = collections.defaultdict(lambda: [0, 0]); pd = collections.defaultdict(lambda: [0, 0]); pld = collections.defaultdict(lambda: [0, 0])
for x in sel:
    v = x["situacao"] != "pendente"
    for d, key in ((pl, x["loja"]), (pd, x["dia"]), (pld, (x["loja"], x["dia"]))):
        d[key][0] += 1; d[key][1] += v
print("MES total:", len(sel), "vendas", sum(x["situacao"] != "pendente" for x in sel))
print("POR LOJA (mês):", dict(pl)); print("POR DIA (todas):", dict(sorted(pd.items())))
print("LOJA x DIA com 25 cotações:", {k: v for k, v in pld.items() if v[0] >= 20})
print("MAIORES LOJA x DIA:", sorted(pld.items(), key=lambda kv: -kv[1][0])[:8])
