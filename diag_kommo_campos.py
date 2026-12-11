"""Diagnóstico (só leitura): campos do cartão (lead) do Kommo com "Venda" no nome e as etapas do Funil Principal. Só nomes e números."""
import os, httpx
import inteligencia_mercado as im, ligacoes_lojas as ll
with httpx.Client(timeout=60) as cli:
    k = im.Kommo(cli, os.environ["KOMMO_TOKEN"])
    for c in k.todas("/leads/custom_fields", "custom_fields"):
        if "vend" in (c.get("name") or "").lower():
            print("CAMPO", c["id"], c.get("type"), c.get("name"), "| grupo:", c.get("group_id"))
    p = k.pedir("GET", f"/leads/pipelines/{ll.FUNIL}")
    for s in (p.get("_embedded") or {}).get("statuses") or []:
        print("ETAPA", s["id"], s.get("name"))
