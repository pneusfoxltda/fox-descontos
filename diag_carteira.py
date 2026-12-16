"""Diagnóstico SÓ LEITURA: a API do Movere tem a carteira de clientes (rotina 718)?
Procura no Swagger endereços de carteira/cliente/vendedor e confere quais campos a lista de clientes traz.
Registro público: só nomes de endereços, nomes de campos e contagens. Nunca nome, telefone ou documento de cliente."""
import re
import httpx
import movere_api as ma

PROCURAR = re.compile(r"carteir|client|clifor|vendedor|represent|responsav|promotor|consultor|rota|regiao|agenda", re.I)
VEND = re.compile(r"vendedor|represent|carteir|responsav|promotor|consultor|operador|funcionario|regiao|rota", re.I)


def main():
    if not ma.configurada():
        print("❌ Faltam os segredos MOVERE_API_*"); return 1
    with httpx.Client(timeout=180) as cli:
        rotas_cli = []
        for doc in ("movere-api", "movere-inteligente"):
            try:
                j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
            except Exception as e:
                print(f"⚠️ Swagger {doc}: {type(e).__name__}"); continue
            paths = j.get("paths") or {}
            defs = j.get("definitions") or (j.get("components") or {}).get("schemas") or {}

            def campos(ref, nivel=0):
                d = defs.get(str(ref).split("/")[-1]) or {}
                out = []
                for k, v in (d.get("properties") or {}).items():
                    out.append(k)
                    r2 = v.get("$ref") or (v.get("items") or {}).get("$ref")
                    if r2 and nivel < 2:
                        out += [f"{k}.{x}" for x in campos(r2, nivel + 1)]
                return out
            print(f"\n🗺️ Swagger {doc}: {len(paths)} endereços")
            achou = [c for c in sorted(paths) if PROCURAR.search(c)]
            print(f"   com carteira/cliente/vendedor no nome: {len(achou)}")
            for c in achou:
                for m, op in (paths[c] or {}).items():
                    params = [f"{x.get('name')}{'*' if x.get('required') else ''}" for x in (op.get("parameters") or [])]
                    resp = ((op.get("responses") or {}).get("200") or {}).get("schema") or {}
                    ref = resp.get("$ref") or (resp.get("items") or {}).get("$ref")
                    cps = campos(ref) if ref else []
                    print(f"\n   🔎 {m.upper()} {c}\n      parâmetros: {', '.join(params) or '(nenhum)'}")
                    if op.get("summary"):
                        print(f"      resumo: {str(op['summary'])[:200]}")
                    if cps:
                        print(f"      campos ({len(cps)}): {', '.join(cps[:120])}")
                        v = [x for x in cps if VEND.search(x)]
                        print(f"      ⭐ campos de vendedor/carteira: {', '.join(v) or 'NENHUM'}")
                    if m.lower() == "get" and re.search(r"client|carteir", c, re.I) and "{" not in c:
                        rotas_cli.append((c, [x.get("name") for x in (op.get("parameters") or []) if x.get("required")]))
            # Qualquer campo de carteira em qualquer resposta
            todos = {k for d in defs.values() for k in (d.get("properties") or {}) if re.search(r"carteir", k, re.I)}
            print(f"\n   campos com 'carteira' em qualquer modelo do {doc}: {sorted(todos) or 'NENHUM'}")

        tok = ma.login(cli)
        print(f"\n🔐 Login na API: ok")
        for rota, obrig in rotas_cli[:12]:
            if obrig and set(obrig) - {"pagina"}:
                print(f"\n   ⏭️ {rota}: pede {obrig}, não testado"); continue
            try:
                lst = ma._lista(ma._get(cli, tok, rota, {"pagina": 1}))
            except Exception as e:
                print(f"\n   ⚠️ {rota}: {type(e).__name__} {str(e)[:80]}"); continue
            chaves = sorted({k for x in lst[:100] if isinstance(x, dict) for k in x})
            print(f"\n   📥 {rota} (página 1): {len(lst)} registros · campos: {', '.join(chaves)}")
            for k in [k for k in chaves if VEND.search(k)]:
                cheios = sum(1 for x in lst if str(x.get(k) or "").strip() not in ("", "0", "None"))
                print(f"      ⭐ {k}: preenchido em {cheios} de {len(lst)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
