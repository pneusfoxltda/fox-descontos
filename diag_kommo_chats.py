"""Diagnóstico (só leitura): o token da integração privada (escopo Histórico de chats externos) lê as mensagens das conversas?
Só status e contagens: nenhum texto, nome ou telefone no registro."""
import os, time, collections, httpx
B = "https://foxpneusltda.kommo.com/api/v4"
tok = os.environ.get("KOMMO_TOKEN_CHATS", "").strip()
if not tok:
    print("SEM o segredo KOMMO_TOKEN_CHATS"); raise SystemExit
H = {"Authorization": "Bearer " + tok, "Accept": "application/hal+json"}
c = httpx.Client(timeout=60)
r = c.get(f"{B}/account", headers=H); print("account", r.status_code)
r = c.get(f"{B}/talks?limit=50", headers=H); print("talks", r.status_code, r.text[:120] if r.status_code != 200 else "")
talks = (r.json().get("_embedded") or {}).get("talks", []) if r.status_code == 200 else []
print("conversas na 1ª página:", len(talks), "· com lead:", sum(1 for t in talks if (t.get("_embedded") or {}).get("leads")),
      "· canais:", collections.Counter(t.get("origin") for t in talks).most_common(5))
if talks:
    print("campos da conversa:", sorted(talks[0].keys()))
tot = collections.Counter()
for t in talks[:8]:
    tid = t.get("talk_id") or t.get("id")
    r = c.get(f"{B}/talks/{tid}/messages?limit=250", headers=H)
    if r.status_code != 200:
        print("mensagens", tid, r.status_code, r.text[:160]); continue
    ms = (r.json().get("_embedded") or {}).get("messages", [])
    tipos = collections.Counter(m.get("type") for m in ms)
    com_txt = sum(1 for m in ms if m.get("text"))
    preco = sum(1 for m in ms if "⦿" in str(m.get("text") or "") and "R$" in str(m.get("text") or ""))
    print(f"conversa: {len(ms)} msgs · {dict(tipos)} · com texto {com_txt} · orçamento da IA (⦿ + R$) {preco}")
    tot.update(tipos); tot["preco"] += preco
    time.sleep(0.3)
print("TOTAL", dict(tot))
