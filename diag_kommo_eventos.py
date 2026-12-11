"""Diagnóstico (só leitura, só contagens): eventos de mensagem de alguns cartões do teste (quantas recebidas/enviadas e quem falou por último)."""
import os, httpx
import inteligencia_mercado as im
from collections import Counter
IDS = [24906119, 26142277, 26170953, 26596043, 20864748, 24659289, 26608525, 26704821, 25389039, 26623651]
with httpx.Client(timeout=60) as cli:
    k = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    for lid in IDS:
        try:
            d = k.pedir("GET", f"/events?filter%5Bentity%5D=lead&filter%5Bentity_id%5D%5B%5D={lid}"
                               "&filter%5Btype%5D%5B%5D=incoming_chat_message&filter%5Btype%5D%5B%5D=outgoing_chat_message&limit=100")
            evs = sorted((d or {}).get("_embedded", {}).get("events", []), key=lambda e: e.get("created_at") or 0)
            c = Counter(e.get("type") for e in evs)
            print("CARTAO", lid, dict(c), "| último:", evs[-1]["type"] if evs else "nenhum")
        except Exception as e:
            print("CARTAO", lid, "erro", type(e).__name__, str(e)[:120])
    d = k.pedir("GET", f"/events?filter%5Bentity%5D=lead&filter%5Bentity_id%5D%5B%5D={IDS[0]}&limit=100")
    print("TIPOS DE EVENTO (1º cartão):", dict(Counter(e.get("type") for e in (d or {}).get("_embedded", {}).get("events", []))))
