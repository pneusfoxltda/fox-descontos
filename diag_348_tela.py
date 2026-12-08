"""diag_348_tela.py · Só LEITURA (TI, 08/12/2026): reconhecer a tela da rotina 348 (Troca de Vendedores de Notas Fiscais de Saída) no
Movere, para um robô futuro colocar o operador do televendas. Só abre a página e lista os campos e botões (id, nome, tipo, rótulo). NÃO
preenche nada, NÃO clica em nada, NÃO salva. Não imprime valores de campos (nada de cliente)."""
import asyncio, re
from playwright.async_api import async_playwright
import sync_televendas as st

JS = """() => {
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const rot = e => { const l = e.id && document.querySelector(`label[for="${e.id}"]`); if (l) return l.innerText.trim();
    const td = e.closest('td'); const prev = td && td.previousElementSibling; return prev ? prev.innerText.trim().slice(0, 40) : ''; };
  return [...document.querySelectorAll('input,select,textarea,button,a[onclick],img[onclick]')].map(e => ({
    tag: e.tagName, id: e.id, name: e.getAttribute('name'), type: e.getAttribute('type'), vis: vis(e),
    texto: (e.tagName === 'BUTTON' || e.tagName === 'A') ? e.innerText.trim().slice(0, 40) : (e.type === 'submit' || e.type === 'button' ? e.value : ''),
    rotulo: rot(e), opcoes: e.tagName === 'SELECT' ? e.options.length : null, onclick: (e.getAttribute('onclick') || '').slice(0, 80)
  }));
}"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page()
        await st.login(page)
        achou = None
        for pasta in [f"{i:03d}" for i in range(0, 13)]:
            url = f"{st.MOVERE_BASE}/foxpneus/rotinas/{pasta}/rotina348.aspx"
            try:
                r = await page.goto(url, wait_until="domcontentloaded", timeout=20000)
                if r and r.status == 200 and "348" in (await page.content()):
                    achou = url; break
            except Exception as e:
                pass
        print("URL da 348:", achou)
        if not achou:
            await b.close(); return
        await page.wait_for_timeout(3000)
        print("título:", await page.title())
        for fr in page.frames:
            print(f"\n=== frame {fr.url[:120]}")
            try:
                for c in await fr.evaluate(JS):
                    if c["vis"]:
                        print("  ", {k: v for k, v in c.items() if v not in (None, "", False) and k != "vis"})
            except Exception as e:
                print("   erro", type(e).__name__)
        # NUNCA imprimir o texto da tela: a lista da 348 mostra nomes de clientes (registro público). Só os títulos das colunas:
        cab = await page.evaluate("() => [...document.querySelectorAll('th')].map(t => t.innerText.trim()).filter(Boolean)")
        print("\ncolunas da tabela:", cab[:30])
        await b.close()

asyncio.run(main())
