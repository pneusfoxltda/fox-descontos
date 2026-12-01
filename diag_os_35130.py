"""Diagnóstico (só leitura): a O.S. 35130 (ARIQUEMES) na ConsultaOrcamentos: operador, cotação, loja, datas, vendedor. Sem cliente."""
from datetime import date
import json, httpx, movere_api as ma
from televendas_config import OPERADORES
nomes = {o["codigo"]: o["nome"] for o in OPERADORES}
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    os_ = ma.buscar_paralelo(cli, tok, "/api/ConsultaOrcamentos", date(2026, 9, 1), date(2026, 11, 30), {"status": 2}, lojas_=[11, 4])
for x in os_:
    o = x.get("orcamento") or x
    if str(o.get("idorcamento")) == "35130":
        cm = o.get("comercial") or {}
        print("loja", x.get("_loja"), "· O.S.", o.get("idorcamento"), "· cotação", o.get("idcotacao"),
              "· operador", cm.get("idoperador"), nomes.get(str(cm.get("idoperador")), "?"),
              "· campos comercial:", json.dumps({k: v for k, v in cm.items() if "nome" not in k.lower() or "vend" in k.lower() or "oper" in k.lower()}, ensure_ascii=False)[:500])
        print("   chaves do orçamento:", sorted(o.keys()))
