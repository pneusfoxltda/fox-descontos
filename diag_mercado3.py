"""Diagnóstico (só leitura): mensagens enviadas (IA) chegam pelo webhook? Só contagens, nenhum texto."""
import os, httpx
U = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/mercado_conversas"
k = os.environ["SUPABASE_SERVICE_KEY"]
h = {"apikey": k, "Authorization": "Bearer " + k}
L, ini = [], 0
while True:
    r = httpx.get(U + "?select=medidas,medidas_ia,segmentos,preco_em,cliente_ult,sem_estoque,categorias,frases&order=lead_id",
                  headers=dict(h, Range=f"{ini}-{ini+999}"))
    p = r.json(); L += p
    if len(p) < 1000: break
    ini += 1000
n = len(L)
print("cartões", n)
print("medida cliente", sum(1 for x in L if x["medidas"]), "· medida IA", sum(1 for x in L if x["medidas_ia"]),
      "· preço", sum(1 for x in L if x["preco_em"]), "· sem estoque", sum(1 for x in L if x["sem_estoque"]),
      "· segmento", sum(1 for x in L if x["segmentos"]), "· categorias", sum(1 for x in L if x["categorias"]))
fr = [f for x in L for f in x["frases"] or []]
print("frases", len(fr), "· com ⦿", sum("⦿" in f for f in fr), "· com R$", sum("R$" in f for f in fr),
      "· longas (>=90)", sum(len(f) >= 90 for f in fr), "· parecem da IA", sum(any(w in f.lower() for w in ("pode me passar", "posso te ajudar", "fox pneus", "nossa loja", "segue o", "valor à vista")) for f in fr))
