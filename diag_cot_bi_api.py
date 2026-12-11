"""Diagnóstico (só leitura, TI 11/12/2026): cotações das 8 lojas de 08/12 (e 09, 10/12) no BI 782403 × API do Movere (ConsultaOrcamentos status 5).
SÓ contagens (nunca nome nem telefone de cliente)."""
import os, re, httpx
from datetime import date
import conferir_vendas_movere as cv, movere_api as ma, ligacoes_lojas as ll
from varejo_filtros import LOJAS_VAREJO
DIAS = [date(2026, 12, 8), date(2026, 12, 9), date(2026, 12, 10)]
def tels(o):
    c = o.get("cliente") or {}
    out = set()
    for k in ("fonecelular", "fonecom"):
        out |= cv.chaves_tel(c.get(k))
    return out
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    api = {}
    for d in DIAS:
        for cod in LOJAS_VAREJO:
            for p in range(1, 50):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": cod, "emissaoInicial": d.isoformat(), "emissaoFinal": d.isoformat(), "status": 5, "pagina": p}))
                for x in l:
                    o = x.get("orcamento") or x
                    api[str(o.get("idcotacao"))] = {"o": o, "loja": LOJAS_VAREJO[cod], "dia": d}
                if len(l) < ma.POR_PAGINA: break
    print("API status 5:", {d.strftime('%d/%m'): sum(1 for v in api.values() if v['dia'] == d) for d in DIAS})
    print("   dia da criação = dia pedido:", sum(1 for v in api.values() if str(v["o"].get("dtcriacaocotacao") or "")[:10] == v["dia"].isoformat()), "de", len(api))
    print("   com fone celular/comercial:", sum(1 for v in api.values() if tels(v["o"])),
          "| ddd preenchido:", sum(1 for v in api.values() if (v["o"].get("cliente") or {}).get("ddd")),
          "| 10-11 dígitos no nome:", sum(1 for v in api.values() if re.search(r"(?<!\d)\d{10,11}(?!\d)", str((v["o"].get("cliente") or {}).get("nome") or ""))),
          "| 8+ dígitos na observação:", sum(1 for v in api.values() if re.search(r"\d{8,}", re.sub(r"[\s().-]", "", str(v["o"].get("observacao") or "")))),
          "| idclifor distintos:", len({str((v["o"].get("cliente") or {}).get("idclifor")) for v in api.values()}))
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    uris = {d: u for d in DIAS if (u := cv.elemento_dia(cli, tt, d))}
    bi = [c for c in ll.cotacoes(cv.relatorio(cli, tt, ll.REL_COT, None, ll.filtro_dias(list(uris.values())))) if c["loja"].upper() in ll.LOJAS_COTACAO_LOJA] if uris else []
    print("BI 782403 (8 lojas):", {d.strftime('%d/%m'): sum(1 for c in bi if c["data"] == d) for d in DIAS})
    comuns = [c for c in bi if c["cotacao"] in api]
    print("   no BI e na API (pelo nº):", len(comuns), "| só no BI:", len(bi) - len(comuns), "| só na API (dias do BI):",
          sum(1 for k, v in api.items() if v["dia"] in {c["data"] for c in bi} and k not in {c["cotacao"] for c in bi}))
    tel_ok = sum(1 for c in comuns if cv.chave_tel(c["telefone"]) and cv.chave_tel(c["telefone"]) in (tels(api[c["cotacao"]]["o"]) | cv.chaves_tel(re.findall(r"\d{10,11}", str((api[c["cotacao"]]["o"].get("cliente") or {}).get("nome") or "")) and re.findall(r"\d{10,11}", str((api[c["cotacao"]]["o"].get("cliente") or {}).get("nome") or ""))[0])))
    print("   telefone do BI achado na API (fone ou nome):", tel_ok, "| BI com telefone:", sum(1 for c in comuns if cv.chave_tel(c["telefone"])))
    print("   mesmo vendedor:", sum(1 for c in comuns if c["vendedor"].strip().upper() == str(api[c["cotacao"]]["o"].get("comercial", {}).get("nomevendedor") or "").strip().upper()),
          "| mesma loja:", sum(1 for c in comuns if c["loja"].upper() == api[c["cotacao"]]["loja"]),
          "| valor igual (±1 real):", sum(1 for c in comuns if abs(c["valor"] - float(api[c["cotacao"]]["o"].get("valortotalorcamento") or 0)) <= 1),
          "| valor = soma dos itens (±1):", sum(1 for c in comuns if abs(c["valor"] - sum(float(p.get("valortotalitem") or 0) for p in api[c["cotacao"]]["o"].get("produtos") or [])) <= 1),
          "| mesma medida:", sum(1 for c in comuns if c.get("medida") and c["medida"] == next((m for p in api[c["cotacao"]]["o"].get("produtos") or [] if (m := ll.medida_de(p.get("descricao")))), None)))
