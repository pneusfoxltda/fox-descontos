"""Diagnóstico (só leitura): nomes das famílias, linhas e grupos de itens da API (para a R1210). Só códigos e nomes de cadastro."""
import json, os, sys
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import movere_api as ma
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    r = ma._get(c, tok, "/api/EstruturasDeItens", {})
    txt = json.dumps(r, ensure_ascii=False)
    print("TAMANHO", len(txt))
    print(txt[:12000])
