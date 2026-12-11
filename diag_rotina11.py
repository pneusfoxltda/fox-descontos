"""Diagnóstico (só leitura, TI 11/12/2026: BI sem atualizar, Ligações sem os dias 9 e 10): a Rotina 11 (Relatório de Ordens de Serviços,
Exibir = Cotação) traz as cotações? Mostra SÓ: ids/nomes dos campos da tela, opções dos selects, cabeçalhos da tabela, nº de linhas e botões.
NUNCA imprime o conteúdo das linhas (nomes e telefones de clientes)."""
import asyncio, os, re
from playwright.async_api import async_playwright
import sync_televendas as st
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(accept_downloads=True)).new_page()
        await st.login(pg)
        await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/000/Rotina11.aspx", wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(3000)
        for f in pg.frames:
            campos = await f.evaluate("""() => [...document.querySelectorAll('input,select,button,a.btn,[onclick]')].slice(0,80).map(e => ({t: e.tagName, id: e.id, n: e.name, tipo: e.type, v: (e.tagName==='SELECT' ? [...e.options].map(o=>o.value+'='+o.text).join('|') : (e.type==='text'||e.type==='hidden'?'':(e.value||e.innerText||'').slice(0,30)))}))""")
            print("FRAME", f.url[-60:], len(campos))
            for c in campos:
                if c['tipo'] == 'hidden': continue
                print("  ", c)
        await b.close()
asyncio.run(main())
