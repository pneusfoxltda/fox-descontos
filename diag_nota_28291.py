"""Diagnóstico (só leitura): a nota 28291 (ARIQUEMES, 04/11) e as notas de nov com 'VENDA' que não são venda comum."""
from datetime import date
import httpx, movere_api as ma
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    ns = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", date(2026, 11, 1), date(2026, 11, 30))
for x in ns:
    nf = x.get("NF") or x
    d = str(nf.get("descricaoentradaesaida") or "")
    if str(nf.get("idnotafiscal")) == "28291" and str(x.get("_loja")) == "11":
        print("NOTA 28291:", d, "| CFOP/ids:", {k: nf.get(k) for k in ("identradasaida", "idtipoentradasaida", "idserie", "origem", "valortotalnota")},
              "| O.S.", (nf.get("Comercial") or {}).get("idorcamento"))
    if "VENDA" in d.upper() and d.upper() != "VENDA DE MERCADORIA ADQUIRIDA DE TERCEIROS" and "DEVOLU" not in d.upper():
        print("outra 'venda':", x.get("_loja"), nf.get("idnotafiscal"), nf.get("dtaemissao", "")[:10], d, nf.get("valortotalnota"),
              "O.S.", (nf.get("Comercial") or {}).get("idorcamento"), "tipo", nf.get("idtipoentradasaida"))
