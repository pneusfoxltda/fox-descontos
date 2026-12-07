"""Diagnóstico (só leitura, sem login): documentação pública do Kommo sobre integração privada e escopos de chat."""
import re, html, httpx
URLS = ["https://developers.kommo.com/docs/private-integration", "https://developers.kommo.com/docs/scopes",
        "https://developers.kommo.com/docs/integration-scopes", "https://developers.kommo.com/docs/long-lived-token",
        "https://developers.kommo.com/docs/chats-api", "https://developers.kommo.com/docs/chat-history",
        "https://developers.kommo.com/reference/get-chat-history", "https://developers.kommo.com/docs/talks",
        "https://developers.kommo.com/reference/talks", "https://developers.kommo.com/docs/webhooks-general"]
c = httpx.Client(timeout=40, follow_redirects=True, headers={"user-agent": "Mozilla/5.0"})
PAL = r"(scope|history|histórico|chats?_?history|message|messages|talk|long.lived|token|outgoing|incoming|amojo|/api/v4/[a-z_/{}]+|/v2/origin[^ ]*)"
links = set()
for u in URLS:
    try:
        r = c.get(u)
    except Exception as e:
        print("==", u, "falhou", type(e).__name__); continue
    for h in re.findall(r'href="(/(?:docs|reference)/[^"#?]+)"', r.text):
        if re.search(r"chat|talk|scope|history|message|private|token|webhook", h):
            links.add(h)
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", r.text, flags=re.S)
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))
    print(f"\n== {u} → {r.status_code} ({len(t)} letras)")
    if r.status_code != 200:
        continue
    vistos = set()
    for m in re.finditer(r"[^.]{0,200}" + PAL + r"[^.]{0,220}", t, re.I):
        s = m.group(0).strip()[:420]
        if s not in vistos:
            vistos.add(s); print("   ·", s)
        if len(vistos) > 40: break
print("\nLINKS relacionados:", sorted(links)[:80])
