"""Diagnóstico (só leitura): rotas do Swagger do Movere sobre cotação/orçamento e os campos de telefone delas."""
import re, httpx
import movere_api as ma
with httpx.Client(timeout=120) as cli:
    for doc in ("movere-api", "movere-inteligente"):
        j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
        defs = j.get("definitions") or {}
        def campos(ref, vistos=()):
            nome = ref.split("/")[-1]
            if nome in vistos or nome not in defs: return []
            out = []
            for k, v in (defs[nome].get("properties") or {}).items():
                out.append(k)
                r = v.get("$ref") or (v.get("items") or {}).get("$ref")
                if r: out += [k + "." + x for x in campos(r, vistos + (nome,))]
            return out
        for rota, ops in (j.get("paths") or {}).items():
            if not re.search(r"cota|orcam|pre.?venda|atendimento|funil|lead|contato", rota, re.I): continue
            for met, op in ops.items():
                params = [p.get("name") for p in op.get("parameters") or []]
                ref = ""
                for cod, r in (op.get("responses") or {}).items():
                    sch = r.get("schema") or {}
                    ref = sch.get("$ref") or (sch.get("items") or {}).get("$ref") or ref
                cs = campos(ref) if ref else []
                fones = [c for c in cs if re.search(r"fone|telefone|celular|whats|contato", c, re.I)]
                print(f"{doc} {met.upper()} {rota} | params: {params[:12]} | campos: {len(cs)} | telefone: {fones[:15]}")
