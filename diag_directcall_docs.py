"""Diagnóstico (só leitura, sem login): lê a documentação PÚBLICA da API da Directcall (Confluence docs.api.directcall.com.br)."""
import re, html, httpx
B = "https://docs.api.directcall.com.br/wiki"
H = {"user-agent": "Mozilla/5.0", "accept": "application/json"}
c = httpx.Client(timeout=40, follow_redirects=True, headers=H)

def texto(h):
    h = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", h or "", flags=re.S)
    h = re.sub(r"<br\s*/?>|</p>|</li>|</tr>|</h\d>|</pre>|</div>", "\n", h)
    h = re.sub(r"</t[dh]>", " | ", h)
    h = re.sub(r"<[^>]+>", "", h)
    return re.sub(r"\n\s*\n+", "\n", html.unescape(h)).strip()

pags, start = [], 0
for tentativa in ("/rest/api/content?spaceKey=cloudapi&type=page&limit=100&start={s}",
                  "/api/v2/spaces?keys=cloudapi"):
    r = c.get(B + tentativa.format(s=0))
    print("GET", tentativa, "→", r.status_code, r.text[:200].replace("\n", " "))
while True:
    r = c.get(f"{B}/rest/api/content?spaceKey=cloudapi&type=page&limit=100&start={start}")
    if r.status_code != 200:
        break
    j = r.json()
    pags += [(p["id"], p["title"]) for p in j.get("results", [])]
    if j.get("size", 0) < 100:
        break
    start += 100
print(f"\n{len(pags)} páginas públicas:")
for i, t in pags:
    print(f"   {i} · {t}")
alvo = [p for p in pags if re.search(r"extrat|liga|cham|token|autentic|acesso|nota|login|cdr|receb|webhook|evento|url|notifica|helper", p[1], re.I)]
for i, t in alvo[:40]:
    r = c.get(f"{B}/rest/api/content/{i}?expand=body.storage")
    if r.status_code != 200:
        print(f"\n######## {t} → {r.status_code}"); continue
    print(f"\n######## {t} (id {i})\n" + texto(r.json()["body"]["storage"]["value"])[:6000])
