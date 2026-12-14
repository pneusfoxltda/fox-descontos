"""Plano B das Ligações das lojas (TI, 11/12/2026): quando o BI (Analytics, relatório 782403) não atualiza, as cotações
das lojas vêm direto do Movere.

· API do Movere (`ConsultaOrcamentos` status 5 = cotação): nº da cotação, loja, dia, vendedor (nome completo do Movere,
  igual à coluna "Vendedor" do BI), valor e produtos (medida). Conferido em 08/12/2026: as 761 cotações das 8 lojas na API
  são as mesmas da Rotina 11; das 714 que também estão no BI, mesmo vendedor em 711 e mesma loja em todas.
· Rotina 11 do Movere (Relatório de Ordens de Serviços, Exibir = Cotação, PDF): o TELEFONE que o vendedor digitou na
  cotação, junto do nome do cliente (a API não traz). Quando o cliente tem cadastro, no lugar vem o código dele e o
  telefone sai do cadastro (API `cliente.fonecelular`/`fonecom`). Em 08/12: telefone igual ao do BI em 618 + 88 de 714.

Só é usado nos dias em que o BI tem bem menos cotações das lojas que a API (`dias_incompletos`). O BI continua sendo o
caminho principal. Nada de nome ou telefone de cliente no registro (só contagens).
· Cotação do TELEVENDAS fica de fora (TI, 14/12/2026): no BI ela vem no relatório do televendas e o robô separa; na API ela vem junto
  com as das lojas, então a que tem operador (`comercial.idoperador`) ou foi feita pela Fernanda (a IA do televendas) ou por uma
  operadora do televendas (`televendas_config.OPERADORES`) NÃO entra como cotação da loja (antes, em 09 e 10/12, elas apareciam no
  /admin como "vendedores que o sistema não reconheceu"). Elas só vão para as Ligações pelo botão "Sim" do /admin (regra do BI).
"""
import asyncio
import json
import os
import re
from datetime import date

import movere_api as ma

LOJAS_COD = {  # código do estabelecimento no Movere → nome (as 8 lojas das Ligações)
    "1": "MATRIZ", "5": "JI-PARANA", "6": "CACOAL", "8": "C.AUTO PVH",
    "9": "C.AUTO VLH", "11": "ARIQUEMES", "101": "XAPURI", "201": "PARINTINS",
}
LIMIAR_BI = 400            # dia de semana com menos cotações das lojas que isso no BI → confere na API
FOLGA = 1.25               # usa o plano B se a API tiver mais que 125% do BI (+20)
ESTADO = {}                # para o 🩺 Monitor (só contagens)

_FONE = re.compile(r"(?<!\d)\d{10,11}(?!\d)")
_LOJAS_PDF = sorted({"MATRIZ", "C.AUTO PVH", "C.AUTO VLH", "ARIQUEMES", "JI-PARANA", "CACOAL", "PARINTINS", "XAPURI",
                     "ATACADO", "FOX-GM", "MANAUS", "RECAP-PVH", "RECAP-VLH"}, key=len, reverse=True)


def dias_suspeitos(dias, n_bi: dict) -> list:
    """Dias (seg–sáb) em que o BI trouxe poucas cotações das lojas: vale conferir na API."""
    return sorted(d for d in set(dias) if d.weekday() != 6 and n_bi.get(d, 0) < LIMIAR_BI)


def dias_incompletos(n_bi: dict, n_api: dict) -> list:
    """Dias em que a API tem bem mais cotações que o BI (o BI não atualizou ou veio pela metade)."""
    return sorted(d for d, n in n_api.items() if n > n_bi.get(d, 0) * FOLGA + 20)


def cotacoes_api(cli, tok, dias) -> dict:
    """{dia: {nº da cotação: orçamento da API}} das 8 lojas (status 5 = cotação)."""
    out = {}
    for d in dias:
        dia = out.setdefault(d, {})
        for cod, loja in LOJAS_COD.items():
            for p in range(1, 100):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos",
                                      {"codigoLoja": cod, "emissaoInicial": d.isoformat(), "emissaoFinal": d.isoformat(),
                                       "status": 5, "pagina": p}))
                for x in l:
                    o = x.get("orcamento") or x
                    if o.get("idcotacao"):
                        dia[str(o["idcotacao"])] = {**o, "_loja": loja}
                if len(l) < ma.POR_PAGINA:
                    break
    return out


# ── Rotina 11 (PDF) ──────────────────────────────────────────────────────────
def linhas_pdf(caminho: str) -> dict:
    """{nº da cotação: texto da coluna Cliente} do PDF da Rotina 11. A coluna vai pela posição do cabeçalho; uma linha
    sem número logo abaixo (nome que quebrou) é juntada à de cima."""
    import pdfplumber
    out = {}
    with pdfplumber.open(caminho) as pdf:
        for pg in pdf.pages:
            ws = pg.extract_words()
            cab = {w["text"]: w["x0"] for w in ws if w["text"] in ("Data/Hora", "Cliente", "Placa")}
            if len(cab) < 3:
                continue
            x_data, x_ini, x_fim = cab["Data/Hora"] - 2, cab["Cliente"] - 2, cab["Placa"] - 2
            topo_cab = min(w["top"] for w in ws if w["text"] == "Cliente")
            linhas = {}
            for w in ws:
                if w["top"] > topo_cab + 2:
                    linhas.setdefault(round(w["top"]), []).append(w)
            ultimo, topo_ult = None, None
            for top in sorted(linhas):
                ws_ = sorted(linhas[top], key=lambda w: w["x0"])
                txt = " ".join(w["text"] for w in ws_ if x_ini <= w["x0"] < x_fim)
                esq = "".join(w["text"] for w in ws_ if w["x0"] < x_data and not re.search(r"[/:]", w["text"]))  # a data começa um pouco antes do cabeçalho
                num = numero_da_linha(esq)
                if num:
                    out[num] = txt
                    ultimo, topo_ult = num, top
                elif ultimo and txt and top - topo_ult <= 14 and not any(w["x0"] < x_data for w in ws_):
                    out[ultimo] = (out[ultimo] + " " + txt).strip()
                    topo_ult = top
                else:
                    ultimo = None
    return out


def numero_da_linha(esq: str):
    """'ARIQUEMES969217' ou 'C.AUTO PVH 175744' → '969217' (a loja vem colada no nº no PDF)."""
    t = esq.replace(" ", "")
    for l in _LOJAS_PDF:
        lc = l.replace(" ", "")
        if t.upper().startswith(lc):
            m = re.match(r"(\d{4,})", t[len(lc):])
            return m.group(1) if m else None
    return None


def telefone_texto(t: str) -> str:
    """Telefone digitado na cotação (junto do nome): 10–11 dígitos seguidos, ou com separadores ('(69) 99999-9999')."""
    m = _FONE.search(t or "")
    if m:
        return m.group(0)
    m = re.search(r"\(?\d{2}\)?[\s.-]*9?\d{4}[\s.-]?\d{4}", t or "")
    if m:
        d = re.sub(r"\D", "", m.group(0))
        if 10 <= len(d) <= 11:
            return d
    return ""


def nome_texto(t: str) -> str:
    """Nome do cliente sem o telefone e sem o código do cadastro."""
    s = re.sub(r"\(?\d{2}\)?[\s.-]*9?\d{4}[\s.-]?\d{4}", " ", t or "")
    s = re.sub(r"\d+", " ", s)
    s = re.sub(r"^[\s\-–:,.()/]+|[\s\-–:,.()/]+$", "", re.sub(r"\s+", " ", s))
    return s.strip()


def telefone_cadastro(cliente: dict) -> str:
    """Telefone do cadastro do cliente (API): celular primeiro; com o DDD na frente quando vier sem."""
    c = cliente or {}
    ddd = re.sub(r"\D", "", str(c.get("ddd") or ""))[-2:]
    for k in ("fonecelular", "fonecom"):
        d = re.sub(r"\D", "", str(c.get(k) or ""))
        if d.startswith("55") and len(d) >= 12:
            d = d[2:]
        d = d.lstrip("0")
        if 10 <= len(d) <= 11:
            return d
        if 8 <= len(d) <= 9 and len(ddd) == 2:
            return ddd + d
    return ""


IA_TELEVENDAS = {"FERNANDA"}     # a IA do televendas que cria orçamento (o operador vai junto)


def _norm(t: str) -> str:
    import unicodedata
    return " ".join(unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().upper().split())


def do_televendas(o: dict) -> bool:
    """A cotação é do televendas: tem operador, ou o vendedor é a Fernanda (IA) ou uma operadora do televendas."""
    cm = o.get("comercial") or {}
    op = str(cm.get("idoperador") or "").strip()
    if op and op != "0":
        return True
    nome = _norm(cm.get("nomevendedor"))
    if not nome:
        return False
    if nome in IA_TELEVENDAS:
        return True
    import televendas_config as tc
    pal = set(nome.split())
    return any(set(_norm(x["nome"]).split()) <= pal for x in tc.OPERADORES)


def montar(api_dias: dict, r11: dict, ja_no_bi: set, medida_de) -> tuple:
    """Cotações do plano B no formato de `ligacoes_lojas.cotacoes` (origem 'loja'). Fica de fora a que já está no BI e a
    que não tem telefone. Devolve (cotações, contagens)."""
    out, cont = [], {"api": 0, "no_bi": 0, "televendas": 0, "tel_rotina11": 0, "tel_cadastro": 0, "sem_telefone": 0, "fora_rotina11": 0}
    for d, cots in api_dias.items():
        for num, o in cots.items():
            cont["api"] += 1
            if num in ja_no_bi:
                cont["no_bi"] += 1
                continue
            if do_televendas(o):              # cotação do televendas: não é da loja
                cont["televendas"] += 1
                continue
            txt = r11.get(num)
            if txt is None:
                cont["fora_rotina11"] += 1
            tel = telefone_texto(txt or "")
            if tel:
                cont["tel_rotina11"] += 1
            else:
                tel = telefone_cadastro(o.get("cliente"))
                if tel:
                    cont["tel_cadastro"] += 1
            if not tel:
                cont["sem_telefone"] += 1
                continue
            nome = nome_texto(txt or "") or str((o.get("cliente") or {}).get("nome") or "").strip()
            produtos = o.get("produtos") or []
            valor = float(o.get("valortotalorcamento") or 0) or sum(float(p.get("valortotalitem") or 0) for p in produtos)
            out.append({"cotacao": num, "cliente": nome, "telefone": tel, "data": d, "loja": o["_loja"], "operador": "",
                        "vendedor": str((o.get("comercial") or {}).get("nomevendedor") or "").strip(), "valor": round(valor, 2),
                        "medida": next((m for p in produtos if (m := medida_de(p.get("descricao")))), None),
                        "origem": "loja", "fonte": "movere"})
    out.sort(key=lambda c: (c["data"], c["cotacao"]))
    return out, cont


async def _baixar_pdf(ini: date, fim: date, caminho: str):
    """Gera a Rotina 11 (Exibir = Cotação, todas as lojas) e salva o PDF."""
    import subprocess
    import sys
    # O navegador só é instalado quando o plano B precisa (a rodada normal não usa)
    subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    from playwright.async_api import async_playwright
    import sync_televendas as st
    async with async_playwright() as p:
        b = await p.chromium.launch()
        try:
            pg = await (await b.new_context()).new_page()
            for t in range(3):
                try:
                    await st.login(pg)
                    break
                except Exception as e:    # o Movere às vezes demora para "sossegar" depois do login (a sessão já vale)
                    if "default.aspx" not in pg.url.lower():
                        break
                    print(f"   login no Movere: tentativa {t + 1} falhou ({type(e).__name__})")
                    await pg.wait_for_timeout(20000)
            await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/000/Rotina11.aspx", wait_until="domcontentloaded", timeout=90000)
            await pg.wait_for_timeout(3000)
            corpo = {"dadosParaEmissao": {"CodigoDoVendedor": "", "CodigoDaLoja": "", "DataEmissaoInicial": ini.strftime("%d/%m/%Y"),
                                          "DataEmissaoFinal": fim.strftime("%d/%m/%Y"), "ConsiderarOrdensDeServicos": "cotacao",
                                          "ExibeSomenteCotacoes": False, "CodigoSituacaoCotacao": 0, "TipoDeEstagioFunilDeVendas": 0}}
            base = f"{st.MOVERE_BASE}/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup"
            r = await pg.request.post(f"{base}/Emitir", data=json.dumps(corpo),
                                      headers={"Content-Type": "application/json;charset=UTF-8"}, timeout=300000)
            if r.status != 200 or not (await r.json()).get("deuTudoCerto"):
                raise RuntimeError(f"Rotina 11 não gerou o relatório ({r.status})")
            r2 = await pg.request.get(f"{base}/Baixar", timeout=300000)
            pdf = await r2.body()
            if pdf[:4] != b"%PDF":
                raise RuntimeError(f"Rotina 11 não devolveu o PDF ({r2.status})")
            with open(caminho, "wb") as f:
                f.write(pdf)
        finally:
            await b.close()


def rotina11(ini: date, fim: date) -> dict:
    caminho = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "rotina11_cotacoes.pdf")
    asyncio.run(_baixar_pdf(ini, fim, caminho))
    try:
        return linhas_pdf(caminho)
    finally:
        try:
            os.remove(caminho)
        except OSError:
            pass


def plano_b(dias, cots_bi_loja: list, medida_de, log=print) -> tuple:
    """Cotações das lojas pelo Movere nos dias em que o BI não atualizou. Devolve (cotações, dias usados).
    Nunca derruba a rodada: se a API ou a Rotina 11 falharem, segue só com o BI."""
    ESTADO.clear()
    n_bi = {}
    for c in cots_bi_loja:
        n_bi[c["data"]] = n_bi.get(c["data"], 0) + 1
    suspeitos = dias_suspeitos(dias, n_bi)
    if not suspeitos:
        return [], []
    if not ma.configurada():
        log("⚠️ Plano B (Movere): a API do Movere não está configurada.")
        return [], []
    import httpx
    try:
        with httpx.Client(timeout=240) as cli:
            tok = ma.login(cli)
            api = cotacoes_api(cli, tok, suspeitos)
    except Exception as e:
        log(f"⚠️ Plano B (Movere): a API não respondeu ({type(e).__name__}); sigo só com o BI.")
        ESTADO.update(erro=f"API {type(e).__name__}")
        return [], []
    n_api = {d: len(v) for d, v in api.items()}
    usar = dias_incompletos(n_bi, n_api)
    log("🅱️ Plano B (Movere): cotações das lojas BI × Movere · " +
        " · ".join(f"{d.strftime('%d/%m')} {n_bi.get(d, 0)} × {n_api.get(d, 0)}" for d in suspeitos))
    ESTADO.update(dias_conferidos=[d.isoformat() for d in suspeitos], bi={d.isoformat(): n_bi.get(d, 0) for d in suspeitos},
                  movere={d.isoformat(): n for d, n in n_api.items()})
    if not usar:
        return [], []
    try:
        r11 = rotina11(min(usar), max(usar))
        log(f"   Rotina 11: {len(r11)} cotações no relatório")
    except Exception as e:
        log(f"⚠️ Plano B (Movere): a Rotina 11 falhou ({type(e).__name__}); uso só o telefone do cadastro.")
        ESTADO.update(erro_rotina11=type(e).__name__)
        r11 = {}
    cots, cont = montar({d: api[d] for d in usar}, r11, {c["cotacao"] for c in cots_bi_loja}, medida_de)
    log(f"   dias pelo Movere: {', '.join(d.strftime('%d/%m') for d in usar)} · cotações {cont['api']} · já no BI {cont['no_bi']} · do televendas (fora) {cont['televendas']}"
        f" · telefone da cotação {cont['tel_rotina11']} · do cadastro {cont['tel_cadastro']} · sem telefone (fora) {cont['sem_telefone']}")
    ESTADO.update(dias_usados=[d.isoformat() for d in usar], cotacoes=len(cots), **cont)
    return cots, usar
