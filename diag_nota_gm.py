"""Diag 95 (só leitura): o que é a nota 16071 de Guajará-Mirim (11/12/2026). Sem nome/telefone do cliente."""
import httpx, json
from datetime import date
import movere_api as ma
with httpx.Client(timeout=180) as cli:
    tok = ma.login(cli); cod = ma.codigo_gm(cli, tok)
    notas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", date(2026, 12, 11), date(2026, 12, 11), lojas_=[cod])
for x in notas:
    nf = x.get("NF") or x
    if "16071" not in json.dumps({k: nf.get(k) for k in nf if k not in ("Cliente",)})[:3000]:
        continue
    cm = nf.get("Comercial") or {}
    print("campos da nota:", {k: nf.get(k) for k in nf if not isinstance(nf.get(k), (dict, list)) and k.lower() not in ("chave", "chavenfe")})
    print("comercial:", {k: v for k, v in cm.items() if not isinstance(v, (dict, list))})
    print("nfe:", {k: v for k, v in (nf.get("NFe") or {}).items() if not isinstance(v, (dict, list)) and "chave" not in k.lower()})
    print("cancelamento:", nf.get("Cancelamento"))
    for p in nf.get("Produtos") or []:
        print("   produto:", {k: p.get(k) for k in ("codigo", "descricao", "quantidade", "valorunitario", "valortotalitem", "cfop") if k in p})
