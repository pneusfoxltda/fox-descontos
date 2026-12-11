"""Diagnóstico (só leitura, TI 11/12/2026): Rotina 11 (Cotação, PDF) de 08/12 × BI 782403 e × API. SÓ contagens."""
import asyncio, json, os, re, httpx
from datetime import date
from playwright.async_api import async_playwright
import pdfplumber
import sync_televendas as st, conferir_vendas_movere as cv, movere_api as ma, ligacoes_lojas as ll
from varejo_filtros import LOJAS_VAREJO
LOJAS = sorted({"MATRIZ", "C.AUTO PVH", "C.AUTO VLH", "ARIQUEMES", "JI-PARANA", "CACOAL", "PARINTINS", "XAPURI", "ATACADO", "FOX-GM", "MANAUS", "RECAP-PVH", "RECAP-VLH"}, key=len, reverse=True)
RX = re.compile(r"^(" + "|".join(re.escape(l) for l in LOJAS) + r")\s*(\d+)\s+(\d{2}/\d{2}/\d{4}) (\d{2}:\d{2})\s+(.*)$")
async def pdf_r11(ini, fim):
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await (await b.new_context()).new_page()
        for t in range(3):
            try: await st.login(pg); break
            except Exception as e: print("login falhou", t + 1, type(e).__name__); await pg.wait_for_timeout(20000)
        await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/000/Rotina11.aspx", wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(3000)
        corpo = {"dadosParaEmissao": {"CodigoDoVendedor": "", "CodigoDaLoja": "", "DataEmissaoFinal": fim, "DataEmissaoInicial": ini,
                 "ConsiderarOrdensDeServicos": "cotacao", "ExibeSomenteCotacoes": False, "CodigoSituacaoCotacao": 0, "TipoDeEstagioFunilDeVendas": 0}}
        r = await pg.request.post(f"{st.MOVERE_BASE}/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup/Emitir", data=json.dumps(corpo),
                                  headers={"Content-Type": "application/json;charset=UTF-8"}, timeout=300000)
        print("emitir", r.status, (await r.text())[:40])
        r2 = await pg.request.get(f"{st.MOVERE_BASE}/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup/Baixar", timeout=300000)
        open("/tmp/r11.pdf", "wb").write(await r2.body()); await b.close()
    with pdfplumber.open("/tmp/r11.pdf") as pdf:
        global COLS
        COLS = []
        for pg_ in pdf.pages:
            ws = pg_.extract_words(keep_blank_chars=False)
            cab = {w["text"]: w["x0"] for w in ws if w["text"] in ("Cliente", "Placa", "Veículo", "Situação", "Vendedor", "Valor")}
            if "Cliente" in cab and "Placa" in cab:
                linhas_ = {}
                for w in ws:
                    linhas_.setdefault(round(w["top"]), []).append(w)
                for top, ws_ in linhas_.items():
                    cli_ = " ".join(w["text"] for w in sorted(ws_, key=lambda w: w["x0"]) if cab["Cliente"] - 2 <= w["x0"] < cab["Placa"] - 2)
                    num = next((re.sub(r"\D", "", w["text"]) for w in ws_ if w["x0"] < cab["Cliente"] - 50 and re.search(r"\d{5,}", w["text"])), None)
                    if num: COLS.append((num, cli_))
        return [l for pg_ in pdf.pages for l in (pg_.extract_text() or "").splitlines()]
txt = asyncio.run(pdf_r11("08/12/2026", "08/12/2026"))
linhas = [m for l in txt if (m := RX.match(l))]
print("linhas do PDF:", len(txt), "| linhas de cotação reconhecidas:", len(linhas), "| com data e hora mas não reconhecidas:", sum(1 for l in txt if re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", l) and not RX.match(l)))
print("   por loja:", {l: sum(1 for m in linhas if m.group(1) == l) for l in LOJAS})
r11 = {}
for m in linhas:
    resto = m.group(5)
    fones = re.findall(r"(?<!\d)\d{10,11}(?!\d)", resto)
    r11[m.group(2)] = {"loja": m.group(1), "tel": cv.chave_tel(fones[0]) if fones else "", "dia": m.group(3)}
print("   com telefone (10-11 dígitos):", sum(1 for v in r11.values() if v["tel"]), "| dias:", sorted({v["dia"] for v in r11.values()}))
def classe(t):
    d = re.sub(r"\D", "", t)
    if re.search(r"(?<!\d)\d{10,11}(?!\d)", t): return "10-11 seguidos"
    if 10 <= len(d) <= 13: return f"{len(d)} dígitos com separador"
    if 8 <= len(d) <= 9: return f"{len(d)} dígitos"
    if d: return f"{len(d)} dígitos (curto)"
    return "sem número"
print("COLUNA CLIENTE por coluna (x):", len(COLS), "linhas")
cl = {}
for n, t in COLS: cl[classe(t)] = cl.get(classe(t), 0) + 1
print("   classes:", cl)
cols = dict(COLS)
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    api = {}
    for cod in LOJAS_VAREJO:
        for p in range(1, 50):
            l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": cod, "emissaoInicial": "2026-12-08", "emissaoFinal": "2026-12-08", "status": 5, "pagina": p}))
            for x in l:
                o = x.get("orcamento") or x; api[str(o.get("idcotacao"))] = o
            if len(l) < ma.POR_PAGINA: break
    print("API 08/12:", len(api), "| nº da Rotina 11 que é idcotacao da API:", sum(1 for k in r11 if k in api))
    tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
    u = cv.elemento_dia(cli, tt, date(2026, 12, 8))
    bi = [c for c in ll.cotacoes(cv.relatorio(cli, tt, ll.REL_COT, None, ll.filtro_dias([u]))) if c["loja"].upper() in ll.LOJAS_COTACAO_LOJA]
    print("BI 08/12 (8 lojas):", len(bi), "| nº do BI na Rotina 11:", sum(1 for c in bi if c["cotacao"] in r11),
          "| mesmo telefone (8 dígitos):", sum(1 for c in bi if c["cotacao"] in r11 and r11[c["cotacao"]]["tel"] and r11[c["cotacao"]]["tel"] == cv.chave_tel(c["telefone"])),
          "| Rotina 11 sem telefone e BI com:", sum(1 for c in bi if c["cotacao"] in r11 and not r11[c["cotacao"]]["tel"] and cv.chave_tel(c["telefone"])),
          "| BI sem telefone:", sum(1 for c in bi if not cv.chave_tel(c["telefone"])))
    sem = [c for c in bi if c["cotacao"] in r11 and not r11[c["cotacao"]]["tel"]]
    cs = {}
    for c in sem: cs[classe(cols.get(c["cotacao"], ""))] = cs.get(classe(cols.get(c["cotacao"], "")), 0) + 1
    print("   dos BI-com-telefone e Rotina 11 sem: classe da coluna Cliente:", cs,
          "| telefone do BI nos dígitos da coluna:", sum(1 for c in sem if cv.chave_tel(c["telefone"]) and cv.chave_tel(c["telefone"]) in re.sub(r"\D", "", cols.get(c["cotacao"], ""))),
          "| telefone do BI no cadastro da API:", sum(1 for c in sem if c["cotacao"] in api and cv.chave_tel(c["telefone"]) in (cv.chaves_tel((api[c["cotacao"]].get("cliente") or {}).get("fonecelular")) | cv.chaves_tel((api[c["cotacao"]].get("cliente") or {}).get("fonecom")))))
    pela_col = sum(1 for c in bi if c["cotacao"] in cols and cv.chave_tel(c["telefone"]) and cv.chave_tel(c["telefone"]) == cv.chave_tel(re.sub(r"\D", "", cols[c["cotacao"]])[-11:]))
    print("   telefone pela coluna Cliente (todos os dígitos, últimos 8) = BI:", pela_col, "de", sum(1 for c in bi if c["cotacao"] in cols))
    r11_8 = {k for k, v in r11.items() if v["loja"] in ll.LOJAS_COTACAO_LOJA}
    print("Rotina 11 (8 lojas):", len(r11_8), "| fora do BI:", len(r11_8 - {c["cotacao"] for c in bi}))
