"""
precos_estoque.py · Preços de VAREJO e estoque dos pneus por loja → tabela precos_estoque (TI, 09/12/2026; SQL 55)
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
TERMOS = [t.strip() for t in (os.environ.get("TERMOS") or ",".join(f"R{a}" for a in range(12, 25))).split(",") if t.strip()]
LIMITE = 1000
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


def linha(x: dict, loja_cod: str, agora: str):
    """Item da API → linha da tabela (sem preço de custo) ou None se não é pneu."""
    med = medida(x.get("descricao"))
    if not med:
        return None
    return {"loja_cod": loja_cod, "loja": LOJAS_VAREJO.get(loja_cod, loja_cod), "codigo_item": str(x.get("codigoItem")),
            "descricao": str(x.get("descricao") or "").strip()[:200], "medida": med, "estoque": numero(x.get("estoque")),
            "preco_varejo": preco_varejo(x), "atualizado_em": agora}


def ler_loja(cli, tok, loja: str) -> dict:
    itens = {}
    for termo in TERMOS:
        for pag in range(1, 30):
            r = cli.get(f"{ma.BASE}/api/ProdutosConsultaAvancada", headers={"Authorization": f"Bearer {tok}"}, timeout=300,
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
    with httpx.Client(timeout=300) as cli:
        tok = ma.login(cli)

        def uma(loja):
            t0 = time.time()
            try:
                return loja, ler_loja(cli, tok, loja), time.time() - t0, None
            except Exception as e:
                return loja, {}, time.time() - t0, f"{type(e).__name__}"

        with ThreadPoolExecutor(4) as ex:
            res = list(ex.map(uma, lojas))
        total = 0
        for loja, itens, seg, erro in res:
            nome = LOJAS_VAREJO.get(loja, loja)
            if erro:
                erros.append(f"{nome}: {erro}")
                print(f"❌ {nome}: {erro} em {seg:.0f}s (fica a cópia anterior)"); continue
            linhas = [l for l in (linha(x, loja, agora) for x in itens.values()) if l]
            com_est = sum(1 for l in linhas if l["estoque"] > 0)
            sem_preco = sum(1 for l in linhas if l["preco_varejo"] is None)
            print(f"🛞 {nome}: {len(itens)} itens lidos · {len(linhas)} pneus · {com_est} com estoque · {sem_preco} sem preço de Varejo ({seg:.0f}s)")
            total += len(linhas)
            if dry or not linhas:
                continue
            for i in range(0, len(linhas), 500):
                r = cli.post(f"{SUPABASE_URL}/rest/v1/precos_estoque?on_conflict=loja_cod,codigo_item", json=linhas[i:i + 500],
                             headers={**_h(chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
                if r.status_code >= 300:
                    erros.append(f"{nome}: gravar {r.status_code}")
                    print(f"❌ {nome}: não gravei ({r.status_code}; rodou o SQL 55?)"); break
            else:   # o que não veio nesta rodada (item que saiu do cadastro) sai da cópia desta loja
                cli.delete(f"{SUPABASE_URL}/rest/v1/precos_estoque?loja_cod=eq.{loja}&atualizado_em=lt.{agora}", headers=_h(chave))
    print(("❌ " if erros else "✅ ") + f"{total} pneus" + (" · ERRO " + " | ".join(erros) if erros else "") + (" (teste, nada gravado)" if dry else ""))
    return 1 if erros and len(erros) == len(lojas) else 0


if __name__ == "__main__":
    sys.exit(main())
