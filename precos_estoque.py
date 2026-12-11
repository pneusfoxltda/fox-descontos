"""
precos_estoque.py · Preços de VAREJO e estoque dos produtos por loja (pneus e todo o resto, TI 10/12/2026) → tabela precos_estoque (TI, 09/12/2026; SQL 55)
====================================================================================================================
Pedido do TI (Movere fora do ar em 09/12/2026): uma tela em que se digita a medida e aparecem os pneus de cada loja com o
estoque e o preço da tabela VAREJO (a que a equipe do Jonathan e o televendas usam). O robô guarda uma CÓPIA de hora em
hora (junto com o Sync); se o Movere cair, a tela continua com a última cópia e mostra a hora dela.

Fonte: API Movere Inteligente `/api/ProdutosConsultaAvancada` (por loja + texto da descrição; ~1 min por pedido): devolve
codigoItem, descricao, estoque, precosVendaPorTabela [{codigoTabelaPreco, precoVenda}]. Busca pelos aros (R12 … R24) e
fica só com os itens que têm MEDIDA no nome (pneu). Tabela 1 = VAREJO.
O PREÇO DE CUSTO vem na API e NUNCA é guardado nem impresso. Registro público: só contagens e tempos.
DRY_RUN=1 mostra sem gravar. LOJAS=1,5 limita as lojas. TERMOS=R15,R16 limita a busca.
"""
import os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import httpx

import movere_api as ma
from varejo_filtros import LOJAS_VAREJO

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
TABELA_VAREJO = 1
# TI, 10/12/2026: TODOS os produtos (não só pneus). "%" devolve o cadastro inteiro da loja (20 mil por página, ~30 s por página).
TERMOS = [t.strip() for t in (os.environ.get("TERMOS") or "%").split(",") if t.strip()]
LIMITE = int(os.environ.get("LIMITE") or 20000)
AO_MESMO_TEMPO = int(os.environ.get("AO_MESMO_TEMPO") or 4)   # cada pedido leva ~1 min na API, qualquer tamanho (09/12/2026)
RX_MED = [re.compile(r"(\d{3})\s*[/\sxX-]\s*(\d{2})\s*(?:[/\s-]\s*)?(?:z?r)\s*-?\s*(\d{2}(?:[.,]5)?)", re.I),
          re.compile(r"(\d{2,3}[xX]\d{1,2}[.,]\d{2})\s*(?:z?r)\s*(\d{2})", re.I),       # 31X10.50R15
          re.compile(r"(\d{3})\s*/\s*(\d{2})\s*[/-]\s*(\d{2}(?:[.,]5)?)")]


def medida(desc: str) -> str:
    s = str(desc or "")
    m = RX_MED[0].search(s)
    if m:
        return f"{m.group(1)}/{m.group(2)}R{m.group(3).replace(',', '.')}"
    m = RX_MED[1].search(s)
    if m:
        return f"{m.group(1).upper().replace(',', '.')}R{m.group(2)}"
    m = RX_MED[2].search(s)
    if m:
        return f"{m.group(1)}/{m.group(2)}R{m.group(3).replace(',', '.')}"
    return ""


def numero(v) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def preco_varejo(x: dict):
    for p in x.get("precosVendaPorTabela") or []:
        if int(p.get("codigoTabelaPreco") or 0) == TABELA_VAREJO:
            v = numero(p.get("precoVenda"))
            return v if v > 0 else None
    return None


CACHE_CAT = os.path.join(".cache", "catalogo_itens.json")


def catalogo(cli, tok) -> dict:
    """Marca e código de fabricação de cada produto (TI, 10/12/2026: a tabela igual à do Movere). Vem de /api/Itens (100 por página,
    ~9 s cada, ~500 páginas): lido 1x por dia, 8 páginas ao mesmo tempo, e guardado em .cache (actions/cache). Falhou → o guardado (ou vazio)."""
    import json
    hoje = datetime.now(timezone.utc).date().isoformat()
    guardado = {}
    try:
        c = json.load(open(CACHE_CAT))
        guardado = c.get("itens") or {}
        if c.get("dia") == hoje and guardado:
            print(f"🏷️ Marcas e códigos de fabricação: {len(guardado)} itens (guardados hoje)")
            return guardado
    except Exception:
        pass

    def pagina(p):
        for t in range(3):
            try:
                return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception:
                time.sleep(10)
        raise RuntimeError(f"página {p}")
    t0, out, p = time.time(), {}, 1
    try:
        with ThreadPoolExecutor(8) as ex:
            while p < 3000:
                lotes = list(ex.map(pagina, range(p, p + 8)))
                for l in lotes:
                    for x in l:
                        if x.get("codigoItem") is not None:
                            out[str(x["codigoItem"])] = [str(x.get("marca") or "").strip()[:60], str(x.get("codigoDeFabricacao") or "").strip()[:60]]
                if any(not l for l in lotes):
                    break
                p += 8
    except Exception as e:
        print(f"⚠️ Não li as marcas na API ({type(e).__name__}): {'uso as guardadas' if guardado else 'sem marca nesta rodada'}")
        return guardado
    print(f"🏷️ Marcas e códigos de fabricação: {len(out)} itens lidos em {(time.time() - t0) / 60:.0f} min")
    try:
        os.makedirs(".cache", exist_ok=True)
        json.dump({"dia": hoje, "itens": out}, open(CACHE_CAT, "w"))
    except Exception:
        pass
    return out


def linha(x: dict, loja_cod: str, agora: str, cat: dict = None):
    """Item da API → linha da tabela (sem preço de custo) ou None se não interessa (sem estoque e sem preço de Varejo).
    Pneu ganha a medida normalizada; os outros produtos ficam com medida vazia."""
    med = medida(x.get("descricao"))
    est, pv = numero(x.get("estoque")), preco_varejo(x)
    if est <= 0 and pv is None:
        return None
    return {"loja_cod": loja_cod, "loja": LOJAS_VAREJO.get(loja_cod, loja_cod), "codigo_item": str(x.get("codigoItem")),
            "descricao": str(x.get("descricao") or "").strip()[:200], "medida": med, "estoque": est,
            "preco_varejo": pv, "atualizado_em": agora,
            "marca": ((cat or {}).get(str(x.get("codigoItem"))) or ["", ""])[0],
            "cod_fabricacao": ((cat or {}).get(str(x.get("codigoItem"))) or ["", ""])[1]}


def ler_termo(cli, tok, loja: str, termo: str) -> dict:
    itens = {}
    for pag in range(1, 30):
        r = cli.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers={"Authorization": f"Bearer {tok}"}, timeout=600,
                    params={"parametro.codigoLoja": loja, "parametro.descricaoItem": termo,
                            "parametro.codigoTabelaPreco": TABELA_VAREJO, "parametro.limiteDeDados": LIMITE,
                            "parametro.pagina": pag})
        r.raise_for_status()
        lote = ma._lista(r.json())
        for x in lote:
            if x.get("codigoItem") is not None:
                itens[str(x["codigoItem"])] = x
        if len(lote) < LIMITE:
            break
    return itens


def _h(chave):
    return {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}


def main() -> int:
    dry = os.environ.get("DRY_RUN") == "1"
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not dry and not chave:
        print("❌ Falta SUPABASE_SERVICE_KEY"); return 1
    lojas = [l.strip() for l in (os.environ.get("LOJAS") or ",".join(LOJAS_VAREJO)).split(",") if l.strip()]
    agora = datetime.now(timezone.utc).isoformat()
    erros = []
    with httpx.Client(timeout=600) as cli:
        tok = ma.login(cli)
        cat = catalogo(cli, tok)

        def um(par):
            loja, termo = par
            for tentativa in range(3):          # 10/12/2026: C.AUTO PVH passou de 400 s duas vezes
                try:
                    return loja, ler_termo(cli, tok, loja, termo), None
                except Exception as e:
                    erro = type(e).__name__
                    time.sleep(30)
            return loja, {}, erro

        t0 = time.time()
        pares = [(l, t) for l in lojas for t in TERMOS]
        por_loja = {l: {} for l in lojas}
        falhou = {}
        with ThreadPoolExecutor(AO_MESMO_TEMPO) as ex:
            for loja, itens, erro in ex.map(um, pares):
                if erro:
                    falhou[loja] = erro
                por_loja[loja].update(itens)
        seg = time.time() - t0
        print(f"⏱️ {len(pares)} pedidos à API em {seg / 60:.0f} min")
        res = [(l, por_loja[l], seg, falhou.get(l)) for l in lojas]
        total = 0
        for loja, itens, seg, erro in res:
            nome = LOJAS_VAREJO.get(loja, loja)
            if erro:
                erros.append(f"{nome}: {erro}")
                print(f"❌ {nome}: {erro} num dos pedidos (fica a cópia anterior)"); continue
            linhas = [l for l in (linha(x, loja, agora, cat) for x in itens.values()) if l]
            com_est = sum(1 for l in linhas if l["estoque"] > 0)
            sem_preco = sum(1 for l in linhas if l["preco_varejo"] is None)
            pneus = sum(1 for l in linhas if l["medida"])
            print(f"🛞 {nome}: {len(itens)} itens lidos · {len(linhas)} guardados (com estoque ou preço de Varejo; {pneus} pneus) · {com_est} com estoque · {sem_preco} sem preço de Varejo")
            total += len(linhas)
            if dry or not linhas:
                continue
            for i in range(0, len(linhas), 500):
                r = cli.post(f"{SUPABASE_URL}/rest/v1/precos_estoque?on_conflict=loja_cod,codigo_item", json=linhas[i:i + 500],
                             headers={**_h(chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
                if r.status_code == 400 and ("marca" in r.text or "cod_fabricacao" in r.text):   # sem o SQL 57: grava sem as 2 colunas
                    print("ℹ️ Sem as colunas de marca (rodou o SQL 57?): gravo sem a marca e o código de fabricação")
                    for l in linhas:
                        l.pop("marca", None); l.pop("cod_fabricacao", None)
                    r = cli.post(f"{SUPABASE_URL}/rest/v1/precos_estoque?on_conflict=loja_cod,codigo_item", json=linhas[i:i + 500],
                                 headers={**_h(chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
                if r.status_code >= 300:
                    erros.append(f"{nome}: gravar {r.status_code}")
                    print(f"❌ {nome}: não gravei ({r.status_code}; rodou o SQL 55?)"); break
            else:   # o que não veio nesta rodada (item que saiu do cadastro) sai da cópia desta loja
                cli.delete(f"{SUPABASE_URL}/rest/v1/precos_estoque?loja_cod=eq.{loja}&atualizado_em=lt.{agora}", headers=_h(chave))
    print(("❌ " if erros else "✅ ") + f"{total} produtos" + (" · ERRO " + " | ".join(erros) if erros else "") + (" (teste, nada gravado)" if dry else ""))
    return 1 if erros and len(erros) == len(lojas) else 0


if __name__ == "__main__":
    sys.exit(main())
