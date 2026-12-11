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
        await st.login(pg)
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
        # select escondido (select2) com a opção Cotação
        ok = await pg.evaluate("""() => { const s = [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.text.trim()==='Cotação'));
            if (!s) return 'sem select'; const o = [...s.options].find(o => o.text.trim()==='Cotação'); s.value = o.value;
            s.dispatchEvent(new Event('change', {bubbles:true})); if (window.jQuery) jQuery(s).trigger('change'); return 'ok ' + o.value; }""")
        print("Cotação escolhida:", ok)
        await pg.wait_for_timeout(1000)
        bt = pg.locator("input[type=button][value='Executar']:visible, button:has-text('Executar'):visible, a:has-text('Executar'):visible").first
        print("botão Executar:", await bt.count())
        await bt.click()
        await pg.wait_for_timeout(20000)
        for r in respostas: print("XHR", r[0], r[1], "| corpo:", (r[2] or "")[:300].replace("\n", " "), "|", str(r[3])[:900])
        heads = await pg.evaluate("() => [...document.querySelectorAll('table')].filter(t=>t.offsetParent).map(t => ({cab: [...t.querySelectorAll('th')].map(x=>x.innerText.trim()).slice(0,30), linhas: t.querySelectorAll('tbody tr').length}))")
        for h in heads: print("TABELA", h)
        await b.close()
asyncio.run(main())
