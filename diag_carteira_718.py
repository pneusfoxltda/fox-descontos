"""Diagnóstico (só leitura): compara a rotina 718 (Carteira de Clientes de cada vendedor do Truck, Vendedor 1 no Movere) com a
carteira gravada no sistema. Só contagens (e se o cliente de exemplo aparece): nada de nome, telefone ou código de cliente no registro."""
import asyncio, os, subprocess, sys
import httpx
import carteira_truck as ct
from carteira_truck import Supa

EXEMPLO = int(os.environ.get("ALVO_CLI", "184768"))

def codigos_718(caminho):
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True)
    cods = set()
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        cab = next((i for i, r in enumerate(rows[:40]) if any(str(x or "").strip().lower() == "cont." for x in r)), None)
        if cab is None:
            continue
        tit = [str(x or "").strip().lower() for x in rows[cab]]
        ic = next(j for j, t in enumerate(tit) if t.startswith("cód") or t.startswith("cod"))
        for r in rows[cab + 1:]:
            cod = r[ic] if ic < len(r) else None
            if isinstance(cod, (int, float)) or (isinstance(cod, str) and cod.strip().isdigit()):
                cods.add(int(cod))
    return cods

async def ler(vendedores):
    from playwright.async_api import async_playwright
    import sync_televendas as st
    out, caminho = {}, os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "r718.xlsx")
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(accept_downloads=True)
        pg = await ctx.new_page()
        await st.login(pg)
        for cod in vendedores:
            try:
                await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/007/Rotina718.aspx", wait_until="domcontentloaded", timeout=90000)
                campo = pg.locator("input[placeholder*='buscando']").first
                await campo.click(); await campo.type(str(cod), delay=80)
                op = pg.locator(f"text=/^\\s*{cod}\\s*:/").first
                await op.wait_for(timeout=20000); await op.click(); await pg.wait_for_timeout(800)
                sel = pg.locator("#ctl00_ctl00_Corpo_Corpo_cFormato")
                ops = await sel.locator("option").all_inner_texts()
                await sel.select_option(label=next(o for o in ops if "Excel" in o))
                async with pg.expect_download(timeout=180000) as d:
                    await pg.locator("#ctl00_ctl00_Corpo_Corpo_Ferramentas_b0").click()
                await (await d.value).save_as(caminho)
                out[cod] = codigos_718(caminho)
            except Exception as e:
                print(f"⚠️ 718 do vendedor {cod}: {type(e).__name__}")
            finally:
                if os.path.exists(caminho): os.remove(caminho)
        await b.close()
    return out

def main():
    chave = os.environ["SUPABASE_SERVICE_KEY"].strip()
    with httpx.Client(timeout=180) as cli:
        sb = Supa(cli, chave, True)
        vend = {v["cod"]: (v.get("apelido") or v["nome"]) for v in sb.get("carteira_truck_vendedores", "select=cod,nome,apelido&ativo=is.true")}
        cart = sb.get("carteira_truck", "select=cod_cliente,vendedor_cod,grupo_cod&na_carteira=is.true&cod_cliente=gt.0")
    banco = {}
    for c in cart:
        banco.setdefault(c["vendedor_cod"], set()).add(c["cod_cliente"])
    subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    r718 = asyncio.run(ler(sorted(vend)))
    todos718 = {c: v for v, cs in r718.items() for c in cs}
    print("Vendedor | 718 (Movere) | Sistema | No sistema e NÃO na 718 dele | Na 718 e NÃO no sistema dele")
    T = [0, 0, 0, 0]
    for v in sorted(vend, key=lambda x: vend[x]):
        a, b = r718.get(v), banco.get(v, set())
        if a is None:
            print(f"{vend[v]} | (718 falhou) | {len(b)} | | "); continue
        so_sis, so_718 = b - a, a - b
        T = [T[0] + len(a), T[1] + len(b), T[2] + len(so_sis), T[3] + len(so_718)]
        print(f"{vend[v]} | {len(a)} | {len(b)} | {len(so_sis)} | {len(so_718)}")
    print(f"TOTAL | {T[0]} | {T[1]} | {T[2]} | {T[3]}")
    # dos que estão no sistema e não na 718 do dono: estão na 718 de OUTRO vendedor do Truck ou fora do Truck?
    outro, fora = 0, 0
    for v, b in banco.items():
        if v in r718:
            for c in b - r718[v]:
                if c in todos718: outro += 1
                else: fora += 1
    print(f"No sistema e não na 718 do dono: {outro} estão na 718 de OUTRO vendedor do Truck · {fora} não estão em nenhuma 718 do Truck (Vendedor 1 fora do Truck)")
    dono = next((v for v, b in banco.items() if EXEMPLO in b), None)
    print(f"EXEMPLO: no sistema com {vend.get(dono, dono)} · na 718 de: {[vend.get(v, v) for v, cs in r718.items() if EXEMPLO in cs] or 'nenhum vendedor do Truck'}")

if __name__ == "__main__":
    main()
