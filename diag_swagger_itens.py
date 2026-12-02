"""Diagnóstico (só leitura): parâmetros das rotas de itens/estoque/preços no Swagger do Movere."""
import json, httpx
BASE = "https://api.moveresoftware.com"
for doc in ("movere-api", "movere-inteligente"):
    j = httpx.get(f"{BASE}/swagger/docs/{doc}", timeout=60).json()
    defs = j.get("definitions", {})
    for p, ops in sorted(j.get("paths", {}).items()):
        if not any(k in p.lower() for k in ("iten", "estoque", "preco", "familia", "grupo", "linha", "estrutura")):
            continue
        for met, op in ops.items():
            if not isinstance(op, dict):
                continue
            print(f"\n[{doc}] {met.upper()} {p} · {op.get('summary') or ''}")
            for q in op.get("parameters", []):
                print(f"   - {q.get('name')} ({q.get('in')}, {q.get('type') or (q.get('schema') or {}).get('$ref','')}, "
                      f"obrigatório={q.get('required')}) {q.get('description') or ''}")
