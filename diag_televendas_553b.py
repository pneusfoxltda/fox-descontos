"""Diagnóstico 4 (só leitura): o nº da COTAÇÃO também repete entre lojas? Só contagens."""
from datetime import date
import httpx
import movere_api as ma
with httpx.Client(timeout=120) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    os_ = []
    for st in (2, 1):
        os_ += ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", date(2026, 9, 1), date(2026, 11, 30), {"status": st}, lojas_=lojas)
cot, osn = {}, {}
for x in os_:
    o = x.get("orcamento") or x
    l = str(x.get("_loja"))
    if o.get("idcotacao"):
        cot.setdefault(str(o["idcotacao"]), set()).add(l)
    if o.get("idorcamento"):
        osn.setdefault(str(o["idorcamento"]), set()).add(l)
print(f"cotações: {len(cot)} números · em mais de 1 loja: {sum(1 for v in cot.values() if len(v) > 1)}")
print(f"O.S.: {len(osn)} números · em mais de 1 loja: {sum(1 for v in osn.values() if len(v) > 1)}")
from collections import Counter
print("lojas que repetem O.S.:", Counter(tuple(sorted(v)) for v in osn.values() if len(v) > 1).most_common(8))
