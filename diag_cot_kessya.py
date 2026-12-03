"""Diagnóstico (só leitura): as cotações da loja feitas pela KESSYA DIAS MARQUES (24/11 e 02/12).
Mostra só nº da cotação, dia, loja, operador, vendedor e valor (sem cliente nem telefone: o registro é público)."""
import os
from datetime import date
import httpx
import ligacoes_lojas as ll
cv = ll.cv
cli = httpx.Client(timeout=180, follow_redirects=True)
tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
dias = [date(2026, 11, 24), date(2026, 12, 2)]
uris = [u for d in dias if (u := cv.elemento_dia(cli, tt, d))]
cots = ll.cotacoes(cv.relatorio(cli, tt, ll.REL_COT, None, ll.filtro_dias(uris)))
print(f"cotações lidas: {len(cots)}")
for c in cots:
    if "KESSYA" in (c.get("vendedor") or "").upper() or "KESSYA" in (c.get("operador") or "").upper():
        print(f"COT {c['cotacao']} · {c['data'].strftime('%d/%m/%Y')} · loja {c['loja']} · operador '{c['operador']}' · vendedor '{c['vendedor']}' · R$ {c['valor']:.2f}")
