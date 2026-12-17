"""Carteira Ativa Truck (TI, 17/12/2026) · robô carteira_truck.py (workflow carteira-truck.yml).

1. Copia do cadastro de clientes do Movere (API /api/Clientes, com somenteModificados=false) os clientes cujo "Vendedor 1"
   (rotina 43, Complementares; na API = vendedorResponsavel) é um dos vendedores do Truck (tabela carteira_truck_vendedores).
   A API não filtra por vendedor e entrega ~10 clientes por segundo: a leitura vai em partes, continuando da página em que
   parou (carteira_truck_estado). Quando chega ao fim, começa de novo (assim pega quem mudou de Vendedor 1).
2. Distribui (segunda a sexta, 1x por dia, só depois da 1ª leitura completa): cada vendedor recebe a carteira dele ÷ dias úteis
   do mês (seg–sex; feriado conta), os que estão há mais tempo sem contato primeiro. Cliente já trabalhado neste mês e agendado
   para frente não entram. Quem entra fica "Pendente de contato" e ganha no histórico "📥 Entrou na lista de DD/MM/AAAA".

O registro do GitHub Actions é PÚBLICO: só contagens, códigos e nomes de vendedores. Nunca nome, telefone ou documento de cliente.
DRY_RUN=1 mostra o que faria sem gravar. MINUTOS = tempo de leitura por rodada (padrão 45)."""
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
PVH = timezone(timedelta(hours=-4))
AO_MESMO_TEMPO = 10
NAO_DISTRIBUI = ("agendou",)          # agendado para frente fica com a data dele


def _h(chave):
    return {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}


def digitos(v) -> str:
    return "".join(ch for ch in str(v or "") if ch.isdigit())


def numero(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def linha_cliente(c: dict, vendedores: set, agora: str):
    """Cliente da API → linha da carteira (só os do Truck; os outros → None)."""
    cod_v = str(c.get("vendedorResponsavel") or "").strip()
    cod = c.get("codigoCliente")
    if cod_v not in vendedores or cod in (None, ""):
        return None
    return {"cod_cliente": int(cod), "nome": str(c.get("razaoSocial") or c.get("nome") or "").strip()[:150] or None,
            "fantasia": str(c.get("nomeFantasia") or "").strip()[:150] or None,
            "celular": digitos(c.get("telefoneCelular"))[:15] or None, "telefone": digitos(c.get("telefone"))[:15] or None,
            "cidade": str(c.get("cidade") or "").strip()[:80] or None, "uf": str(c.get("uf") or c.get("estado") or "").strip()[:2] or None,
            "limite": numero(c.get("limiteCredito")), "limite_disp": numero(c.get("limiteCreditoDisponivel")),
            "situacao_credito": str(c.get("situacaoCreditoDesc") or "").strip()[:60] or None,
            "vendedor_cod": cod_v, "na_carteira": True, "atualizado_em": agora}


def dias_uteis(ano: int, mes: int) -> int:
    """Segunda a sexta do mês (feriado conta, decisão do TI)."""
    d, n = date(ano, mes, 1), 0
    while d.month == mes:
        n += d.weekday() < 5
        d += timedelta(days=1)
    return n


def por_dia(total: int, hoje: date) -> int:
    return math.ceil(total / max(1, dias_uteis(hoje.year, hoje.month))) if total else 0


def escolher(clientes: list, hoje: date) -> list:
    """Clientes de UM vendedor → os que entram na lista de hoje (carteira ÷ dias úteis do mês).
    Fora: já distribuído ou trabalhado neste mês, e agendado de hoje em diante. Primeiro quem está há mais tempo sem contato."""
    ini_mes = hoje.replace(day=1).isoformat()
    da_carteira = [c for c in clientes if c.get("na_carteira", True)]
    n = por_dia(len(da_carteira), hoje)

    def livre(c):
        if (c.get("dist_dia") or "") >= ini_mes or (c.get("ult_mov") or "")[:10] >= ini_mes:
            return False
        if c.get("status") in NAO_DISTRIBUI and (c.get("agendado_para") or "") >= hoje.isoformat():
            return False
        return True
    livres = sorted((c for c in da_carteira if livre(c)),
                    key=lambda c: (max((c.get("ult_mov") or "")[:10], c.get("dist_dia") or ""), c["cod_cliente"]))
    return livres[:n]


class Supa:
    def __init__(self, cli, chave, dry):
        self.cli, self.chave, self.dry = cli, chave, dry

    def get(self, tabela, params: str) -> list:
        out, ini = [], 0
        while True:
            r = self.cli.get(f"{SUPABASE_URL}/rest/v1/{tabela}?{params}", headers={**_h(self.chave), "Range": f"{ini}-{ini + 999}"})
            r.raise_for_status()
            lote = r.json()
            out += lote
            if len(lote) < 1000:
                return out
            ini += 1000

    def upsert(self, tabela, linhas, conflito):
        if self.dry or not linhas:
            return
        for i in range(0, len(linhas), 500):
            r = self.cli.post(f"{SUPABASE_URL}/rest/v1/{tabela}?on_conflict={conflito}", json=linhas[i:i + 500],
                              headers={**_h(self.chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
            if r.status_code >= 300:
                raise RuntimeError(f"gravar {tabela}: {r.status_code} {r.text[:200]}")

    def inserir(self, tabela, linhas):
        if self.dry or not linhas:
            return
        for i in range(0, len(linhas), 500):
            r = self.cli.post(f"{SUPABASE_URL}/rest/v1/{tabela}", json=linhas[i:i + 500], headers={**_h(self.chave), "Prefer": "return=minimal"})
            if r.status_code >= 300:
                raise RuntimeError(f"gravar {tabela}: {r.status_code} {r.text[:200]}")

    def mudar(self, tabela, filtro, campos):
        if self.dry:
            return
        r = self.cli.patch(f"{SUPABASE_URL}/rest/v1/{tabela}?{filtro}", json=campos, headers={**_h(self.chave), "Prefer": "return=minimal"})
        if r.status_code >= 300:
            raise RuntimeError(f"mudar {tabela}: {r.status_code} {r.text[:200]}")

    def estado(self, chave):
        r = self.get("carteira_truck_estado", f"chave=eq.{chave}&select=valor")
        return (r[0]["valor"] if r else None) or {}

    def guardar(self, chave, valor):
        self.upsert("carteira_truck_estado", [{"chave": chave, "valor": valor, "atualizado_em": datetime.now(timezone.utc).isoformat()}], "chave")


def distribuir(sb: Supa, vendedores: dict, agora_pvh: datetime) -> int:
    hoje = agora_pvh.date()
    if hoje.weekday() >= 5 or agora_pvh.hour < 6:
        print("📅 Distribuição: só de segunda a sexta, a partir das 6h")
        return 0
    est = sb.estado("distribuicao")
    if est.get("dia") == hoje.isoformat():
        print(f"📅 Distribuição de {hoje:%d/%m/%Y} já feita")
        return 0
    todos = sb.get("carteira_truck", "select=cod_cliente,vendedor_cod,status,agendado_para,dist_dia,ult_mov,na_carteira&na_carteira=is.true")
    total, hist = 0, []
    for cod_v, nome in vendedores.items():
        meus = [c for c in todos if c["vendedor_cod"] == cod_v]
        esc = escolher(meus, hoje)
        print(f"📥 {nome} ({cod_v}): carteira {len(meus)} · {por_dia(len(meus), hoje)} por dia · entraram {len(esc)}")
        cods = [c["cod_cliente"] for c in esc]
        for i in range(0, len(cods), 200):
            sb.mudar("carteira_truck", f"cod_cliente=in.({','.join(map(str, cods[i:i + 200]))})",
                     {"dist_dia": hoje.isoformat(), "status": "pendente", "agendado_para": None})
        hist += [{"cod_cliente": c, "por_nome": "🤖 Sistema (distribuição)", "tipo": "distribuicao", "status": "pendente",
                  "texto": f"📥 Entrou na lista de {hoje:%d/%m/%Y}"} for c in cods]
        total += len(cods)
    sb.inserir("carteira_truck_hist", hist)
    sb.guardar("distribuicao", {"dia": hoje.isoformat(), "clientes": total})
    print(f"✅ Distribuição de {hoje:%d/%m/%Y}: {total} clientes")
    return total


def varrer(cli, tok, sb: Supa, vendedores: dict, minutos: float) -> bool:
    """Lê o cadastro de onde parou. Devolve True se ainda falta (1ª leitura não terminou)."""
    est = sb.estado("varredura") or {}
    pagina, ciclo, completa = int(est.get("pagina") or 1), int(est.get("ciclo") or 1), bool(est.get("completa"))
    ja = {c["cod_cliente"]: c for c in sb.get("carteira_truck", "select=cod_cliente,vendedor_cod,na_carteira")}
    print(f"📚 Cadastro de clientes: continuo da página {pagina} (volta {ciclo}; 1ª leitura {'completa' if completa else 'em andamento'}) · {len(ja)} já na carteira")
    agora = datetime.now(timezone.utc).isoformat()
    cods_v, t0, lidos, achados, saiu, mudou, fim = set(vendedores), time.time(), 0, 0, 0, 0, False

    def pag(p):
        return ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": p, "somenteModificados": "false"}))
    with ThreadPoolExecutor(AO_MESMO_TEMPO) as ex:
        while time.time() - t0 < minutos * 60:
            paginas = list(range(pagina, pagina + AO_MESMO_TEMPO))
            try:
                lotes = list(ex.map(pag, paginas))
            except Exception as e:      # página que falhou: a próxima rodada continua dela (não pula clientes)
                print(f"⚠️ API: {type(e).__name__} perto da página {pagina}; continuo daqui na próxima rodada")
                break
            linhas, hist, sairam = [], [], []
            for lote in lotes:
                for c in lote:
                    lidos += 1
                    ln = linha_cliente(c, cods_v, agora)
                    cod = c.get("codigoCliente")
                    antes = ja.get(int(cod)) if str(cod or "").isdigit() else None
                    if ln:
                        linhas.append(ln)
                        if antes and antes.get("na_carteira") and antes["vendedor_cod"] != ln["vendedor_cod"]:
                            mudou += 1
                            hist.append({"cod_cliente": ln["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                         "texto": f"Vendedor 1 mudou: {vendedores.get(antes['vendedor_cod'], antes['vendedor_cod'])} → {vendedores[ln['vendedor_cod']]}"})
                        elif antes and not antes.get("na_carteira"):
                            hist.append({"cod_cliente": ln["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                         "texto": f"Voltou para a carteira ({vendedores[ln['vendedor_cod']]} no Vendedor 1)"})
                        ja[ln["cod_cliente"]] = {"cod_cliente": ln["cod_cliente"], "vendedor_cod": ln["vendedor_cod"], "na_carteira": True}
                    elif antes and antes.get("na_carteira"):
                        sairam.append(antes["cod_cliente"])
                        hist.append({"cod_cliente": antes["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                     "texto": "Saiu da carteira: o Vendedor 1 no cadastro do Movere não é mais do Truck"})
                        antes["na_carteira"] = False
            achados += len(linhas)
            saiu += len(sairam)
            sb.upsert("carteira_truck", linhas, "cod_cliente")
            if sairam:
                sb.mudar("carteira_truck", f"cod_cliente=in.({','.join(map(str, sairam))})", {"na_carteira": False})
            sb.inserir("carteira_truck_hist", hist)
            vazias = [p for p, l in zip(paginas, lotes) if not l]
            if vazias and all(not l for l in lotes[paginas.index(vazias[0]):]):
                fim = True
                pagina, ciclo, completa = 1, ciclo + 1, True
                sb.guardar("varredura", {"pagina": 1, "ciclo": ciclo, "completa": True, "fim_em": agora})
                break
            pagina += AO_MESMO_TEMPO
            sb.guardar("varredura", {"pagina": pagina, "ciclo": ciclo, "completa": completa})
            print(f"   ⏱️ página {pagina - 1}: {lidos} clientes lidos, {achados} da carteira em {time.time() - t0:.0f}s", flush=True)
    print(f"📚 Nesta rodada: {lidos} clientes lidos · {achados} da carteira gravados · {mudou} mudaram de vendedor · {saiu} saíram"
          + (f" · ✅ cheguei ao fim do cadastro (volta {ciclo - 1} completa)" if fim else f" · parei na página {pagina}"))
    return not completa


def lojas_dos_vendedores(cli, tok, sb: Supa, vendedores: dict):
    """Loja de cada vendedor do Truck (/api/Vendedores → /api/Estabelecimentos), para a coluna Loja da gerente."""
    try:
        nomes = {}
        for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos")):
            nomes[str(x.get("codigoEstabelecimento"))] = str(x.get("nomeFantasia") or x.get("nome") or x.get("razaoSocial") or "").strip()
        linhas = []
        for p in range(1, 30):
            lote = ma._lista(ma._get(cli, tok, "/api/Vendedores", {"pagina": p, "somenteModificados": "false"}))
            for v in lote:
                cod = str(v.get("codigo"))
                if cod in vendedores:
                    linhas.append({"cod": cod, "loja": nomes.get(str(v.get("loja"))) or str(v.get("loja") or "") or None,
                                   "atualizado_em": datetime.now(timezone.utc).isoformat()})
            if not lote:
                break
        sb.upsert("carteira_truck_vendedores", linhas, "cod")
        print("🏪 Lojas dos vendedores: " + ", ".join(sorted({f"{vendedores[l['cod']]} = {l['loja']}" for l in linhas})))
    except Exception as e:
        print(f"⚠️ Não li as lojas dos vendedores ({type(e).__name__}); sigo sem")


def main():
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    dry = bool(os.environ.get("DRY_RUN"))
    minutos = float(os.environ.get("MINUTOS") or 45)
    if not chave or not ma.configurada():
        print("❌ Faltam os segredos SUPABASE_SERVICE_KEY / MOVERE_API_*")
        return 1
    agora_pvh = datetime.now(PVH)
    with httpx.Client(timeout=120) as cli:
        sb = Supa(cli, chave, dry)
        try:
            vend = sb.get("carteira_truck_vendedores", "select=cod,nome,apelido&ativo=is.true")
        except httpx.HTTPStatusError as e:
            print(f"❌ Não li os vendedores do Truck ({e.response.status_code}): rodou o SQL 69?")
            return 1
        vendedores = {v["cod"]: (v.get("apelido") or v["nome"]) for v in vend}
        print(f"👔 {len(vendedores)} vendedores do Truck: {', '.join(sorted(vendedores.values()))}" + (" (teste, nada gravado)" if dry else ""))
        if sb.estado("varredura").get("completa"):
            distribuir(sb, vendedores, agora_pvh)
        else:
            print("📅 Distribuição: espera a 1ª leitura completa do cadastro")
        tok = ma.login(cli)
        lojas_dos_vendedores(cli, tok, sb, vendedores)
        falta = varrer(cli, tok, sb, vendedores, minutos)
        if not falta and not sb.estado("distribuicao").get("dia") == agora_pvh.date().isoformat():
            distribuir(sb, vendedores, agora_pvh)
    if falta and not dry:
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write("continuar=1\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
