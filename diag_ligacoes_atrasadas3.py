"""Diagnóstico 3 (só leitura): as cotações da loja que entraram 2+ dias depois, agrupadas pelo momento em que entraram."""
import os, collections, httpx
from datetime import datetime, timedelta, timezone, date
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
PVH = timezone(timedelta(hours=-4)); pvh = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(PVH)
out, a = [], 0
with httpx.Client(timeout=120) as cli:
    while True:
        r = cli.get(f"{SU}/rest/v1/ligacoes", params={"select": "cotacao,loja,origem,data_cotacao,criado_em,tel_chave", "data_cotacao": "gte.2026-11-25", "order": "id", "offset": a, "limit": 1000}, headers=h)
        l = r.json(); out += l; a += 1000
        if len(l) < 1000: break
tel = collections.defaultdict(list)
for x in out:
    if x["tel_chave"]: tel[x["tel_chave"]].append(x)
tard = [x for x in out if x["origem"] == "loja" and x["data_cotacao"] >= "2026-12-08" and (pvh(x["criado_em"]).date() - date.fromisoformat(x["data_cotacao"])).days >= 2]
loja_total = sum(1 for x in out if x["origem"] == "loja" and x["data_cotacao"] >= "2026-12-08")
print("TOTAL loja desde 08/12:", loja_total, "· tardias:", len(tard))
g = collections.Counter(); mesmo = 0
for x in tard:
    e = pvh(x["criado_em"])
    if any(o["cotacao"] != x["cotacao"] and pvh(o["criado_em"]) < e for o in tel.get(x["tel_chave"], [])): mesmo += 1
    g[(e.strftime("%d/%m %H:%M"), x["data_cotacao"][8:] + "/" + x["data_cotacao"][5:7])] += 1
print("MESMO_TELEFONE_JA_NA_LISTA:", mesmo)
por = collections.defaultdict(collections.Counter)
for (ent, dia), n in g.items(): por[ent][dia] += n
for ent in sorted(por, key=lambda s: (s[3:5], s[:2], s[6:])): print("LOTE", ent, dict(por[ent]), "=", sum(por[ent].values()))
