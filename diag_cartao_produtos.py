"""Diagnóstico (só leitura): por que o cartão do Kommo ficou sem Produtos/Segmento. Sem nome, telefone nem texto das mensagens:
mostra só datas, tipo da mensagem, as medidas que o robô reconhece e o 'formato' dos números escritos (ex.: 3/2 2 = "185/65 15")."""
import os, re, httpx
from datetime import datetime, timezone, timedelta
import mercado_conversas as mc, inteligencia_mercado as im
LEAD = int(os.environ.get("LEAD") or 27005243)
PVH = timezone(timedelta(hours=-4)); dt = lambda t: datetime.fromtimestamp(int(t), PVH).strftime("%d/%m %H:%M") if t else "-"
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
def formato(t):
    partes = re.findall(r"\d+|[^\d\s]+|\s+", t)
    out, ult = [], None
    for p in partes:
        if p.isdigit(): out.append(str(len(p)))
        elif p.strip() and len(out) and re.fullmatch(r"[/xX.,\-Rr]+", p): out.append(p.strip().upper()[:2])
        elif p.isspace(): out.append(" ")
        else: out.append("·")
    s = re.sub(r"·+", "·", "".join(out)); s = re.sub(r" +", " ", s)
    return s if re.search(r"\d", s) else ""
with httpx.Client(timeout=60) as cli:
    kk = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    l = kk.pedir("GET", f"/leads/{LEAD}")
    cf = {c["field_id"]: [v.get("value") for v in c.get("values") or []] for c in l.get("custom_fields_values") or []}
    print(f"CARTÃO {LEAD}: criado {dt(l.get('created_at'))} · atualizado {dt(l.get('updated_at'))} · funil {l.get('pipeline_id')} · etapa {l.get('status_id')}")
    print(f"   Produtos = {cf.get(im.C_PRODUTOS)} · Segmento = {cf.get(im.C_SEGMENTO)}")
    r = cli.get(f"{SU}/rest/v1/mercado_conversas", params={"select": "medidas,medidas_ia,segmentos,cliente_prim,cliente_ult,preco_em,fonte,atualizado_em", "lead_id": f"eq.{LEAD}"}, headers=h).json()
    print("   no banco (mercado_conversas):", r if r else "NÃO ESTÁ (conversa ainda não lida pelo robô)")
    ch = mc.Chats(os.environ["KOMMO_TOKEN_CHATS"])
    achou = []
    for pg in range(1, 30):
        d = ch.get("/talks", {"limit": 250, "page": pg})
        ts = ((d or {}).get("_embedded") or {}).get("talks") or []
        for t in ts:
            leads = ((t.get("_embedded") or {}).get("leads") or [])
            lid = (leads[0].get("id") if leads else None) or (t.get("entity_id") if t.get("entity_type") == "lead" else None)
            if lid and int(lid) == LEAD: achou.append(t)
        if achou or len(ts) < 250: break
    print("   conversas achadas:", [(t.get("talk_id"), dt(t.get("created_at")), dt(t.get("updated_at"))) for t in achou])
    for t in achou:
        pg = 1
        while True:
            d = ch.get(f"/talks/{t['talk_id']}/messages", {"limit": 250, "page": pg})
            ms = ((d or {}).get("_embedded") or {}).get("messages") or []
            for m in sorted(ms, key=lambda m: m.get("created_at") or 0):
                txt = m.get("text") or ""
                quem = "CLIENTE" if m.get("type") == "incoming" else "enviada"
                anexo = "📎anexo" if (m.get("attachment") or m.get("media") or (not txt)) else ""
                res = mc.resumir({"cliente": m.get("type") == "incoming", "texto": txt})
                print(f"   {dt(m.get('created_at'))} {quem:8} {anexo:7} tam {len(txt):4} · medidas cliente {res['medidas']} · medidas IA {res['medidas_ia']} · segmento {res['segmentos']} · formato [{formato(txt)[:60] if quem=='CLIENTE' else ''}]")
            if len(ms) < 250: break
            pg += 1
    msgs = []
    for t in achou:
        d = ch.get(f"/talks/{t['talk_id']}/messages", {"limit": 250})
        msgs += [{"cliente": m.get("type") == "incoming", "em": int(m.get("created_at") or 0), "texto": m.get("text") or ""} for m in ((d or {}).get("_embedded") or {}).get("messages") or [] if m.get("text")]
    if msgs:
        a = mc.agregar(LEAD, msgs)
        print("   RESUMO DO ROBÔ: medidas", a.get("medidas"), "· medidas_ia", a.get("medidas_ia"), "· segmentos", a.get("segmentos"))
        print("   O QUE O ROBÔ GRAVARIA:", im.preenchimento(None, None, a))
