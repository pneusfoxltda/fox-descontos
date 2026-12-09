"""Diagnóstico (só leitura, TI 09/12/2026): ProdutosConsultaAvancada por medida e loja. Registro PÚBLICO: só nomes de campos,
quantidades, nomes das tabelas de preço e se o preço/estoque vêm preenchidos. Nunca valores."""
import time, httpx, movere_api as ma
with httpx.Client(timeout=90) as c:
    tok = ma.login(c)
    tabs = ma._lista(ma._get(c, tok, "/api/TabelasDePrecos"))
    print("tabelas de preço:", [(t.get("codigo"), t.get("nome")) for t in tabs])
    tps = ma._lista(ma._get(c, tok, "/api/TiposDePrecos", tentativas=1))
    print("tipos de preço:", [(t.get("codigo"), t.get("nome") or t.get("descricao")) for t in tps][:20], "· campos:", sorted(tps[0]) if tps else "-")
    lojas = ma.lojas(c, tok)
    print("lojas:", len(lojas))
    for desc in ("185/65R15", "185/65 R15", "18565R15"):
        for extra in ({}, {"parametro.somenteComEstoque": "true"}):
            t0 = time.time()
            try:
                r = c.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers={"Authorization": f"Bearer {tok}"},
                          params={"parametro.codigoLoja": lojas[0], "parametro.descricaoItem": desc, **extra}, timeout=90)
                j = r.json() if "json" in r.headers.get("content-type", "") else {}
                l = ma._lista(j)
                print(f"\n'{desc}' {extra or ''} → HTTP {r.status_code} em {time.time()-t0:.1f}s · {len(l)} itens · chaves topo: {list(j.keys()) if isinstance(j, dict) else type(j).__name__}")
                if l:
                    x = l[0]
                    def forma(v):
                        if isinstance(v, dict): return {k: forma(w) for k, w in v.items()}
                        if isinstance(v, list): return [forma(v[0])] if v else []
                        return type(v).__name__ + ("(vazio)" if v in (None, "", 0) else "")
                    print("   estrutura:", forma(x))
            except Exception as e:
                print(f"'{desc}': {type(e).__name__} {str(e)[:100]}")
