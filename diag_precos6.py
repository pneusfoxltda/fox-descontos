"""Diagnóstico (só leitura, TI 10/12/2026): nome da marca e código de fabricação dos produtos. Só nomes de campos e contagens."""
import time, httpx, movere_api as ma
def forma(v):
    if isinstance(v, dict): return {k: forma(w) for k, w in v.items()}
    if isinstance(v, list): return [forma(v[0])] if v else []
    return type(v).__name__
with httpx.Client(timeout=300) as c:
    tok = ma.login(c)
    for doc in ("movere-api", "movere-inteligente"):
        try:
            j = c.get(f"{ma.BASE}/swagger/docs/{doc}", timeout=60).json()
            ps = [p for p in (j.get("paths") or {}) if any(k in p.lower() for k in ("marca", "fabric", "itens", "produto"))]
            print(f"swagger {doc}:", ps)
        except Exception as e:
            print(doc, type(e).__name__)
    for rota, p in (("/api/Itens", {"pagina": 1, "somenteModificados": "false"}), ("/api/Marcas", {}), ("/api/MarcasDeItens", {})):
        t0 = time.time()
        try:
            r = c.get(f"{ma.BASE}{rota}", headers={"Authorization": f"Bearer {tok}"}, params=p, timeout=300)
            l = ma._lista(r.json()) if r.status_code == 200 else []
            print(f"{rota}: HTTP {r.status_code} em {time.time()-t0:.0f}s · {len(l)} · estrutura {str(forma(l[0]))[:1500] if l else '-'}")
            if rota != "/api/Itens" and l: print("   exemplo de nomes:", [x.get("nome") or x.get("descricao") for x in l[:8]])
        except Exception as e:
            print(rota, type(e).__name__)
