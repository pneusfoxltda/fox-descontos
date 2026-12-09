"""Diagnóstico (só leitura, TI 09/12/2026): rotas de estoque e preço do Movere Inteligente. Registro PÚBLICO: só estrutura e quantidades."""
import time, httpx, movere_api as ma
def forma(v):
    if isinstance(v, dict): return {k: forma(w) for k, w in v.items()}
    if isinstance(v, list): return [forma(v[0])] if v else []
    return type(v).__name__ + ("(vazio)" if v in (None, "", 0) else "")
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    H = {"Authorization": f"Bearer {tok}"}
    nomes = {}
    try:
        for x in ma._lista(ma._get(c, tok, "/api/Estabelecimentos")):
            nomes[str(x.get("codigo") or x.get("codigoLoja"))] = x.get("nome") or x.get("fantasia")
    except Exception: pass
    matriz = next((k for k, v in nomes.items() if "MATRIZ" in str(v).upper()), None) or ma.lojas(c, tok)[0]
    print("loja usada:", matriz, nomes.get(matriz))
    testes = [("/api/EstoquesDeItens", {"pagina": 1}), ("/api/PrecosDeItensPorEstabelecimentos", {"pagina": 1}),
              ("/api/ProdutosConsultaAvancada", {"parametro.codigoLoja": matriz, "parametro.descricaoItem": "185/65R15",
               "parametro.codigoTabelaPreco": 1, "parametro.limiteDeDados": 20, "parametro.pagina": 1})]
    for rota, p in testes:
        t0 = time.time()
        try:
            r = c.get(f"{ma.BASE}{rota}", headers=H, params=p, timeout=240)
            j = r.json() if "json" in r.headers.get("content-type", "") else {}
            l = ma._lista(j)
            print(f"\n{rota} → HTTP {r.status_code} em {time.time()-t0:.1f}s · {len(l)} itens · topo: {[(k, type(v).__name__) for k, v in j.items()] if isinstance(j, dict) else type(j).__name__}")
            if l: print("   estrutura:", str(forma(l[0]))[:1500])
        except Exception as e:
            print(f"\n{rota}: {type(e).__name__} em {time.time()-t0:.0f}s")
