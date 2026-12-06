"""Diagnóstico (só leitura, TI 06/12/2026): o KOMMO_TOKEN lê o texto das conversas? (Inteligência de mercado)
Registro PÚBLICO: só status HTTP, contagens, tipos e TAMANHO dos textos. Nunca o texto, nome ou telefone."""
import os, re, collections, httpx
BASE = "https://foxpneusltda.kommo.com"
tok = os.environ.get("KOMMO_TOKEN", "").strip()
print("KOMMO_TOKEN:", "ok" if tok else "FALTA")
H = {"Authorization": "Bearer " + tok}
c = httpx.Client(timeout=60, follow_redirects=False)
r = c.get(BASE + "/api/v4/leads?limit=10&order[updated_at]=desc", headers=H)
print("leads v4 →", r.status_code)
ids = [l["id"] for l in r.json()["_embedded"]["leads"]] if r.status_code == 200 else []
MED = re.compile(r"(\d{3})\s*\/\s*(\d{2})\s*[\/ -]?\s*z?r\s*(\d{2}(?:[.,]5)?)", re.I)
for i in ids[:5]:
    for nome, url, extra in (("ajax v3 timeline", f"{BASE}/ajax/v3/leads/{i}/events_timeline?limit=41", {"X-Requested-With": "XMLHttpRequest"}),
                             ("api v4 events", f"{BASE}/api/v4/events?filter[entity]=lead&filter[entity_id]={i}&limit=50", {})):
        r = c.get(url, headers={**H, **extra})
        ct = r.headers.get("content-type", "")
        info = f"{nome} lead {i} → {r.status_code} {ct[:30]}"
        if r.status_code == 200 and "json" in ct:
            j = r.json()
            itens = (j.get("_embedded") or {}).get("items") or (j.get("_embedded") or {}).get("events") or j.get("items") or []
            tipos = collections.Counter(str(x.get("type")) for x in itens if isinstance(x, dict))
            txts = [((x.get("data") or {}).get("message") or {}).get("text") for x in itens if isinstance(x, dict)]
            txts = [t for t in txts if t]
            info += f" · itens {len(itens)} · tipos {dict(tipos.most_common(8))} · com texto {len(txts)} (tam. médio {sum(map(len, txts)) // max(1, len(txts))})"
            info += f" · medidas achadas {sum(len(MED.findall(t)) for t in txts)} · chaves {list(j.keys())[:6]}"
        elif r.status_code in (301, 302):
            info += " · redireciona para " + r.headers.get("location", "")[:60]
        print(info)
