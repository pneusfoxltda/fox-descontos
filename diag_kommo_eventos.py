"""Diagnóstico (só leitura, só contagens e nomes de campos): como achar a conversa de um cartão e quem falou por último."""
import os, httpx
import mercado_conversas as mc
IDS = [24906119, 26142277, 26170953, 26596043, 20864748]
ch = mc.Chats(os.environ["KOMMO_TOKEN_CHATS"])
for q in ("filter[entity_id]", "filter[lead_id]", "filter[entity_id][]"):
    try:
        d = ch.get("/talks", {q: IDS[0], "limit": 50})
        ts = ((d or {}).get("_embedded") or {}).get("talks") or []
        print("FILTRO", q, "→", len(ts), "conversas · cartões:", sorted({(t.get("_embedded") or {}).get("leads", [{}])[0].get("id") if (t.get("_embedded") or {}).get("leads") else t.get("entity_id") for t in ts})[:5])
        if ts:
            print("   CAMPOS DA CONVERSA:", sorted(ts[0].keys()))
    except Exception as e:
        print("FILTRO", q, "erro", type(e).__name__, str(e)[:100])
