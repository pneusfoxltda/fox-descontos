"""Diagnóstico (só leitura): tempo da consulta de produtos por termo e limite. Só contagens e tempos."""
import time, re, httpx, movere_api as ma
with httpx.Client(timeout=600) as c:
    tok = ma.login(c)
    for termo, lim in (("PNEU", 5000), ("PNEU", 200), ("R15", 1000)):
        t0 = time.time()
        try:
            r = c.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers={"Authorization": f"Bearer {tok}"}, timeout=600,
                      params={"parametro.codigoLoja": 1, "parametro.descricaoItem": termo, "parametro.codigoTabelaPreco": 1,
                              "parametro.limiteDeDados": lim, "parametro.pagina": 1})
            l = ma._lista(r.json())
            med = sum(1 for x in l if re.search(r"\d{3}\s*/\s*\d{2}", str(x.get("descricao"))))
            est = sum(1 for x in l if str(x.get("estoque") or "0").strip() not in ("0", "0,0000", "0.0", "0.0000", ""))
            pv = sum(1 for x in l if any(int(p.get("codigoTabelaPreco") or 0) == 1 for p in x.get("precosVendaPorTabela") or []))
            print(f"'{termo}' limite {lim}: HTTP {r.status_code} em {time.time()-t0:.0f}s · {len(l)} itens · com medida {med} · com estoque {est} · com preço Varejo {pv} · formato do estoque: {sorted({re.sub(r'[0-9]', '9', str(x.get('estoque'))) for x in l})[:5]}")
        except Exception as e:
            print(f"'{termo}' limite {lim}: {type(e).__name__} em {time.time()-t0:.0f}s")
