"""Diagnóstico (só leitura): leitura do PDF da Rotina 11 pelo cotacoes_movere. SÓ contagens."""
import re, httpx
from datetime import date
import cotacoes_movere as cm, movere_api as ma
r11 = cm.rotina11(date(2026, 12, 8), date(2026, 12, 8))
print("chaves:", len(r11), "| só números:", sum(1 for k in r11 if k.isdigit()), "| tamanhos das chaves:", sorted({len(k) for k in r11}))
print("textos vazios:", sum(1 for v in r11.values() if not v), "| com telefone:", sum(1 for v in r11.values() if cm.telefone_texto(v)),
      "| tamanho médio do texto:", round(sum(len(v) for v in r11.values()) / max(1, len(r11)), 1),
      "| textos com 10+ dígitos:", sum(1 for v in r11.values() if len(re.sub(r"\D", "", v)) >= 10))
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    api = cm.cotacoes_api(cli, tok, [date(2026, 12, 8)])[date(2026, 12, 8)]
print("API:", len(api), "| chaves da API no PDF:", sum(1 for k in api if k in r11))
