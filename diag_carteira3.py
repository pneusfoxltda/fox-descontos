"""Diagnóstico SÓ LEITURA (parte 86): como paginar /api/Clientes, onde estão vendedores e potencial.
Só contagens e nomes de campos/endereços. Nada de cliente."""
import re
import httpx
import movere_api as ma


def main():
    with httpx.Client(timeout=300) as cli:
        for doc in ("movere-api", "movere-inteligente"):
            sw = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
            for c, ops in (sw.get("paths") or {}).items():
                if re.search(r"client|vendedor|potenc|carteir|funcion|represent|usuario", c, re.I):
                    for m, op in ops.items():
                        print(f"🔎 [{doc}] {m.upper()} {c} · {', '.join(str(p.get('name')) + ('*' if p.get('required') else '') for p in op.get('parameters') or [])}")
            defs = sw.get("definitions") or {}
            pot = sorted({f"{n}.{k}" for n, d in defs.items() for k in (d.get("properties") or {}) if re.search(r"potenc|vendedor1|vendedor_1|complement", k, re.I)})
            print(f"   [{doc}] campos com potencial/complementar/vendedor1: {pot or 'NENHUM'}")
        tok = ma.login(cli)
        for params in ({"pagina": 1}, {"pagina": 2}, {"pagina": 0}, {"pagina": 2, "somenteModificados": "false"},
                       {"pagina": 1, "somenteModificados": "false"}, {"pagina": 50, "somenteModificados": "false"},
                       {"pagina": 2, "integraComAppVendaExterna": "false"}, {"pagina": 2, "integraComAppVendaExterna": "true"}):
            try:
                l = ma._lista(ma._get(cli, tok, "/api/Clientes", params))
                cods = [x.get("codigoCliente") for x in l]
                print(f"📥 {params}: {len(l)} · códigos {min(cods) if cods else '-'}..{max(cods) if cods else '-'}")
            except Exception as e:
                print(f"⚠️ {params}: {type(e).__name__} {str(e)[:120]}")
        for rota in ("/api/Vendedores", "/api/Funcionarios", "/api/Usuarios"):
            for params in ({}, {"pagina": 1}):
                try:
                    r = ma._get(cli, tok, rota, params)
                    l = ma._lista(r)
                    print(f"👔 {rota} {params}: {len(l)} · campos {sorted({k for x in l[:20] if isinstance(x, dict) for k in x})}")
                except Exception as e:
                    print(f"⚠️ {rota} {params}: {type(e).__name__} {str(e)[:100]}")


if __name__ == "__main__":
    main()
