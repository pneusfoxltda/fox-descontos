"""Diagnóstico (só leitura): nomes dos campos dos leads do Kommo e quantos dos leads recentes têm cada um preenchido.
Só nomes de campos e contagens (sem valores de cliente)."""
import os, collections, httpx
BASE = "https://foxpneusltda.kommo.com/api/v4"
H = {"Authorization": "Bearer " + os.environ["KOMMO_TOKEN"].strip()}
c0 = httpx.Client(timeout=60)
import time
class C:
    def get(self, url, headers=None):
        for t in range(6):
            try:
                r = c0.get(url, headers=headers)
                if r.status_code != 429: return r
            except httpx.TransportError:
                pass
            time.sleep(3 * (t + 1))
        return c0.get(url, headers=headers)
c = C()
campos, pg = [], 1
while True:
    r = c.get(f"{BASE}/leads/custom_fields?limit=250&page={pg}", headers=H)
    if r.status_code != 200: break
    j = r.json(); campos += j["_embedded"]["custom_fields"]
    if not j.get("_links", {}).get("next"): break
    pg += 1
nome = {f["id"]: f"{f['name']} [{f['type']}]" for f in campos}
leads = []
for pg in range(1, 5):
    r = c.get(f"{BASE}/leads?limit=250&page={pg}&order[created_at]=desc", headers=H)
    if r.status_code != 200: break
    leads += r.json()["_embedded"]["leads"]
cont = collections.Counter(v["field_id"] for l in leads for v in (l.get("custom_fields_values") or []))
print(f"campos: {len(campos)} · leads lidos: {len(leads)}")
for fid, n in cont.most_common(80):
    print(f"CAMPO {fid} · {nome.get(fid, '?')} · preenchido em {n}")
for f in campos:
    if any(k in f["name"].lower() for k in ("medida", "pneu", "aro", "segment", "produto", "loja", "motivo", "cidade")):
        print("RELEVANTE", f["id"], f["name"], f["type"], [e.get("value") for e in (f.get("enums") or [])][:25])
