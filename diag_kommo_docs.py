"""Diagnóstico (só leitura, sem login): o que a documentação pública do Kommo diz sobre ler mensagens (webhook, chats API)."""
import re, html, httpx
URLS = ["https://developers.kommo.com/docs/webhooks-general", "https://developers.kommo.com/docs/webhooks",
        "https://developers.kommo.com/docs/webhook-format", "https://developers.kommo.com/reference/webhooks",
        "https://developers.kommo.com/docs/chats-api", "https://developers.kommo.com/docs/talks",
        "https://developers.kommo.com/reference/events-and-notes", "https://developers.kommo.com/docs/events-and-notes"]
c = httpx.Client(timeout=40, follow_redirects=True, headers={"user-agent": "Mozilla/5.0"})
for u in URLS:
    try:
        r = c.get(u)
    except Exception as e:
        print("==", u, "falhou", type(e).__name__); continue
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", r.text, flags=re.S)
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))
    print(f"\n== {u} → {r.status_code} ({len(t)} letras)")
    for m in re.finditer(r"[^.]{0,160}(incoming (chat )?message|message\[add\]|chat message|incoming_chat_message|outgoing_chat_message|message text|\"text\")[^.]{0,200}", t, re.I):
        print("   ·", m.group(0).strip()[:360])
