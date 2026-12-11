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
        menu = await pg.evaluate("() => [...document.querySelectorAll('a,li,span,div,input')].filter(e=>e.offsetParent && e.children.length<3 && (e.innerText||e.value||'').trim().length<40 && (e.innerText||e.value||'').trim()).map(e=>e.tagName+':'+(e.innerText||e.value).trim())")
        print("textos visíveis:", sorted(set(menu))[:60])
        for t in ("Relatórios", "Relatório"):
            try:
                await pg.locator(f"text='{t}' >> visible=true").first.click(timeout=10000); await pg.wait_for_timeout(3000)
            except Exception as e:
                print("não cliquei em", t, type(e).__name__)
        vis = await pg.evaluate("() => [...document.querySelectorAll('input,select')].filter(e=>e.offsetParent).map(e=>e.tagName+'#'+e.id+':'+e.type)")
        print("campos visíveis:", vis[:30])
        ini = pg.locator("input[id^='txtDataInicial']:visible").first; fim = pg.locator("input[id^='txtDataFinal']:visible").first
        print("datas visíveis:", await pg.locator("input[id^='txtDataInicial']:visible").count())
        await ini.fill("09/12/2026"); await fim.fill("10/12/2026")
        sel = pg.locator("select:visible").first
        print("selects visíveis:", await pg.locator("select:visible").count())
        await sel.select_option(label="Cotação")
        await pg.locator("text=Executar").first.click()
        await pg.wait_for_timeout(20000)
        for r in respostas: print("XHR", r[0], r[1], "| corpo:", (r[2] or "")[:300].replace("\n", " "), "|", str(r[3])[:900])
        heads = await pg.evaluate("() => [...document.querySelectorAll('table')].filter(t=>t.offsetParent).map(t => ({cab: [...t.querySelectorAll('th')].map(x=>x.innerText.trim()).slice(0,30), linhas: t.querySelectorAll('tbody tr').length}))")
        for h in heads: print("TABELA", h)
        await b.close()
asyncio.run(main())
