"""Diagnóstico (só leitura, só contagens): Ligações de 08 a 11/12 por dia, origem, status, loja e se está fora do controle."""
import os, httpx
import conferir_vendas_movere as cv
ch = os.environ["SUPABASE_SERVICE_KEY"]
with httpx.Client(timeout=60) as cli:
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/ligacoes?select=data_cotacao,origem,status,loja,fora_controle,responsavel_id,criado_em&data_cotacao=gte.2026-12-08&limit=5000",
                headers=cv._sb_headers(ch)); r.raise_for_status()
    ls = r.json()
cont = {}
for l in ls:
    k = (l["data_cotacao"], l.get("origem"), "fora" if l.get("fora_controle") else "lista")
    cont[k] = cont.get(k, 0) + 1
for k in sorted(cont): print("TOTAL", k, cont[k])
for d in ("2026-12-09", "2026-12-10"):
    dd = [l for l in ls if l["data_cotacao"] == d and not l.get("fora_controle")]
    st, lj, cr = {}, {}, {}
    for l in dd:
        st[l["status"]] = st.get(l["status"], 0) + 1
        lj[l["loja"]] = lj.get(l["loja"], 0) + 1
        cr[l["criado_em"][:13]] = cr.get(l["criado_em"][:13], 0) + 1
    print(d, "na lista:", len(dd), "| status:", st, "| lojas:", lj, "| sem responsável:", sum(1 for l in dd if not l.get("responsavel_id")), "| criado (hora UTC):", cr)
