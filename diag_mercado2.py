"""Diagnóstico (só leitura): formato do nº da cotação no relatório 782403 × idcotacao da API (só números de cotação, sem cliente)."""
import os, sys, re
from datetime import date, timedelta
import httpx
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inteligencia_mercado as im
ini, fim = date(2026, 11, 1), date(2026, 11, 10)
seg = {n: os.environ[n] for n in ("ANALYTICS_LOGIN", "ANALYTICS_SENHA")}
with httpx.Client(timeout=180) as cli:
    cot_tel, *_ = im.ler_analytics(cli, seg, ini, fim)
nums = {n for v in cot_tel.values() for _, n in v}
print("cotações no 782403:", len(nums), "exemplos:", sorted(nums)[:5], sorted(nums)[-5:])
os_ = im.ler_os(ini, fim + timedelta(days=30))
ap = {x["cot"] for x in os_ if x["cot"]}
print("idcotacao na API:", len(ap), "exemplos:", sorted(ap)[:5], sorted(ap)[-5:])
print("em comum:", len(nums & ap))
so = lambda s: {re.sub(r"\D", "", x).lstrip("0") for x in s}
print("em comum só dígitos:", len(so(nums) & so(ap)))
