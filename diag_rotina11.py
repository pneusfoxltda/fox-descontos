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
        ctx = pg.context
        novas = []
        ctx.on("page", lambda np: novas.append(np))
        baixados = []
        pg.on("download", lambda d: baixados.append(d))
        await pg.wait_for_timeout(1000)
        bt = pg.locator("input[type=button][value='Executar']:visible, button:has-text('Executar'):visible, a:has-text('Executar'):visible").first
        print("botão Executar:", await bt.count())
        await bt.click()
        await pg.wait_for_timeout(20000)
        for r in respostas: print("XHR", r[0], r[1], "| corpo:", (r[2] or "")[:300].replace("\n", " "), "|", str(r[3])[:900])
        for np in novas:
            try:
                await np.wait_for_load_state("domcontentloaded", timeout=60000)
                print("NOVA JANELA", np.url.split("?")[0][-100:])
                hh = await np.evaluate("() => [...document.querySelectorAll('table')].map(t => ({cab: [...t.querySelectorAll('th')].map(x=>x.innerText.trim()).slice(0,30), linhas: t.querySelectorAll('tr').length}))")
                print("  tabelas:", str(hh)[:1500])
            except Exception as e:
                print("NOVA JANELA erro", type(e).__name__)
        for d in baixados:
            print("DOWNLOAD", d.suggested_filename, "de", d.url.split("?")[0][-100:])
            cam = "/tmp/rel11.pdf"; await d.save_as(cam)
            import pdfplumber, re
            with pdfplumber.open(cam) as pdf:
                txt = [l for p in pdf.pages for l in (p.extract_text() or "").splitlines()]
                print("PDF páginas:", len(pdf.pages), "linhas:", len(txt))
                # só linhas de título/cabeçalho (sem dígitos de telefone): as que têm Cliente/Telefone/Vendedor/Cotação/Data/Loja e NENHUM número com 6+ dígitos
                cab = [l for l in txt if re.search(r"Cliente|Telefone|Vendedor|Cota|Emiss|Loja|Estabelec|Total|Situa|Operador", l) and not re.search(r"\d{6,}|\d{4}-\d{4}", l)]
                for l in cab[:25]: print("  CAB:", l[:160])
                tb = pdf.pages[0].extract_tables()
                print("tabelas pág.1:", [(len(t), len(t[0]) if t else 0) for t in tb])
                if tb and tb[0]: print("  1ª linha da 1ª tabela:", tb[0][0])
                print("  linhas com nº de cotação/data (só contagem):", sum(1 for l in txt if re.search(r"\d{2}/\d{2}/\d{4}", l)))
        ifr = [f.url.split("?")[0][-100:] for f in pg.frames]
        print("frames:", ifr)
        heads = await pg.evaluate("() => [...document.querySelectorAll('table')].filter(t=>t.offsetParent).map(t => ({cab: [...t.querySelectorAll('th')].map(x=>x.innerText.trim()).slice(0,30), linhas: t.querySelectorAll('tbody tr').length}))")
        for h in heads: print("TABELA", h)
        await b.close()
asyncio.run(main())
