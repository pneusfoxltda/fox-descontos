"""diag_swagger_escrita.py · Só LEITURA (TI, 08/12/2026): a API do Movere tem alguma rota que GRAVA o operador (Op. Pré-Venda / Operador
Telemarketing) numa O.S. ou nota, como a rotina 348? Lê o Swagger público e lista as rotas que gravam (POST/PUT/PATCH/DELETE) e todas que
falam de operador, vendedor, orçamento, nota ou troca. Não chama nenhuma rota de gravação."""
import re
import httpx
import movere_api as ma

CH = re.compile(r"oper|vended|orcament|or[cç]amento|cota|nota|troca|pre.?venda|telemark", re.I)
with httpx.Client(timeout=120) as cli:
    for doc in ("movere-api", "movere-inteligente"):
        try:
            j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
        except Exception as e:
            print(f"❌ {doc}: {type(e).__name__}"); continue
        paths = j.get("paths") or {}
        print(f"\n📘 {doc}: {len(paths)} rotas")
        esc = [(m.upper(), p, (op or {}).get("summary") or (op or {}).get("operationId") or "") for p, ops in paths.items()
               for m, op in ops.items() if m.lower() in ("post", "put", "patch", "delete")]
        print(f"   rotas que GRAVAM: {len(esc)}")
        for m, p, s in esc:
            print(f"   ✍️ {m} {p} · {s}")
        print("   rotas que falam de operador/vendedor/orçamento/nota/troca:")
        for p, ops in paths.items():
            for m, op in ops.items():
                txt = p + " " + str((op or {}).get("summary") or "") + " " + str((op or {}).get("description") or "")
                if CH.search(txt):
                    params = [x.get("name") for x in (op or {}).get("parameters") or [] if isinstance(x, dict)]
                    print(f"   · {m.upper()} {p} · {str((op or {}).get('summary') or '')[:90]} · parâmetros {params[:12]}")
        defs = j.get("definitions") or (j.get("components") or {}).get("schemas") or {}
        for nome, d in defs.items():
            props = list(((d or {}).get("properties") or {}).keys())
            if any(re.search(r"operador|preven", k, re.I) for k in props):
                print(f"   📦 modelo {nome}: campos com operador → {[k for k in props if re.search(r'oper|preven|vend', k, re.I)]}")
