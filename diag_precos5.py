"""Diagnóstico (só leitura, TI 10/12/2026): como trazer TODOS os produtos (não só pneus) com estoque e preço. Só contagens, tempos e nomes de campos."""
import time, httpx, movere_api as ma
def forma(v):
    if isinstance(v, dict): return {k: forma(w) for k, w in v.items()}
    if isinstance(v, list): return [forma(v[0])] if v else []
    return type(v).__name__
with httpx.Client(timeout=400) as c:
    tok = ma.login(c); H = {"Authorization": f"Bearer {tok}"}
    for termo in ("%", " ", "A", "E"):
        t0 = time.time()
        try:
            r = c.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers=H, timeout=400, params={"parametro.codigoLoja": 1,
                      "parametro.descricaoItem": termo, "parametro.codigoTabelaPreco": 1, "parametro.limiteDeDados": 20000, "parametro.pagina": 1})
            l = ma._lista(r.json()) if r.status_code == 200 else []
            print(f"Produtos '{termo}': HTTP {r.status_code} em {time.time()-t0:.0f}s · {len(l)} itens · com estoque {sum(1 for x in l if str(x.get('estoque') or '0').strip('0,.') )}")
        except Exception as e:
            print(f"Produtos '{termo}': {type(e).__name__} em {time.time()-t0:.0f}s")
    for rota in ("/api/EstoquesDeItens", "/api/PrecosDeItensPorEstabelecimentos"):
        t0 = time.time()
        try:
            r = c.get(f"{ma.BASE}{rota}", headers=H, params={"pagina": 1, "somenteModificados": "false"}, timeout=400)
            j = r.json(); l = ma._lista(j)
            print(f"{rota}: HTTP {r.status_code} em {time.time()-t0:.0f}s · {len(l)} na página 1 · topo {[k for k in j] if isinstance(j, dict) else 'lista'} · estrutura {str(forma(l[0]))[:600] if l else '-'}")
        except Exception as e:
            print(f"{rota}: {type(e).__name__} em {time.time()-t0:.0f}s")
