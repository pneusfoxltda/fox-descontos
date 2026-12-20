"""Diagnóstico (só leitura, TI 20/12/2026): nº das cotações de 2 vendedores que o sistema não reconheceu na loja
(Vithoria na C.AUTO PVH e Julio Francisco na MATRIZ), para o TI achar e mudar para a loja certa no Movere.
Procura nas 8 lojas, de 01/12 a hoje: cotação aberta (status 5) e cotação que já virou O.S. (status 1 e 2).
Imprime SÓ: loja, nº da cotação, dia, situação, nº da O.S., valor e o 1º nome do vendedor (nada de cliente)."""
import re, unicodedata, httpx
from datetime import date
import movere_api as ma
LOJAS = {"1": "MATRIZ", "5": "JI-PARANA", "6": "CACOAL", "8": "C.AUTO PVH", "9": "C.AUTO VLH", "11": "ARIQUEMES", "101": "XAPURI", "201": "PARINTINS"}
ALVOS = {"VITHORIA": ["VITHORIA", "LOYSE"], "JULIO FRANCISCO": ["JULIO", "FRANCISCO", "CRUZ"]}
norm = lambda t: unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().upper()
def dia(o):
    for k in ("dtcriacaocotacao", "datacriacaocotacao", "dataemissao", "datacriacao", "datacricaoos", "dataemissaonf"):
        v = o.get(k)
        if v: return str(v)[:10]
    return "?"
achou = {a: [] for a in ALVOS}
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    for cod, loja in LOJAS.items():
        for status in (5, 1, 2):
            for p in range(1, 400):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": cod, "emissaoInicial": "2026-12-01",
                                     "emissaoFinal": date.today().isoformat(), "status": status, "pagina": p}))
                for x in l:
                    o = x.get("orcamento") or x
                    vend = norm((o.get("comercial") or {}).get("nomevendedor"))
                    for a, partes in ALVOS.items():
                        if all(pt in vend for pt in partes):
                            achou[a].append((loja, str(o.get("idcotacao") or ""), dia(o),
                                             {5: "cotação aberta", 1: "virou O.S. (aberta)", 2: "virou O.S. com nota"}[status],
                                             str(o.get("idorcamento") or "") if status != 5 else "", float(o.get("valortotalorcamento") or 0)))
                if len(l) < ma.POR_PAGINA:
                    break
for a, l in achou.items():
    print(f"\n=== {a}: {len(l)} cotação(ões) desde 01/12 ===")
    print("LOJA | Nº COTAÇÃO | DIA | SITUAÇÃO | Nº O.S. | VALOR")
    for x in sorted(l, key=lambda x: (x[0], x[2], x[1])):
        print(" | ".join([x[0], x[1], x[2], x[3], x[4] or "-", f"R$ {x[5]:,.2f}"]))
