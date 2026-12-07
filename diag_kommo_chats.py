"""Diagnóstico (só leitura): paginação de /api/v4/talks (só contagens e datas)."""
import os, time, datetime, httpx
B = "https://foxpneusltda.kommo.com/api/v4"
H = {"Authorization": "Bearer " + os.environ["KOMMO_TOKEN_CHATS"].strip(), "Accept": "application/hal+json"}
c = httpx.Client(timeout=60)
d = lambda ts: datetime.datetime.utcfromtimestamp(ts).strftime("%d/%m/%Y") if ts else None
for params in ({"limit": 250, "page": 1}, {"limit": 250, "page": 2}, {"limit": 250, "page": 5}, {"limit": 250, "page": 40},
               {"limit": 250, "page": 2, "order[updated_at]": "desc"}, {"limit": 50, "page": 2}):
    r = c.get(f"{B}/talks", headers=H, params=params)
    j = r.json() if r.status_code == 200 else {}
    ts = (j.get("_embedded") or {}).get("talks") or []
    ids = [t["talk_id"] for t in ts]
    up = [t.get("updated_at") or 0 for t in ts]
    print(params, "→", r.status_code, "qtd", len(ts), "ids", (min(ids), max(ids)) if ids else None,
          "atualiz.", (d(min(up)), d(max(up))) if up else None, "links", list((j.get("_links") or {}).keys()), "total", j.get("_total_items"))
    time.sleep(0.5)
# contar até o fim (máx 400 páginas)
tot, pg, vistos = 0, 1, set()
while pg <= 400:
    r = c.get(f"{B}/talks", headers=H, params={"limit": 250, "page": pg})
    ts = ((r.json() if r.status_code == 200 else {}).get("_embedded") or {}).get("talks") or []
    novos = {t["talk_id"] for t in ts} - vistos
    if not ts or not novos:
        break
    vistos |= novos; pg += 1; time.sleep(0.2)
print("páginas", pg - 1, "conversas distintas", len(vistos))
