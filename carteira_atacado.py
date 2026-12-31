"""Conferência temporária (só leitura, não vai para o main): Super e Mega Meta gravadas? Sem nomes nem valores."""
import os
import httpx
B = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
with httpx.Client(timeout=60) as cli:
    ch = os.environ["SUPABASE_SERVICE_KEY"].strip(); h = {"apikey": ch, "Authorization": f"Bearer {ch}"}
    r = cli.get(B + "carteira_atacado_metas?select=mes,vendedor_cod,super_meta,mega_meta&limit=1", headers=h)
    print("CONF colunas super/mega:", r.status_code, r.json().get("code") if r.status_code >= 400 else "existem")
    m = cli.get(B + "carteira_atacado_metas?select=*&order=mes", headers=h).json()
    v, i = [], 0
    while True:
        p = cli.get(B + f"carteira_atacado_vendas?select=vendedor_cod,valor&dia=gte.2026-12-01&dia=lte.2026-12-31&order=loja,nota&limit=1000&offset={i}", headers=h).json()
        v += p; i += 1000
        if len(p) < 1000: break
    pf = cli.get(B + "perfis?select=cod_atacado,ativo&cod_atacado=not.is.null", headers=h).json()
    for x in m:
        c = x["vendedor_cod"]
        if c.startswith("feriado"): continue
        f = sum(float(y["valor"] or 0) for y in v if y["vendedor_cod"] == c)
        print("CONF", c, x["mes"], "super", x.get("super_meta") is not None, "mega", x.get("mega_meta") is not None, "| bateu meta", f >= float(x["meta"]),
              "| logins ativos", sum(1 for q in pf if q["cod_atacado"] == c and q["ativo"]))
