"""Diag 89: a rotina 718 (Carteira de Clientes) traz o potencial? Só lê; imprime só nomes de campos e contagens."""
import asyncio, json, os, re, subprocess, sys, collections
import httpx
subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.async_api import async_playwright
import sync_televendas as st

URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/"
H = {"apikey": os.environ["SUPABASE_SERVICE_KEY"], "Authorization": "Bearer " + os.environ["SUPABASE_SERVICE_KEY"]}

def banco():
    v = httpx.get(URL + "carteira_truck_vendedores?select=cod&ativo=eq.true", headers=H, timeout=60).json()
    cods = [x["cod"] for x in v]
    pot = {}
    for c in cods:
        r = httpx.get(URL + f"carteira_truck?select=potencial&vendedor_cod=eq.{c}&na_carteira=eq.true&limit=5000", headers=H, timeout=60).json()
        pot[c] = collections.Counter((x.get("potencial") or "sem") for x in r)
    return pot

def resumo_pdf(caminho):
    import pdfplumber
    tok = collections.Counter(); linhas = 0; cab = []; achou = []
    with pdfplumber.open(caminho) as pdf:
        print("   páginas:", len(pdf.pages))
        for i, p in enumerate(pdf.pages):
            t = p.extract_text() or ""
            for ln in t.splitlines():
                linhas += 1
                if i == 0 and not re.search(r"\d{3,}", ln) and len(cab) < 12:
                    cab.append(ln)   # cabeçalho (sem números longos)
                for w in ln.split():
                    if w in ("P", "M", "G", "AT", "AC", "GG", "PP"):
                        tok[w] += 1
                if re.search(r"potencial|classifica", ln, re.I) and len(achou) < 5:
                    achou.append(re.sub(r"[A-Za-zÀ-ú]{3,}", lambda m: m.group(0) if m.group(0).lower() in ("potencial", "classificação", "classificacao", "cliente", "vendedor", "limite", "cidade", "fone", "telefone", "código", "codigo", "nome", "razão", "social", "fantasia", "compra", "última", "ultima", "valor") else "xxx", ln))
    print("   linhas:", linhas)
    print("   palavras do cabeçalho da 1ª página (linhas sem números longos):")
    for c in cab:
        print("     ·", re.sub(r"\b[A-ZÀ-Ú][a-zà-ú]+ [A-ZÀ-Ú][a-zà-ú]+\b", "Nome", c)[:150])
    print("   linhas com 'potencial/classificação' (palavras trocadas por xxx):", achou)
    print("   letras soltas P/M/G/AT no arquivo:", dict(tok))

async def main():
    pot = banco()
    vend = max(pot, key=lambda c: sum(pot[c].values()))
    print("Banco (potencial pelo BI) por vendedor:")
    for c, n in pot.items():
        print(f"   {c}: {dict(n)}")
    print("Vendedor do teste:", vend, dict(pot[vend]))
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await (await b.new_context(accept_downloads=True)).new_page()
        pedidos = []
        pg.on("request", lambda r: pedidos.append((r.method, r.url.split("?")[0].replace(st.MOVERE_BASE, ""), r.post_data)) if "rot.mvc" in r.url or "718" in r.url else None)
        await st.login(pg)
        url = None
        for cand in ("Rotinas/007/Rotina718.aspx", "rotinas/007/rotina718.aspx", "Rotinas/000/Rotina718.aspx"):
            r = await pg.goto(f"{st.MOVERE_BASE}/foxpneus/{cand}", wait_until="domcontentloaded", timeout=90000)
            print("   abrir", cand, "→", r.status if r else None)
            if r and r.status == 200:
                url = cand; break
        await pg.wait_for_timeout(5000)
        html = await pg.content()
        print("   rot.mvc no código da página:", sorted(set(re.findall(r"rot\.mvc/[A-Za-z]+(?:/[A-Za-z]+)?", html)))[:20])
        for s in await pg.query_selector_all("select"):
            print("   opções do formato:", [await o.inner_text() for o in await s.query_selector_all("option")])
        # Executar sem filtro: segura o pedido para ver os campos e não deixa ir
        corpo = {}
        async def segurar(route):
            corpo["url"] = route.request.url; corpo["dados"] = route.request.post_data
            await route.abort()
        await pg.route(re.compile(r".*rot\.mvc/.*/Emitir.*", re.I), segurar)
        bt = await pg.query_selector("text=Executar")
        if bt:
            await bt.click(); await pg.wait_for_timeout(4000)
        print("   pedidos vistos:", [(m, u) for m, u, _ in pedidos][-10:])
        if not corpo:
            print("   ⚠️ o Executar não chamou rot.mvc/.../Emitir"); await b.close(); return
        print("   Emitir:", corpo["url"].replace(st.MOVERE_BASE, ""))
        print("   campos do pedido:", corpo["dados"])
        await pg.unroute(re.compile(r".*rot\.mvc/.*/Emitir.*", re.I))
        d = json.loads(corpo["dados"] or "{}")
        def por_vend(x):
            if isinstance(x, dict):
                for k in x:
                    if "vendedor" in k.lower():
                        x[k] = [int(vend)] if isinstance(x[k], list) else (int(vend) if isinstance(x[k], int) else vend)
                    else:
                        por_vend(x[k])
        por_vend(d)
        print("   pedido com o vendedor:", json.dumps(d)[:400])
        base = corpo["url"].rsplit("/", 1)[0]
        r = await pg.request.post(corpo["url"], data=json.dumps(d), headers={"Content-Type": "application/json;charset=UTF-8"}, timeout=600000)
        txt = await r.text()
        print("   Emitir →", r.status, txt[:200] if "deuTudoCerto" in txt else len(txt))
        r2 = await pg.request.get(f"{base}/Baixar", timeout=600000)
        arq = await r2.body()
        print("   Baixar →", r2.status, arq[:4], len(arq), "bytes")
        await b.close()
    if arq[:4] == b"%PDF":
        c = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "r718.pdf")
        open(c, "wb").write(arq); resumo_pdf(c); os.remove(c)

asyncio.run(main())
