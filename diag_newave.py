"""Diagnóstico (só leitura) do painel de telefonia Brasil Digital (newave): como o relatório de ligações chega.
Entra com NEWAVE_USUARIO/NEWAVE_SENHA, abre o Relatório (#/cdrs) e mostra SÓ os caminhos (URLs) que o site pede,
o tipo da resposta e os NOMES dos campos. Nenhum número de telefone é impresso (o registro do GitHub é público)."""
import asyncio, json, os, re
from playwright.async_api import async_playwright

BASE = "https://brasildigital.newave.cloud"
DIG = re.compile(r"\d{6,}")


def chaves(o, pre="", out=None, nivel=0):
    out = out if out is not None else []
    if isinstance(o, dict) and nivel < 4:
        for k, v in list(o.items())[:60]:
            out.append(pre + k + (" {}" if isinstance(v, dict) else " []" if isinstance(v, list) else f" ({type(v).__name__})"))
            if isinstance(v, dict):
                chaves(v, pre + k + ".", out, nivel + 1)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                chaves(v[0], pre + k + "[].", out, nivel + 1)
    elif isinstance(o, list) and o and isinstance(o[0], dict):
        chaves(o[0], pre + "[].", out, nivel + 1)
    return out


async def main():
    vistos = []
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True)
        ctx = await b.new_context(locale="pt-BR", timezone_id="America/Porto_Velho")
        page = await ctx.new_page()

        async def on_resp(r):
            try:
                if r.request.resource_type not in ("xhr", "fetch"):
                    return
                ct = r.headers.get("content-type", "")
                info = {"metodo": r.request.method, "url": DIG.sub("<n>", r.url.split("?")[0]), "status": r.status, "tipo": ct[:40],
                        "params": sorted(set(re.findall(r"[?&]([a-zA-Z_]+)=", r.url)))}
                if "json" in ct:
                    j = await r.json()
                    info["tamanho"] = len(j) if isinstance(j, list) else (len(j.get("data") or j.get("rows") or j.get("items") or []) if isinstance(j, dict) else None)
                    info["campos"] = chaves(j)[:80]
                if r.request.method in ("POST", "PUT"):
                    try:
                        pd = r.request.post_data_json
                        info["corpo_campos"] = sorted(pd.keys()) if isinstance(pd, dict) else None
                    except Exception:
                        info["corpo_campos"] = "?"
                vistos.append(info)
            except Exception as e:
                vistos.append({"url": DIG.sub("<n>", r.url.split("?")[0]), "erro": type(e).__name__})
        page.on("response", on_resp)

        await page.goto(BASE + "/", wait_until="domcontentloaded", timeout=90000)
        print("abriu:", await page.title())
        await page.wait_for_timeout(8000)
        campos = await page.evaluate("""() => [...document.querySelectorAll('input,button')].filter(e => e.offsetWidth)
            .map(e => (e.tagName + ' ' + (e.type || '') + ' ' + (e.name || e.id || e.placeholder || e.innerText || '')).slice(0, 60))""")
        print("Tela inicial, campos:", campos)
        user = page.locator("input[type=email], input[type=text], input:not([type])").first
        await user.fill(os.environ["NEWAVE_USUARIO"].strip())
        await page.locator("input[type=password]").first.fill(os.environ["NEWAVE_SENHA"].strip())
        await page.locator("input[type=password]").first.press("Enter")
        await page.wait_for_timeout(6000)
        print("Depois do login, endereço:", DIG.sub("<n>", page.url))
        await page.goto(BASE + "/#/cdrs", wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(5000)
        botoes = await page.evaluate("""() => [...document.querySelectorAll('button,a,input,select,label')].filter(e => e.offsetWidth)
            .map(e => (e.tagName + ' ' + (e.type || '') + ' ' + (e.name || e.placeholder || e.innerText || e.id || '')).replace(/\\s+/g,' ').slice(0, 70))""")
        print("Tela do relatório, botões/campos:", [x for x in botoes if not re.search(r"\d{8,}", x)][:80])
        linhas = await page.evaluate("() => document.querySelectorAll('table tbody tr').length")
        print("Linhas na tabela da tela:", linhas)
        await b.close()
    print("\nPedidos do site (só caminhos e nomes de campos):")
    for v in vistos:
        print(json.dumps(v, ensure_ascii=False))


asyncio.run(main())
