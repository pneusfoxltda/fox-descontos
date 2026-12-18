"""Diag 92: rotina 718 em Excel para 1 vendedor do Truck; mostra só os títulos das colunas e contagens."""
import asyncio, os, re, subprocess, sys, collections
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.async_api import async_playwright
import sync_televendas as st
VEND = os.environ.get("VEND_718", "187187")

def ler_arquivo(c):
    import openpyxl
    try:
        wb = openpyxl.load_workbook(c, read_only=True)
    except Exception as e:
        print("   não é xlsx:", type(e).__name__); return
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        print(f"   aba '{ws.title}': {len(rows)} linhas")
        cab_i = next((i for i, r in enumerate(rows[:40]) if any(isinstance(x, str) and x.strip().lower().startswith("pot") for x in r)), None)
        print("   linha do cabeçalho:", cab_i, "· células por linha:", collections.Counter(sum(1 for x in r if x not in (None, "")) for r in rows).most_common(5))
        if cab_i is None: continue
        cab = [str(x).strip() if x is not None else "" for x in rows[cab_i]]
        print("   colunas:", [x for x in cab if x])
        for j, h in enumerate(cab):
            if re.search(r"potenc|classif|class\.", h, re.I):
                cnt = collections.Counter(str(r[j]).strip() if j < len(r) and r[j] is not None else "vazio" for r in rows[cab_i + 1:])
                print(f"   ⭐ coluna '{h}' (índice {j}):", dict(cnt.most_common(12)))
            if h.lower().startswith("c") and "d" in h.lower()[:4]:
                cods = [r[j] for r in rows[cab_i + 1:] if j < len(r) and r[j] is not None]
                print(f"   coluna '{h}' (índice {j}): {len(cods)} valores, {sum(1 for x in cods if str(x).strip().isdigit())} numéricos, tipos {collections.Counter(type(x).__name__ for x in cods)}")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(accept_downloads=True)
        pg = await ctx.new_page()
        await st.login(pg)
        await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/007/Rotina718.aspx", wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(6000)
        print("   frames:", [f.url.replace(st.MOVERE_BASE, "")[:80] for f in pg.frames])
        alvo = None
        for f in pg.frames:
            ins = await f.query_selector_all("input")
            info = [((await i.get_attribute("id")) or "", (await i.get_attribute("type")) or "", (await i.get_attribute("placeholder")) or "") for i in ins]
            sels = [((await s.get_attribute("id")) or "") for s in await f.query_selector_all("select")]
            bts = [((await x.get_attribute("id")) or "", (await x.inner_text())[:20]) for x in await f.query_selector_all("button, a.btn, input[type=button], input[type=submit]")]
            if info or sels:
                print("   frame", f.url.replace(st.MOVERE_BASE, "")[:60], "inputs:", info[:25], "selects:", sels, "botões:", bts[:20])
            if any("buscando" in x[2] for x in info):
                alvo = f
        if not alvo:
            print("   ⚠️ não achei o formulário"); await b.close(); return
        # Vendedor: digita o código e escolhe a 1ª sugestão
        campo = (await alvo.query_selector_all("input[placeholder*='buscando']"))[0]
        await campo.click(); await campo.type(VEND, delay=120); await pg.wait_for_timeout(4000)
        op = alvo.locator(f"text=/^\\s*{VEND}\\s*:/").first
        try:
            await op.wait_for(timeout=15000); await op.click(); print("   escolhi a sugestão do vendedor")
        except Exception as e:
            print("   ⚠️ sugestão do vendedor não apareceu:", type(e).__name__)
        await pg.wait_for_timeout(1500)
        hid = await alvo.input_value("#ctl00_ctl00_Corpo_Corpo_VendedoresComponente_hiddenFieldRegistrosSelecionados")
        print("   campo escondido do vendedor:", hid[:80])
        for s in await alvo.query_selector_all("select"):
            ops = [await o.inner_text() for o in await s.query_selector_all("option")]
            if any("Excel" in o for o in ops):
                await s.select_option(label=next(o for o in ops if "Excel" in o)); print("   formato: Excel")
                break
        respostas = []
        ctx.on("response", lambda r: respostas.append((r.status, r.url.replace(st.MOVERE_BASE, "")[:90], r.headers.get("content-type", ""))))
        popups = []
        ctx.on("page", lambda x: popups.append(x))
        bt = alvo.locator("#ctl00_ctl00_Corpo_Corpo_Ferramentas_b0")
        try:
            async with pg.expect_download(timeout=240000) as d:
                await bt.click()
            dl = await d.value
            c = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "r718.xlsx")
            await dl.save_as(c)
            print("   ✅ baixou:", dl.suggested_filename.split(".")[-1], os.path.getsize(c), "bytes")
            ler_arquivo(c); os.remove(c)
        except Exception as e:
            print("   ⚠️ sem download:", type(e).__name__, str(e)[:120])
            print("   respostas:", [r for r in respostas if "Mural" not in r[1] and "css" not in r[2] and "javascript" not in r[2] and "image" not in r[2]][-20:])
            print("   páginas abertas:", [x.url.replace(st.MOVERE_BASE, "")[:90] for x in ctx.pages])
        await b.close()

asyncio.run(main())
