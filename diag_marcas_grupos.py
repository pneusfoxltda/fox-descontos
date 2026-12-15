"""Diagnóstico (só leitura): marcas dos itens de cada grupo PS/LT da família PASSEIO BRIDGESTONE (cadastro /api/Itens)."""
import collections
from concurrent.futures import ThreadPoolExecutor
import httpx
import movere_api as ma
GR = {"20151": "PS 14", "20152": "PS 15-16", "20154": "PS 17-18", "20153": "PS 19+", "20155": "LT 14", "20156": "LT 15", "20157": "LT 16", "20158": "LT 17-18", "20164": "LT 19+"}
with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli)
    pag = lambda p: ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
    c = collections.defaultdict(collections.Counter); ex = collections.defaultdict(list); p = 1
    with ThreadPoolExecutor(8) as e:
        while p < 3000:
            ls = list(e.map(pag, range(p, p + 8))); p += 8
            for l in ls:
                for x in l:
                    g = str(x.get("codigoGrupoDeItens"))
                    if g in GR:
                        c[g][str(x.get("marca") or "").strip()] += 1
                        if len(ex[g]) < 4: ex[g].append(str(x.get("descricao") or "")[:55])
            if any(not l for l in ls): break
    for g, n in GR.items():
        print(f"GRUPO {n}: marcas {dict(c[g])} · ex: {ex[g]}")
