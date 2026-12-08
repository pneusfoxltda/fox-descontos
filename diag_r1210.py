"""Diagnóstico (só leitura): como era a lista de itens da API (R1210 · Itens Participantes) quando só vinham os pneus de carro.
Compara a lista guardada (varejo_cadastro_carro.json, ~3.123 códigos de 01/12/2026) com o que a API devolve hoje, campo por campo
(família, grupo, marca, segmento, tipo…). Só imprime nomes de campos, códigos e contagens: nada de cliente."""
import json, os, sys
from collections import Counter, defaultdict
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import movere_api as ma

ref = set(json.load(open("varejo_cadastro_carro.json"))["itens"])
itens = []
with httpx.Client(timeout=240) as c:
    tok = ma.login(c)
    vistos = set()
    for p in range(1, 3000):
        l = ma._lista(ma._get(c, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
        novos = [x for x in l if str(x.get("codigoItem")) not in vistos]
        if not novos:
            break
        for x in novos:
            vistos.add(str(x.get("codigoItem")))
        itens += novos
print(f"API hoje: {len(itens)} itens · lista guardada: {len(ref)} · guardados que ainda vêm: {sum(1 for x in itens if str(x.get('codigoItem')) in ref)}")


def plano(d, pre=""):
    for k, v in (d or {}).items():
        if isinstance(v, dict):
            yield from plano(v, pre + k + ".")
        elif not isinstance(v, list):
            yield pre + k, v


if itens:
    print("CAMPOS:", ", ".join(sorted(k for k, _ in plano(itens[0]))))
dentro, fora = defaultdict(Counter), defaultdict(Counter)
for x in itens:
    alvo = dentro if str(x.get("codigoItem")) in ref else fora
    for k, v in plano(x):
        if v is None or isinstance(v, (int, float)) and not isinstance(v, bool) and "id" not in k.lower() and "cod" not in k.lower():
            continue
        alvo[k][str(v)[:40]] += 1
for k in sorted(dentro):
    vs = dentro[k]
    if not (1 <= len(vs) <= 40) or "descri" in k.lower() or "nome" in k.lower() and len(vs) > 40:
        continue
    print(f"\n== {k}: {len(vs)} valores nos pneus de carro (lista guardada) ==")
    for v, n in vs.most_common(40):
        print(f"   {v!r}: {n} na lista · {fora[k].get(v, 0)} fora da lista")
    so_fora = [(v, n) for v, n in fora[k].most_common() if v not in vs][:15]
    if so_fora:
        print("   só FORA da lista:", "; ".join(f"{v!r} {n}" for v, n in so_fora))
