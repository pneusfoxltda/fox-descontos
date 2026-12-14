"""
lancar_348.py · Robô que coloca o operador do televendas na rotina 348 do Movere (TI Fox Pneus, 08/12/2026)
===============================================================================================
A API do Movere NÃO grava operador (Swagger conferido em 08/12/2026); este robô usa a TELA da rotina 348 (Troca de Vendedores de Notas
Fiscais de Saída), com o mesmo login do robô da 553 (MOVERE_USER / MOVERE_PASS). Para cada venda "para lançar" da Validação do televendas
(tabela validacao_televendas, SQL 52):
  1. 348 → busca pelo nº da nota (o filtro "RPS / Nota · Igual" só aceita número; a chave de acesso dá "Favor informar um número válido")
  2. escolhe a linha da LOJA certa (o nº da nota repete entre lojas; a linha traz "nota ü loja" no getClick) → "Alterar" (rotina348.003)
  3. lê o "Origem Op. Pré-Venda": já tem operador → NÃO mexe (marca "resolvido") e vai para a próxima (TI, 08/12/2026)
  4. preenche SÓ o "Destino Op. Pré-Venda" com o código da operadora e clica em "Salvar" (TI: o Origem o Movere preenche sozinho)
  5. confere pela API (ConsultaOrcamentos: comercial.idoperador da O.S.) → "lancado"; não deu → tenta de novo 15 min depois; de novo não →
     "erro" com o motivo (validacao_marcar). TESTE=1: faz tudo MENOS o "Salvar" (nada muda no Movere).
Registro público: só nº da nota, O.S., código da loja e código da operadora. NUNCA o texto da tela (tem nome de cliente).
"""
import asyncio, os, sys, time
from datetime import date, datetime, timedelta

import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conferir_vendas_movere as cv

TESTE = os.environ.get("TESTE") == "1"
ESPERA_REPETIR = int(os.environ.get("ESPERA_REPETIR", "900"))     # 15 min antes da 2ª tentativa (TI, 08/12/2026)
MAX_TENTATIVAS = 4                                                 # depois disso fica "erro" até alguém olhar
P = "ctl00_ctl00_Corpo_Corpo_"
FECHA_AVISO = "() => document.querySelectorAll('.alertify .ajs-close, .ajs-button.ajs-ok').forEach(b => b.click())"
AVISO = "() => [...document.querySelectorAll('.alertify .ajs-content')].map(e => e.innerText.trim().slice(0, 150))"


def pendentes(cli, chave) -> list:
    # só as conferidas pela validação mais recente (últimas 4 h): venda que saiu da janela da validação não é conferida de novo
    # pela regra do Varejo e nunca deve ser lançada (TI, 08/12/2026)
    desde = (datetime.utcnow() - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ")
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os,nota,dia,operador_cod,situacao,tentativas"
                f"&situacao=in.(pendente,erro)&tentativas=lt.{MAX_TENTATIVAS}&atualizado_em=gte.{desde}&order=dia.desc",
                headers=cv._sb_headers(chave))
    r.raise_for_status()
    from varejo_filtros import LOJAS_VAREJO
    # trava a mais (TI, 08/12/2026: NUNCA em RECAP-PVH, RECAP-VLH, FOX-GM…): só as 8 lojas do Varejo do Jonathan
    return [x for x in r.json() if x.get("nota") and x.get("operador_cod") and str(x.get("loja_cod")) in LOJAS_VAREJO]


def marcar(cli, chave, x, situacao, erro=None):
    if TESTE:
        return
    cli.post(f"{cv.SUPABASE_URL}/rest/v1/rpc/validacao_marcar", headers=cv._sb_headers(chave),
             json={"p_loja_cod": x["loja_cod"], "p_os": x["os"], "p_situacao": situacao, "p_erro": erro}).raise_for_status()


def operadores_na_api(itens: list) -> dict:
    """{(loja, O.S.): idoperador} agora, pela API (para confirmar o que a 348 gravou)."""
    import movere_api as ma
    out = {}
    if not itens:
        return out
    ini = min(date.fromisoformat(x["dia"]) for x in itens) - timedelta(days=40)
    fim = max(date.fromisoformat(x["dia"]) for x in itens)
    lojas = sorted({x["loja_cod"] for x in itens})
    alvo = {(x["loja_cod"], x["os"]) for x in itens}
    with httpx.Client(timeout=180) as c:
        tok = ma.login(c)
        for y in ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", ini, fim, {"status": 2}, lojas_=lojas):
            o = y.get("orcamento") or y
            k = (str(y.get("_loja") or ""), str(o.get("idorcamento") or ""))
            if k in alvo:
                out[k] = str((o.get("comercial") or {}).get("idoperador") or "")
    return out


async def lancar_um(page, base, x) -> str:
    """'lancado' (salvou) · 'ja_tem' (Origem já preenchido) · 'teste' (tudo menos salvar) · ou levanta erro com o motivo."""
    await page.goto(f"{base}/foxpneus/rotinas/003/rotina348.aspx", wait_until="domcontentloaded", timeout=40000)
    await page.wait_for_timeout(2000)
    await page.evaluate(FECHA_AVISO)
    await page.fill(f"#{P}oPrinc_EdtFiltroValor", str(x["nota"]))
    await page.evaluate(f"() => document.getElementById('{P}oPrinc_BtnFiltro').click()")
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(3500)
    av = await page.evaluate(AVISO)
    await page.evaluate(FECHA_AVISO)
    achou = await page.evaluate("""([n, lj]) => { const alvo = encodeURIComponent(n + 'ü' + lj + 'ü').toLowerCase();
        const t = [...document.querySelectorAll('tr[onclick]')].find(t => (t.getAttribute('onclick') || '').toLowerCase().includes(alvo));
        if (!t) return false; (t.querySelector('td') || t).click(); return true; }""", [str(x["nota"]), str(x["loja_cod"])])
    if not achou:
        raise RuntimeError(f"nota não achada na 348 nesta loja{(' · aviso: ' + av[0]) if av else ''}")
    await page.wait_for_timeout(1200)
    await page.evaluate("() => { const b = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === 'Alterar'); if (b) b.click(); }")
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(4000)
    if "rotina348.003" not in page.url:
        raise RuntimeError("a tela da nota (Alterar) não abriu")
    origem = (await page.input_value(f"#{P}cOperadorOrigem_edt")).strip()
    if origem and origem != "0":
        return "ja_tem"
    await page.fill(f"#{P}cOperadorDestino_edt", str(x["operador_cod"]))
    await page.press(f"#{P}cOperadorDestino_edt", "Tab")           # o Movere confere o código e mostra o nome ao lado
    await page.wait_for_timeout(2500)
    if (await page.input_value(f"#{P}cOperadorDestino_edt")).strip() != str(x["operador_cod"]):
        raise RuntimeError("o Movere não aceitou o código da operadora no Destino Op. Pré-Venda")
    if TESTE:
        return "teste"
    await page.click(f"#{P}oFerramentas_b0")                         # Salvar
    await page.wait_for_load_state("domcontentloaded")
    await page.wait_for_timeout(4000)
    av = await page.evaluate(AVISO)
    if any("erro" in a.lower() or "inválid" in a.lower() or "invalid" in a.lower() for a in av):
        raise RuntimeError("o Movere avisou ao salvar: " + av[0])
    return "lancado"


async def rodada(itens: list) -> dict:
    from playwright.async_api import async_playwright
    import sync_televendas as st
    res = {}
    async with async_playwright() as p:
        b = await p.chromium.launch()

        async def janela_nova():
            # janela nova do zero, com login (TI, 08/12/2026: depois de uma falha a mesma janela ficou travada e as 5 seguintes falharam).
            # A tela do Movere às vezes demora (11/12/2026: passou de 30 s e a rodada parou): espera 1 min e tenta de novo, até 3 vezes.
            for t in range(1, 4):
                ctx = await b.new_context()
                try:
                    pg = await ctx.new_page()
                    await st.login(pg)
                    return pg
                except Exception as e:
                    await ctx.close()
                    if t == 3:
                        raise
                    print(f"   ⚠️ a tela do Movere não abriu ({type(e).__name__}): tento de novo em 1 min")
                    await asyncio.sleep(60)

        try:
            page = await janela_nova()
        except Exception as e:
            print(f"   ⚠️ o Movere não abriu nesta volta ({type(e).__name__}): as vendas ficam para a próxima volta")
            await b.close()
            return {(y["loja_cod"], y["os"]): ("falhou", "a tela do Movere não abriu") for y in itens}
        for x in itens:
            k = (x["loja_cod"], x["os"])
            try:
                res[k] = (await lancar_um(page, st.MOVERE_BASE, x), None)
            except Exception as e:
                res[k] = ("falhou", f"{type(e).__name__}: {str(e)[:140]}")
                try:
                    await page.context.close()
                except Exception:
                    pass
                try:
                    page = await janela_nova()
                except Exception as e2:
                    print(f"   ⚠️ não consegui abrir a tela de novo ({type(e2).__name__}): as próximas ficam para a 2ª volta")
                    for y in itens:
                        res.setdefault((y["loja_cod"], y["os"]), ("falhou", "a tela do Movere não abriu de novo"))
                    break
            print(f"   nota {x['nota']} · loja {x['loja_cod']} · O.S. {x['os']} · operadora {x['operador_cod']} → {res[k][0]}"
                  + (f" ({res[k][1]})" if res[k][1] else ""))
        await b.close()
    return res


def main() -> int:
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not (chave and os.environ.get("MOVERE_USER") and os.environ.get("MOVERE_PASS")):
        print("❌ Faltam segredos (SUPABASE_SERVICE_KEY, MOVERE_USER, MOVERE_PASS)"); return 1
    with httpx.Client(timeout=60) as cli:
        itens = pendentes(cli, chave)
        if os.environ.get("SO_UMA") == "1":
            itens = itens[:1]
        print(f"🧾 {len(itens)} venda(s) para lançar na 348{' · TESTE: tudo menos o Salvar' if TESTE else ''}")
        if not itens:
            return 0
        falta = itens
        for volta in (1, 2):
            res = asyncio.run(rodada(falta))
            if TESTE:
                print(f"🧪 TESTE: {sum(1 for v, _ in res.values() if v == 'teste')} prontas para salvar · "
                      f"{sum(1 for v, _ in res.values() if v == 'ja_tem')} já com operador · {sum(1 for v, _ in res.values() if v == 'falhou')} com falha")
                return 0
            api = operadores_na_api([x for x in falta if res[(x["loja_cod"], x["os"])][0] in ("lancado", "ja_tem")])
            proximo = []
            for x in falta:
                k = (x["loja_cod"], x["os"])
                v, erro = res[k]
                if v == "ja_tem":
                    marcar(cli, chave, x, "resolvido")
                elif v == "lancado" and api.get(k) == str(x["operador_cod"]):
                    marcar(cli, chave, x, "lancado")
                else:
                    erro = erro or ("salvou, mas a API ainda não mostra a operadora na O.S." if v == "lancado" else "não lançou")
                    if volta == 1:
                        proximo.append(x)
                    else:
                        marcar(cli, chave, x, "erro", erro)
            print(f"✅ volta {volta}: lançadas {sum(1 for x in falta if res[(x['loja_cod'], x['os'])][0] == 'lancado' and x not in proximo)} · "
                  f"já com operador {sum(1 for v, _ in res.values() if v == 'ja_tem')} · para tentar de novo {len(proximo)}")
            if not proximo:
                break
            if volta == 1:
                print(f"⏳ {len(proximo)} com falha: tentando de novo em {ESPERA_REPETIR // 60} min")
                time.sleep(ESPERA_REPETIR)
                falta = proximo
    return 0


if __name__ == "__main__":
    sys.exit(main())
