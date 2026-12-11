"""Diagnóstico (só leitura, TI 11/12/2026): Rotina 11 · Relatório · Exibir = Cotação, 09/12 a 10/12. Mostra SÓ: endereço e chaves das respostas
(XHR) da tela, cabeçalhos da tabela e nº de linhas. NUNCA o conteúdo (nomes e telefones de clientes)."""
import asyncio, json
from playwright.async_api import async_playwright
import sync_televendas as st
def forma(v, d=0):
    if isinstance(v, dict): return {k: forma(w, d+1) for k, w in list(v.items())[:40]} if d < 3 else "dict"
    if isinstance(v, list): return [len(v), forma(v[0], d+1)] if v else []
    return type(v).__name__
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(accept_downloads=True)).new_page()
        respostas = []
        async def resp(r):
            if r.request.resource_type in ("xhr", "fetch"):
                try:
                    j = await r.json(); respostas.append((r.request.method, r.url.split("?")[0][-90:], r.request.post_data and r.request.post_data[:300], forma(j)))
                except Exception:
                    respostas.append((r.request.method, r.url.split("?")[0][-90:], None, "não-json"))
        pg.on("response", resp)
        for t in range(3):
            try:
                await st.login(pg); break
            except Exception as e:
                print("login falhou", t+1, type(e).__name__); await pg.wait_for_timeout(30000)
        await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/000/Rotina11.aspx", wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(4000)
        respostas.clear()
        abas = await pg.evaluate("() => [...document.querySelectorAll('a,li,span,div')].filter(e=>e.offsetParent && /^(Relatório|Gestão de Serviços|Acompanhamento de Call Center)$/.test(e.innerText.trim())).map(e=>e.tagName+':'+e.innerText.trim())")
        print("abas visíveis:", abas[:10])
        for t in ("Relatórios",):
            await pg.locator(f"text='{t}' >> visible=true").first.click(timeout=15000); await pg.wait_for_timeout(4000)
        respostas.clear()
        for id_, v in (("dpDataInicial", "09/12/2026"), ("dpDataFinal", "10/12/2026")):
            el = pg.locator(f"#{id_} >> visible=true").first; await el.click(); await el.fill(""); await el.type(v); await el.press("Tab")
        sels = await pg.evaluate("""() => [...document.querySelectorAll('select')].filter(s=>s.offsetParent || (s.previousElementSibling && s.previousElementSibling.offsetParent) || [...document.querySelectorAll('.select2-container')].some(c=>c.offsetParent && c.nextElementSibling===s)).map(s=>({id:s.id, nome:s.name, ng:s.getAttribute('ng-model'), vis:!!s.offsetParent, ops:[...s.options].map(o=>o.value+'='+o.text.trim())}))""")
        print("CAIXAS com Cotação:", sels)
        ok = await pg.evaluate("""() => { const c=[...document.querySelectorAll('.select2-container')].filter(e=>e.offsetParent && /OS n/.test(e.innerText))[0]; const s=c && (c.nextElementSibling && c.nextElementSibling.tagName==='SELECT' ? c.nextElementSibling : document.getElementById(c.id.replace('s2id_',''))); if(!s) return 'sem caixa';
            const o=[...s.options].find(o=>/Cota/i.test(o.text)); if(!o) return 'sem opção: '+[...s.options].map(o=>o.text).join('|'); s.value=o.value;
            if (window.jQuery) { try { jQuery(s).select2('val', o.value); } catch(e){}; jQuery(s).trigger('change'); } else s.dispatchEvent(new Event('change',{bubbles:true}));
            return 'ok '+s.id+' '+o.value; }""")
        print("Cotação escolhida:", ok)
        await pg.wait_for_timeout(1500)
        print("caixas visíveis:", await pg.evaluate("() => [...document.querySelectorAll('.select2-container')].filter(e=>e.offsetParent).map(e=>e.innerText.trim().slice(0,40))"))
        import pdfplumber, re
        variantes = [
            ("cotacao", False, 0),
        ]
        for cons, so, sit in variantes:
            corpo = {"dadosParaEmissao": {"CodigoDoVendedor": "", "CodigoDaLoja": "", "DataEmissaoFinal": "10/12/2026", "DataEmissaoInicial": "09/12/2026",
                     "ConsiderarOrdensDeServicos": cons, "ExibeSomenteCotacoes": so, "CodigoSituacaoCotacao": sit, "TipoDeEstagioFunilDeVendas": 0}}
            try:
                r = await pg.request.post(f"{st.MOVERE_BASE}/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup/Emitir", data=json.dumps(corpo),
                                          headers={"Content-Type": "application/json;charset=UTF-8"}, timeout=180000)
                em = (await r.text())[:120]
                r2 = await pg.request.get(f"{st.MOVERE_BASE}/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup/Baixar", timeout=180000)
                corpo_pdf = await r2.body()
                print("VARIANTE", cons, so, sit, "| emitir:", r.status, em.replace(chr(10)," ")[:80], "| baixar:", r2.status, r2.headers.get("content-type"), len(corpo_pdf))
                if corpo_pdf[:4] == b"%PDF":
                    open("/tmp/r.pdf", "wb").write(corpo_pdf)
                    with pdfplumber.open("/tmp/r.pdf") as pdf:
                        txt = [l for p in pdf.pages for l in (p.extract_text() or "").splitlines()]
                    with pdfplumber.open("/tmp/r.pdf") as pdf:
                        ws = pdf.pages[0].extract_words()
                        print("   CABX (só o cabeçalho):", [(w["text"], round(w["x0"])) for w in ws if w["text"] in ("Loja","O.S","Data/Hora","Cliente","Placa","Veículo","Situação","Vendedor","Valor","Total","Telefone","Fone")])
                    datas = [l for l in txt if re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", l)]
                    outras = [l for l in txt if l not in datas]
                    print("   SÓ CONTAGENS: linhas com O.S", len(datas), "| outras linhas", len(outras),
                          "| com 10-11 dígitos seguidos", sum(1 for l in datas if re.search(r"(?<!\d)\d{10,11}(?!\d)", l)),
                          "| com (DD) 9XXXX-XXXX", sum(1 for l in datas if re.search(r"\(\d{2}\)\s?\d{4,5}-?\d{4}", l)),
                          "| com 8-9 dígitos seguidos", sum(1 for l in datas if re.search(r"(?<!\d)\d{8,9}(?!\d)", l)),
                          "| situações (palavras do cabeçalho de situação):", {k: sum(1 for l in datas if k in l) for k in ("Cotação","Cotacao","Aberta","Faturada","Cancelada","Estoquista")})
                    cab = [l for l in txt if re.search(r"Quantidade|Loja O|Cota|Telefone|Fone", l) and not re.search(r"\d{6,}|\d{4}-\d{4}", l)]
                    print("   páginas", len(txt), "|", cab[:6])
                    dados = [l for l in txt if re.search(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", l)]
                    print("   linhas de O.S:", len(dados), "| começam com nome de loja:", sorted({l.split()[0] for l in dados})[:15],
                          "| com fone:", sum(1 for l in dados if re.search(r"\(?\d{2}\)?\s?9?\d{4}-?\d{4}", l)),
                          "| situações:", sorted({w for l in dados for w in l.split() if w.isupper() and len(w) > 4 and w in ("COTACAO","COTAÇÃO","ABERTA","FATURADA","ESTOQUISTA","CAIXA","BLOQUEADO","CANCELADA")}))
            except Exception as e:
                print("VARIANTE", cons, so, sit, "erro", type(e).__name__, str(e)[:150])
        await b.close()
asyncio.run(main())
