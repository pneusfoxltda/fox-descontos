"""diag_348_abrir.py · Só LEITURA (TI, 08/12/2026): na rotina 348, buscar a nota 398381 (PARINTINS, 01/12, já com a Kessya) pela CHAVE DE
ACESSO e abrir a tela da nota, para o robô saber o caminho. NÃO preenche o Destino, NÃO salva. Imprime só ids, tipos e rótulos de campos e
botões e as colunas das tabelas. NUNCA imprime o texto da página nem valores (a tela tem nome de cliente; o registro é público).
A chave de acesso vem do XML da nota pela API e não é impressa."""
import asyncio, re
from datetime import date
import httpx
from playwright.async_api import async_playwright
import movere_api as ma
import sync_televendas as st

NOTA, LOJA, DIA = "398381", "201", date(2026, 12, 1)
URL = f"{st.MOVERE_BASE}/foxpneus/rotinas/003/rotina348.aspx"
JS = """() => {
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const rot = e => { const l = e.id && document.querySelector(`label[for="${e.id}"]`); if (l) return l.innerText.trim().slice(0, 40);
    const td = e.closest('td'); const p = td && td.previousElementSibling; const t = p ? p.innerText.trim() : '';
    return /(origem|destino|vendedor|pr[ée].?venda|operador|op\\.|nota|s[ée]rie|chave|filtro|estab|item|alterar|todos)/i.test(t) && t.length <= 40 ? t : ''; };
  return [...document.querySelectorAll('input,select,textarea,button,a[onclick]')].filter(vis).map(e => ({
    tag: e.tagName, id: e.id, type: e.getAttribute('type'),
    botao: (e.tagName === 'BUTTON' || e.type === 'submit' || e.type === 'button') ? (e.innerText || e.value || '').trim().slice(0, 30) : '',
    rotulo: rot(e), onclick: (e.getAttribute('onclick') || '').replace(/__[a-z]+=[^&'"]*/gi, '').slice(0, 70) }));
}"""


def chave_da_nota():
    with httpx.Client(timeout=120) as c:
        tok = ma.login(c)
        for p in range(1, 50):
            l = ma._lista(ma._get(c, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": LOJA, "emissaoInicial": DIA.isoformat(),
                                                                           "emissaoFinal": DIA.isoformat(), "pagina": p}))
            for x in l:
                nf = x.get("NF") or x
                if str(nf.get("idnotafiscal")) == NOTA:
                    ch = re.sub(r"\D", "", str((nf.get("NFe") or {}).get("chaveacessonfe") or ""))
                    if len(ch) != 44:
                        m = re.search(r'Id="NFe(\d{44})"', str((nf.get("NFe") or {}).get("XMLNFE") or ""))
                        ch = m.group(1) if m else None
                    return ch
            if len(l) < 100:
                return None


async def listar(page, titulo):
    print(f"\n=== {titulo} · página {page.url.split('/')[-1].split('?')[0]}")
    for fr in page.frames:
        try:
            cs = await fr.evaluate(JS)
        except Exception:
            continue
        if cs:
            print(f"  frame {fr.url.split('/')[-1].split('?')[0][:60]}")
            for c in cs:
                print("   ", {k: v for k, v in c.items() if v})
            cab = await fr.evaluate("() => [...document.querySelectorAll('th')].map(t => t.innerText.trim()).filter(Boolean).slice(0, 25)")
            if cab:
                print("    colunas:", cab)


async def main():
    chave = chave_da_nota()
    print("chave de acesso achada no XML:", "sim" if chave else "NÃO")
    if not chave:
        return
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await b.new_page()
        await st.login(page)
        await page.goto(URL, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2500)
        await page.fill("#ctl00_ctl00_Corpo_Corpo_oPrinc_EdtFiltroValor", chave)
        # o botão "Ir" é escondido: a lupa da tela dispara ele por baixo (igual ao onclick da tela)
        await page.evaluate("() => document.getElementById('ctl00_ctl00_Corpo_Corpo_oPrinc_BtnFiltro').click()")
        await page.wait_for_load_state("domcontentloaded")
        await page.wait_for_timeout(4000)
        linhas = await page.evaluate("() => [...document.querySelectorAll('tr')].filter(t => t.innerText.includes('DET')).length")
        print("linhas na lista depois da busca pela chave:", linhas)
        await listar(page, "LISTA depois da busca")
        # abrir a nota: clicar na linha e depois em "Alterar" (o botão pede um registro escolhido)
        tr = page.locator("tr", has_text="DET").first
        if await tr.count():
            await tr.click()
            await page.wait_for_timeout(1000)
        alterar = page.locator("button", has_text="Alterar").first
        if await alterar.count():
            await alterar.click()
            await page.wait_for_timeout(5000)
        await listar(page, "TELA DA NOTA depois de Alterar (nada preenchido, nada salvo)")
        await b.close()

asyncio.run(main())
