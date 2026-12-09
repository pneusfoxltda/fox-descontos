"""
ligacoes_voip.py · Ligações NÃO ATENDIDAS das lojas → lista das Ligações (TI, 02/12/2026; SQL 42)
=================================================================================================
O telefone das lojas é da Brasil Digital (painel newave). O painel não responde fora do Brasil, então quem busca é a
Edge Function `ligacoes-voip` do Supabase, que roda em São Paulo (supabase/functions/ligacoes-voip). Este robô chama a
função com a chave de serviço e recebe as ligações RECEBIDAS do dia (relatório "cdrs/3/incoming", pedido por POST).

Regras (TI, 02/12/2026):
  · Entra toda ligação "Não atendida" (NO ANSWER) ou "Retida na URA" (IVR) dos troncos das 6 lojas (TRONCO_LOJA).
    RECAPAGEM PVH/VLH ficam de fora; Parintins/Manaus depois.
  · **Rio Branco (XAPURI)** (TI, 05/12/2026) é da Directcall, não da Brasil Digital. Desde 09/12/2026 (a Directcall liberou o recurso)
    vem pela API oficial: /extrato/list tipoFiltro=3 (não atendidas) e 2 (atendidas), `buscar_extrato_dc`. Se a API falhar, o relatório pronto do painel (HELPER documentado: painel.directcallsoft.com/consumivel/relatorio/
    ligacoes-recebidas-nao-atendidas/access_token/...) entrega, com a chave da API (usuário do robô, DIRECTCALL_USUARIO/SENHA,
    administrador). "Destino não atendeu" e "Destino indisponível" = não atendida. As atendidas (relatório ligacoes-recebidas) servem
    para a regra "atendida depois". Sem os segredos, Rio Branco fica de fora (sem erro).
  · Número que ligou de novo e foi ATENDIDO depois (no mesmo dia) não entra; se já entrou e ninguém mexeu, sai da lista
    (fora_controle). Várias ligações perdidas do mesmo número no dia = 1 cliente só (a hora é a da última).
  · Número que já está em aberto na lista (cotação da loja ou ligação de outro dia) não entra de novo.
  · Cliente = "Cliente", Cotação e Cotou = "S/C" na tela; embaixo do nome "Ligação não atendida 14:04" / "Retido na URA 07:39".
  · Dividido um a um entre os vendedores da loja (distribuir_ligacoes, o rodízio de sempre).
  · Roda de hora em hora junto com o Sync (sync-televendas.yml, job "voip"): o dia de hoje e os 2 dias antes
    (desde 01/12/2026). À mão: DIAS=2026-12-01,2026-12-02. DRY_RUN=1 mostra sem gravar.
O registro do GitHub é público: nenhum telefone nem nome é impresso, só contagens.
"""
import os, re, sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import httpx

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
TZ = timezone(timedelta(hours=-4))          # Porto Velho
INICIO = date(2026, 12, 1)
DIAS_ATRAS = 2
ROBO = "ligacoes_voip"
QUEM = "Robô (Telefone)"

# Parte do nome do tronco → loja (nome do Estabelecimento no Movere, igual às Ligações)
TRONCO_LOJA = [("CENTRO_AUTO_PVH", "C.AUTO PVH"), ("CENTRO_AUTO_VLH", "C.AUTO VLH"), ("JIPARANA", "JI-PARANA"),
               ("CACOAL", "CACOAL"), ("ARIQUEMES", "ARIQUEMES"), ("MATRIZ", "MATRIZ"), ("DIRECTCALL_XAPURI", "XAPURI")]
FORA = ("RECAPAGEM",)
PERDIDA = {"NO ANSWER": "nao_atendida", "IVR": "ura"}
ABERTOS = ("pendente", "nao_atende", "retornar", "aguardando_wa", "agendou")


def loja_do_tronco(nome):
    n = re.sub(r"[^A-Z0-9_]", "_", str(nome or "").upper())
    if any(f in n for f in FORA):
        return None
    for parte, loja in TRONCO_LOJA:
        if parte in n:
            return loja
    return None


def telefone(v) -> str:
    """Número de quem ligou, só dígitos, sem os zeros da operadora e sem o 55 do país."""
    d = re.sub(r"\D", "", str(v or "")).lstrip("0")
    if len(d) > 11 and d.startswith("55"):
        d = d[2:]
    return d


def chave(tel: str) -> str:
    return tel[-8:] if len(tel) >= 8 else ""


def hora(c: dict) -> str:
    """O painel guarda a hora local com um "Z" no fim (14:47:33.000Z = 14:47 na planilha do painel)."""
    return str(c.get("callDate") or c.get("start") or "")[11:16]


def escolher(lig: list, dia: date, abertos: set):
    """Decide quem entra na lista. Devolve (novos, motivos, chaves atendidas depois)."""
    mot = Counter()
    por_num = {}
    for c in sorted(lig, key=lambda x: str(x.get("callDate") or "")):
        k = chave(telefone(c.get("source")))
        if k:
            por_num.setdefault(k, []).append(c)
    novos, atendidas = [], set()
    for k, cs in por_num.items():
        perdidas = [c for c in cs if c.get("disposition") in PERDIDA and loja_do_tronco((c.get("cdrTrunk") or {}).get("name"))]
        if not perdidas:
            if any(c.get("disposition") == "ANSWERED" for c in cs):
                atendidas.add(k)
            continue
        ult = perdidas[-1]
        if any(c.get("disposition") == "ANSWERED" and str(c.get("callDate")) > str(ult.get("callDate")) for c in cs):
            mot["atendida depois"] += 1
            atendidas.add(k)
            continue
        if len(perdidas) > 1:
            mot["ligou mais de uma vez (entra 1)"] += 1
        if k in abertos:
            mot["já na lista"] += 1
            continue
        novos.append({"cotacao": f"LIG-{dia:%Y%m%d}-{k}", "cliente": "Cliente", "telefone": telefone(ult.get("source")),
                      "tel_chave": k, "loja": loja_do_tronco(ult["cdrTrunk"]["name"]), "data_cotacao": dia.isoformat(),
                      "origem": "ligacao", "ligacao_tipo": PERDIDA[ult["disposition"]], "ligacao_hora": hora(ult)})
    return novos, mot, atendidas


# ── Rio Branco (XAPURI) pela Directcall ─────────────────────────────────────────
DC_API = "https://api.directcallsoft.com"
DC_PAINEL = "https://painel.directcallsoft.com/consumivel/relatorio"
DC_TRONCO = "DIRECTCALL_XAPURI"
# O painel da Directcall mostra a hora de Brasília; Rio Branco (Acre) é 2 h a menos (TI, 05/12/2026: "seguir com a hora de Rio Branco").
# Conferido nos dados: em Brasília a 1ª ligação de cada dia era ≈ 10h (= 8h em Rio Branco, a abertura da loja).
DC_FUSO = timedelta(hours=-2)


def _celulas(tr: str) -> list:
    import html
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", td))).strip()
            for td in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]


def ler_relatorio_dc(pagina_html: str, disposicao: str) -> list:
    """Tabela do relatório do painel da Directcall → ligações no formato do painel newave
    (source, disposition, callDate local 'AAAA-MM-DDTHH:MM:SS', cdrTrunk)."""
    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", pagina_html, re.S)
    cab = next((_celulas(x) for x in trs if "<th" in x and "Origem" in x), None)
    if not cab or "Origem Número" not in cab or "Data Inicio" not in cab:
        return []
    io, idt = cab.index("Origem Número"), cab.index("Data Inicio")
    out = []
    for x in trs:
        if "<td" not in x:
            continue
        cel = _celulas(x)
        if len(cel) <= max(io, idt):
            continue
        try:
            quando = datetime.strptime(cel[idt][:19], "%d/%m/%Y %H:%M:%S") + DC_FUSO      # hora de Rio Branco
        except ValueError:
            continue
        out.append({"source": cel[io], "disposition": disposicao, "cdrTrunk": {"name": DC_TRONCO},
                    "callDate": quando.strftime("%Y-%m-%dT%H:%M:%S")})
    return out


def directcall_token(cli: httpx.Client):
    u, s = os.environ.get("DIRECTCALL_USUARIO", "").strip(), os.environ.get("DIRECTCALL_SENHA", "").strip()
    if not (u and s):
        return None
    r = cli.post(f"{DC_API}/request_token", data={"client_id": u, "client_secret": s, "format": "json"}, timeout=60)
    tok = (r.json() if r.status_code == 200 else {}).get("access_token")
    if not tok:
        raise RuntimeError(f"login na API da Directcall recusado ({r.status_code})")
    return tok


def _linhas_extrato(j: dict) -> list:
    for v in (j.get("chamadas"), j.get("msg")):
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return v
        if isinstance(v, dict):
            for w in (v.get("chamadas"), v.get("registros")):
                if isinstance(w, list):
                    return w
    return []


def ler_extrato_dc(linhas: list, disposicao: str) -> list:
    """Linhas do /extrato/list → formato do painel newave (hora de Brasília da API → hora de Rio Branco)."""
    out = []
    for x in linhas:
        try:
            quando = datetime.strptime(str(x.get("data_inicio"))[:19], "%Y-%m-%d %H:%M:%S") + DC_FUSO
        except ValueError:
            continue
        out.append({"source": str(x.get("origem_numero") or ""), "disposition": disposicao, "cdrTrunk": {"name": DC_TRONCO},
                    "callDate": quando.strftime("%Y-%m-%dT%H:%M:%S")})
    return out


def buscar_extrato_dc(cli: httpx.Client, tok: str, a: datetime, b: datetime) -> list:
    """API oficial (liberada pela Directcall em 09/12/2026): tipoFiltro 3 = recebidas não atendidas, 2 = recebidas atendidas."""
    out = []
    for tipo, disp in ((3, "NO ANSWER"), (2, "ANSWERED")):
        pag, paginas = 1, 1
        while pag <= paginas and pag <= 50:
            r = cli.post(f"{DC_API}/extrato/list", data={"access_token": tok, "dataInicial": f"{a:%Y%m%d%H%M%S}",
                         "dataFinal": f"{b:%Y%m%d%H%M%S}", "tipoFiltro": tipo, "getAllPins": "true", "formato": "json",
                         "pagina": pag}, timeout=120)
            j = r.json() if r.status_code == 200 else {}
            if str(j.get("status")) != "ok":
                raise RuntimeError(f"extrato tipo {tipo} da Directcall não veio ({r.status_code})")
            linhas = _linhas_extrato(j)
            if not linhas and isinstance(j.get("msg"), str) and "habilitar" in j["msg"].lower():
                raise RuntimeError(f"extrato tipo {tipo} da Directcall bloqueado")
            out += ler_extrato_dc(linhas, disp)
            paginas = int(j.get("paginas") or 1)
            pag += 1
    return out


ESTADO_DC = Counter()


def buscar_dia_dc(cli: httpx.Client, tok: str, dia: date) -> list:
    """Recebidas do dia (de Rio Branco) em Rio Branco: as NÃO atendidas e as atendidas (para a regra "atendida depois").
    O painel pede a hora de Brasília: o dia de Rio Branco vai das 02:00 do dia às 01:59 do dia seguinte em Brasília."""
    out = []
    a = datetime.combine(dia, datetime.min.time()) - DC_FUSO
    b = a + timedelta(days=1, seconds=-1)
    try:
        out = buscar_extrato_dc(cli, tok, a, b)
        ESTADO_DC["api"] += 1
        return out
    except Exception as e:
        print(f"ℹ️ Rio Branco {dia:%d/%m}: API oficial falhou ({str(e)[:120]}), uso o relatório do painel")
        ESTADO_DC["painel"] += 1
        out = []
    for rel, disp in (("ligacoes-recebidas-nao-atendidas", "NO ANSWER"), ("ligacoes-recebidas", "ANSWERED")):
        r = cli.get(f"{DC_PAINEL}/{rel}/access_token/{tok}/dataInicio/{a:%Y-%m-%d_%H-%M-%S}/dataFim/{b:%Y-%m-%d_%H-%M-%S}"
                    f"/qtd_por_pagina/1000", headers={"user-agent": "Mozilla/5.0"}, follow_redirects=True, timeout=120)
        if r.status_code >= 300 or "Origem" not in r.text:
            raise RuntimeError(f"relatório {rel} da Directcall não veio ({r.status_code})")
        out += ler_relatorio_dc(r.text, disp)
    return out


def dias_da_rodada(hoje: date) -> list:
    env = [d.strip() for d in (os.environ.get("DIAS") or "").split(",") if d.strip()]
    if env:
        return [date.fromisoformat(d) for d in env]
    return [hoje - timedelta(days=i) for i in range(DIAS_ATRAS, -1, -1) if hoje - timedelta(days=i) >= INICIO]


def _h(chave_sb: str, extra: dict = None) -> dict:
    return {"apikey": chave_sb, "Authorization": f"Bearer {chave_sb}", "Content-Type": "application/json", **(extra or {})}


def buscar_dia(cli: httpx.Client, chave_sb: str, dia: str) -> dict:
    r = cli.get(f"{SUPABASE_URL}/functions/v1/ligacoes-voip", params={"dia": dia, "metodo": "POST"},
                headers={"Authorization": f"Bearer {chave_sb}", "apikey": chave_sb, "x-region": "sa-east-1"}, timeout=120)
    try:
        j = r.json()
    except Exception:
        j = {"erro": f"resposta {r.status_code} sem JSON"}
    if r.status_code >= 300 and "erro" not in j:
        j["erro"] = f"resposta {r.status_code}"
    return j


def registrar(cli, chave_sb, ok: bool, msg: str, detalhes: dict, inicio: datetime, teste: bool):
    corpo = {"robo": ROBO, "ok": ok, "teste": teste, "inicio": inicio.isoformat(),
             "fim": datetime.now(timezone.utc).isoformat(),
             "conferidos": detalhes.get("recebidas"), "encontrados": detalhes.get("novos"),
             "mensagem": msg[:300], "detalhes": detalhes}
    try:
        cli.post(f"{SUPABASE_URL}/rest/v1/robo_execucoes", headers=_h(chave_sb, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não registrei a rodada ({type(e).__name__})")


def main() -> int:
    chave_sb = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave_sb:
        print("❌ Falta SUPABASE_SERVICE_KEY"); return 1
    dry = bool(os.environ.get("DRY_RUN"))
    inicio = datetime.now(timezone.utc)
    dias = dias_da_rodada(datetime.now(TZ).date())
    det = Counter()
    erros = []
    ids_novos = []
    with httpx.Client(timeout=60) as cli:
        desde = (min(dias) - timedelta(days=7)).isoformat()
        r = cli.get(f"{SUPABASE_URL}/rest/v1/ligacoes?select=id,cotacao,tel_chave,status,status_por,origem,data_cotacao"
                    f"&data_cotacao=gte.{desde}&fora_controle=eq.false&limit=5000", headers=_h(chave_sb))
        if r.status_code >= 300:
            print(f"❌ Não li a lista das Ligações ({r.status_code}; rodou o SQL 42?)"); return 1
        lista = r.json()
        try:
            tok_dc = directcall_token(cli)
            if not tok_dc:
                print("ℹ️ Rio Branco (Directcall): sem os segredos DIRECTCALL_USUARIO/DIRECTCALL_SENHA, fica de fora")
        except Exception as e:
            tok_dc = None
            erros.append(f"Rio Branco: {str(e)[:120]}")
            print(f"❌ Rio Branco (Directcall): {str(e)[:200]}")
        for dia in dias:
            fontes = []
            j = buscar_dia(cli, chave_sb, dia.isoformat())
            if j.get("erro"):
                erros.append(f"{dia:%d/%m}: {j['erro'][:150]}")
                print(f"❌ {dia:%d/%m}: {j['erro'][:200]}")
            else:
                fontes.append(("Rondônia", j.get("ligacoes") or []))
            if tok_dc:
                try:
                    fontes.append(("Rio Branco", buscar_dia_dc(cli, tok_dc, dia)))
                except Exception as e:
                    erros.append(f"Rio Branco {dia:%d/%m}: {str(e)[:120]}")
                    print(f"❌ Rio Branco {dia:%d/%m}: {str(e)[:200]}")
            if not fontes:
                continue
            novos, mot, atendidas, lig = [], Counter(), set(), []
            for nome_f, lig_f in fontes:   # cada telefonia sozinha: atendida em outra empresa não tira a perdida desta
                abertos = {l["tel_chave"] for l in lista if l.get("tel_chave") and l["status"] in ABERTOS
                           and not str(l["cotacao"]).startswith(f"LIG-{dia:%Y%m%d}-")} | {n["tel_chave"] for n in novos}
                n_f, m_f, a_f = escolher(lig_f, dia, abertos)
                novos += n_f; mot.update(m_f); atendidas |= a_f; lig += lig_f
            sit = Counter(str(c.get("disposition")) for c in lig)
            por_loja = Counter(n["loja"] for n in novos)
            det["recebidas"] += len(lig)
            print(f"📞 {dia:%d/%m}: {len(lig)} recebidas ({', '.join(f'{k} {v}' for k, v in sit.most_common())}"
                  f"{'; ' + ', '.join(f'{n} {len(l)}' for n, l in fontes) if len(fontes) > 1 else ''}) · "
                  f"entram {len(novos)}" + (f" ({', '.join(f'{k} {v}' for k, v in sorted(por_loja.items()))})" if novos else "")
                  + (f" · {', '.join(f'{k} {v}' for k, v in mot.items())}" if mot else ""))
            # Já estava na lista (ligação perdida, ninguém mexeu) e depois foi atendido: sai da lista
            sair = [l for l in lista if l.get("origem") == "ligacao" and l.get("tel_chave") in atendidas
                    and l["status"] == "pendente" and not l.get("status_por") and l["data_cotacao"] <= dia.isoformat()
                    and not l.get("fora_controle")]
            if sair:
                print(f"   já estavam na lista e foram atendidos depois: {len(sair)} saem da lista")
            if dry:
                continue
            if novos:
                r = cli.post(f"{SUPABASE_URL}/rest/v1/ligacoes?on_conflict=cotacao",
                             headers=_h(chave_sb, {"Prefer": "resolution=ignore-duplicates,return=representation"}), json=novos)
                if r.status_code >= 300:
                    erros.append(f"{dia:%d/%m}: gravar {r.status_code}")
                    print(f"❌ Não gravei ({r.status_code}; rodou o SQL 42?)"); continue
                gravados = r.json()
                det["novos"] += len(gravados)
                ids_novos += [x["id"] for x in gravados if x.get("id")]
                lista += [{**n, "status": "pendente", "status_por": None} for n in novos]
            for l in sair:
                if not l.get("id"):
                    continue
                cli.patch(f"{SUPABASE_URL}/rest/v1/ligacoes?id=eq.{l['id']}", headers=_h(chave_sb, {"Prefer": "return=minimal"}),
                          json={"fora_controle": True}).raise_for_status()
                cli.post(f"{SUPABASE_URL}/rest/v1/ligacoes_historico", headers=_h(chave_sb, {"Prefer": "return=minimal"}),
                         json={"ligacao_id": l["id"], "quem": QUEM, "status": "pendente",
                               "obs": "Ligou de novo e foi atendido pela loja: saiu da lista"})
                l["fora_controle"] = True
                det["sairam"] += 1
        if not dry and det["novos"]:
            r = cli.post(f"{SUPABASE_URL}/rest/v1/rpc/distribuir_ligacoes", headers=_h(chave_sb), json={})
            det["divididos"] = int(r.json() or 0) if r.status_code < 300 else 0
            print(f"👥 Divididos entre os vendedores: {det['divididos']}")
            # Aviso NA HORA para quem recebeu a ligação (TI, 06/12/2026): ligação é muito importante
            try:
                import avisos_ligacoes as av
                a = av.avisar_ligacoes(cli, chave_sb, ids_novos, datetime.now(TZ).date())
                det["avisados"] = a.get("enviados", 0)
                print(f"🔔 Avisos de ligação enviados: {a.get('enviados', 0)} (para {a.get('pessoas', 0)} pessoa(s))")
            except Exception as e:
                print(f"⚠️ Não consegui mandar o aviso das ligações: {type(e).__name__}")
        if ESTADO_DC:
            det["rio_branco_api"], det["rio_branco_painel"] = ESTADO_DC["api"], ESTADO_DC["painel"]
            print(f"☎️ Rio Branco: {ESTADO_DC['api']} dia(s) pela API oficial, {ESTADO_DC['painel']} pelo relatório do painel")
        msg = (f"novos {det['novos']} · saíram {det['sairam']} · recebidas {det['recebidas']}"
               + (" · ERRO " + " | ".join(erros) if erros else ""))
        print(("❌ " if erros else "✅ ") + msg + (" (teste, nada gravado)" if dry else ""))
        registrar(cli, chave_sb, not erros, msg, dict(det, dias=[d.isoformat() for d in dias]), inicio, dry)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
