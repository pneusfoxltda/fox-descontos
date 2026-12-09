"""Diagnóstico (só leitura, TI 09/12/2026: Movere fora do ar): a API do Movere responde? Quais rotas têm preço?
Registro PÚBLICO: só status, quantidades e NOMES dos campos. Nunca valores, nomes de produto ou clientes."""
import time, httpx, movere_api as ma
with httpx.Client(timeout=60) as c:
    t0 = time.time()
    try:
        tok = ma.login(c); print(f"login na API: ok ({time.time()-t0:.1f}s)")
    except Exception as e:
        print(f"login na API: FALHOU {type(e).__name__} {str(e)[:120]}"); raise SystemExit(1)
    for doc in ("movere-api", "movere-inteligente"):
        try:
            j = c.get(f"{ma.BASE}/swagger/docs/{doc}", timeout=60).json()
            ps = [p for p in (j.get("paths") or {}) if any(k in p.lower() for k in ("prec", "preç", "item", "produt", "estoq", "tabela"))]
            print(f"\nswagger {doc}: rotas com preço/item/estoque:")
            for p in sorted(ps):
                for m, op in j["paths"][p].items():
                    print(f"   {m.upper():5} {p} ({', '.join(str(x.get('name')) + ('*' if x.get('required') else '') for x in (op.get('parameters') or []))})")
        except Exception as e:
            print(f"swagger {doc}: {type(e).__name__}")
    for rota in ("/api/TabelasDePrecos", "/api/EstruturasDeItens"):
        try:
            l = ma._lista(ma._get(c, tok, rota, tentativas=1))
            print(f"\n{rota}: {len(l)} registros · campos: {sorted(l[0].keys()) if l and isinstance(l[0], dict) else '-'}")
        except Exception as e:
            print(f"\n{rota}: FALHOU {type(e).__name__} {str(e)[:120]}")
