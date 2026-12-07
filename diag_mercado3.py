"""Diagnóstico (só leitura): as mensagens do Kommo estão chegando em mercado_conversas? Só contagens."""
import os, collections, httpx
U = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/mercado_conversas"
k = os.environ["SUPABASE_SERVICE_KEY"]
H = {"apikey": k, "Authorization": "Bearer " + k, "Prefer": "count=exact", "Range": "0-0"}
r = httpx.get(U + "?select=lead_id", headers=H)
print("status", r.status_code, "total de cartões:", r.headers.get("content-range"))
for f in ("webhook", "carga", "webhook+carga"):
    r = httpx.get(U + f"?select=lead_id&fonte=eq.{f}", headers=H)
    print("fonte", f, r.headers.get("content-range"))
r = httpx.get(U + "?select=atualizado_em,fonte,medidas,medidas_ia,preco_em,cliente_ult&order=atualizado_em.desc&limit=20",
              headers={"apikey": k, "Authorization": "Bearer " + k})
L = r.json() if r.status_code == 200 else []
print("últimos 20: mais novo", L[0]["atualizado_em"] if L else None, "· mais velho", L[-1]["atualizado_em"] if L else None)
print("com medida do cliente:", sum(1 for x in L if x["medidas"]), "· com medida da IA:", sum(1 for x in L if x["medidas_ia"]),
      "· com preço:", sum(1 for x in L if x["preco_em"]), "· com msg do cliente:", sum(1 for x in L if x["cliente_ult"]))
