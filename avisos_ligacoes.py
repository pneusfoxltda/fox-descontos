"""
Avisos das Ligações das lojas no computador e no celular (notificação push do navegador).

6 avisos por dia (TI, 06/12/2026), acordado pelo Sync Televendas uns minutos antes e esperando a hora certa: manha1 8h (bom dia,
quantos recebeu), manha2 10h (pendentes), manha3 12h (almoço: a missão da tarde), tarde1 14h (bom almoço, focar nos pendentes),
tarde2 16h (quase encerrando, reforço), fim 17h55 (como foi o dia). Sábado: 8h, 10h e o resumo às 11h55. Ao tocar no aviso de
pendentes, a página abre com a Fernanda mostrando a lista (?pendentes=1). A ligação não atendida tem aviso na hora (ligacoes_voip.py). A Fernanda fala como uma coordenadora (decisão do TI, 24/11/2026):
  · vendedor: quantos clientes recebeu hoje, o de maior valor para começar, quantos faltam, se mudar a
    estratégia, e o resumo do fim do dia (ligações, agendamentos, mensagens, vendas);
  · gerente da loja: a loja e CADA vendedor (quem falou com quantos, quem não falou com nenhum, quem não
    entrou no sistema hoje) para ela cobrar;
  · gerente de todas as lojas (Jonathan) / admin: as lojas que não falaram com ninguém, as abaixo de 30%
    e o resumo da rede, com o nome do gerente de cada loja.
A mensagem vai no aviso (para quem ligou o aviso, tabela push_inscricoes, SQL 17) e fica guardada para a
Fernanda mostrar na página (tabela avisos_fernanda, SQL 23). Nada de nome ou telefone de CLIENTE: só
números, o valor e o nº da cotação. O aviso vai criptografado até o aparelho.
Vendedor de férias ou desativado não recebe. Sem custo: quem entrega é o serviço de avisos do
próprio navegador (Google, Apple, Microsoft).

A chave dos avisos (VAPID) é criada pelo próprio robô na 1ª vez e fica na tabela push_config,
que só a chave de serviço lê. O registro do GitHub Actions é público: aqui só se imprimem contagens.

Rodar à mão: TURNO=manha1|manha2|manha3|tarde1|tarde2|fim (sem TURNO = pelo horário) e DRY_RUN=1 (não envia).
Testes: python tests/test_avisos_ligacoes.py
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
TZ_LOJA = timezone(timedelta(hours=-4))          # Porto Velho
SITE = "https://fox-descontos.vercel.app"
LINK = SITE + "/ligacoes.html"
ABERTOS = ("pendente", "nao_atende", "retornar", "aguardando_wa", "agendou")
DIAS = 31


# ── Utilidades ────────────────────────────────────────────────────────────────
def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def de_b64u(s: str) -> bytes:
    s = str(s).strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def sb_headers(chave, extra=None):
    h = {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}
    h.update(extra or {})
    return h


def sb_get(cli, chave, caminho):
    """GET no Supabase em partes de 1000 (o máximo que o banco entrega por vez)."""
    linhas, sep = [], "&" if "?" in caminho else "?"
    while True:
        r = cli.get(f"{SUPABASE_URL}/rest/v1/{caminho}{sep}limit=1000&offset={len(linhas)}", headers=sb_headers(chave))
        if r.status_code == 404:
            raise RuntimeError("falta rodar o SQL 17_avisos_push.sql no Supabase")
        r.raise_for_status()
        parte = r.json()
        linhas += parte
        if len(parte) < 1000:
            return linhas


# ── Chave dos avisos (VAPID) ──────────────────────────────────────────────────
def nova_chave():
    k = ec.generate_private_key(ec.SECP256R1())
    privada = k.private_numbers().private_value.to_bytes(32, "big")
    publica = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return b64u(publica), b64u(privada)


def chave_privada(b64: str):
    return ec.derive_private_key(int.from_bytes(de_b64u(b64), "big"), ec.SECP256R1())


def jwt_vapid(endpoint: str, privada_b64: str, agora: int = None) -> str:
    """Assinatura VAPID (JWT ES256) que prova ao serviço de avisos que o aviso é nosso."""
    u = httpx.URL(endpoint)
    aud = f"{u.scheme}://{u.host}" + (f":{u.port}" if u.port else "")
    cab = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    corpo = b64u(json.dumps({"aud": aud, "exp": (agora or int(time.time())) + 12 * 3600, "sub": SITE},
                            separators=(",", ":")).encode())
    der = chave_privada(privada_b64).sign(f"{cab}.{corpo}".encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    return f"{cab}.{corpo}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def _hkdf(salt: bytes, ikm: bytes, info: bytes, n: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()[:n]


def criptografar(texto: bytes, p256dh_b64: str, auth_b64: str, salt: bytes = None, efemera=None) -> bytes:
    """Criptografia do aviso (RFC 8291, aes128gcm): só o aparelho da pessoa consegue ler."""
    ua_pub = de_b64u(p256dh_b64)
    segredo_auth = de_b64u(auth_b64)
    efemera = efemera or ec.generate_private_key(ec.SECP256R1())
    as_pub = efemera.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    compartilhado = efemera.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub))
    ikm = _hkdf(segredo_auth, compartilhado, b"WebPush: info\x00" + ua_pub + as_pub, 32)
    salt = salt or os.urandom(16)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    cifrado = AESGCM(cek).encrypt(nonce, texto + b"\x02", None)
    return salt + (4096).to_bytes(4, "big") + bytes([len(as_pub)]) + as_pub + cifrado


def enviar(cli, insc: dict, aviso: dict, publica_b64: str, privada_b64: str) -> int:
    corpo = criptografar(json.dumps(aviso, ensure_ascii=False).encode(), insc["p256dh"], insc["auth"])
    r = cli.post(insc["endpoint"], content=corpo, headers={
        "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
        "TTL": str(3 * 3600), "Urgency": "normal",
        "Authorization": f"vapid t={jwt_vapid(insc['endpoint'], privada_b64)}, k={publica_b64}"})
    return r.status_code


# ── Os números e o texto do aviso ─────────────────────────────────────────────
# 6 avisos por dia (TI, 06/12/2026): 3 de manhã e 3 à tarde. Sábado (loja fecha ao meio-dia): 8h, 10h e o resumo às 11h55.
TURNOS = ("manha1", "manha2", "manha3", "tarde1", "tarde2", "fim")
HORA_TURNO = {"manha1": (8, 0), "manha2": (10, 0), "manha3": (12, 0), "tarde1": (14, 0), "tarde2": (16, 0), "fim": (17, 55)}
HORA_FIM_SABADO = (11, 55)


def hora_do_turno(turno: str, dia: date) -> tuple:
    return HORA_FIM_SABADO if turno == "fim" and dia.weekday() == 5 else HORA_TURNO[turno]


def esperar_ate(agora: datetime, turno: str, manual: bool) -> int:
    """Segundos até a hora certa do aviso (no máximo 25 min): o despertador acorda este robô uns 10 a 15 min antes
    (7h45 → 8h, 9h45 → 10h, … 17h45 → 17h55). Rodada à mão ou de teste não espera."""
    if manual:
        return 0
    h, m = hora_do_turno(turno, agora.date())
    alvo = agora.replace(hour=h, minute=m, second=0, microsecond=0)
    seg = int((alvo - agora).total_seconds())
    return seg if 0 < seg <= 25 * 60 else 0


def esperar_ate_8h(agora: datetime, turno: str, manual: bool) -> int:   # nome antigo (testes)
    return esperar_ate(agora, turno, manual) if turno == "manha1" else 0


def turno_do_horario(agora: datetime) -> str:
    h = agora.hour + agora.minute / 60
    if agora.weekday() == 5 and h >= 11.25:
        return "fim"                                       # sábado: o resumo do dia sai às 11h55
    return ("manha1" if h < 9 else "manha2" if h < 11 else "manha3" if h < 13 else
            "tarde1" if h < 15 else "tarde2" if h < 17.25 else "fim")


def nome_curto(p: dict) -> str:
    n = (p.get("apelido") or p.get("nome") or "").strip().split(" ")[0]
    return n[:1].upper() + n[1:].lower() if n else ""


def nome_historico(p: dict) -> str:
    """O nome que fica no histórico quando a pessoa registra algo (igual ao marcar_ligacao do banco)."""
    return ((p.get("apelido") or "").strip() or (p.get("nome") or "").strip() or (p.get("email") or "")).lower()


def papel(p: dict) -> str:
    if "admin" in (p.get("funcoes") or []):
        return "admin"
    if p.get("papel_ligacoes") == "gerente":
        return "gerente" if p.get("loja") else "gerente_todas"
    return "vendedor" if p.get("papel_ligacoes") == "vendedor" or p.get("loja") else ""


def eh_robo(quem) -> bool:
    q = str(quem or "").lower()
    return q.startswith("robô") or q.startswith("robo") or q.startswith("divis")


def reais(v) -> str:
    s = f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + s


def faltam(n: int) -> str:
    return ("falta " if n == 1 else "faltam ") + plural(n, "cliente", "clientes")


def dia_da_lista(ligs: list, hoje: date):
    """A lista que 'entrou hoje': o dia de cotação mais recente até ontem (o robô importa D em D+1)."""
    ontem = (hoje - timedelta(days=1)).isoformat()
    dias = [l["data_cotacao"] for l in ligs if l.get("data_cotacao") and l["data_cotacao"] <= ontem]
    return max(dias) if dias else None


def recebido_hoje(l: dict, hoje: date, dia) -> bool:
    """Entrou na lista hoje: as cotações do dia da lista (ontem) + as ligações não atendidas de hoje (entram na hora)."""
    if l.get("origem") == "ligacao":
        return l.get("data_cotacao") == hoje.isoformat()
    return bool(dia) and l.get("data_cotacao") == dia


def de_onde(l: dict, p: dict) -> str:
    """'ligacao' (ligação não atendida) · 'meu' (orçamento que a própria pessoa fez) · 'divisao' (recebido na divisão:
    cotação do gerente, de outro vendedor ou do televendas)."""
    if l.get("origem") == "ligacao":
        return "ligacao"
    op = str(l.get("operador") or "").strip().lower().split(" ")[0]
    nomes = {str(p.get(k) or "").strip().lower().split(" ")[0] for k in ("apelido", "nome")} - {""}
    return "meu" if l.get("origem") == "loja" and op and op in nomes else "divisao"


def origem_pendentes(pend: list, p: dict) -> str:
    """'3 dos seus orçamentos, 2 ligações não atendidas e 1 recebido na divisão'"""
    c = {"meu": 0, "ligacao": 0, "divisao": 0}
    for l in pend:
        c[de_onde(l, p)] += 1
    partes = ([plural(c["meu"], "dos seus orçamentos", "dos seus orçamentos")] if c["meu"] else []) + \
             ([plural(c["ligacao"], "ligação não atendida", "ligações não atendidas")] if c["ligacao"] else []) + \
             ([plural(c["divisao"], "recebido na divisão", "recebidos na divisão")] if c["divisao"] else [])
    return _lista_nomes(partes) if partes else ""


def numeros(lista: list, hoje: date, dia=None) -> dict:
    """Números de um grupo de clientes (de um vendedor, de uma loja ou da rede)."""
    h = hoje.isoformat()
    do_dia = [l for l in lista if recebido_hoje(l, hoje, dia)]
    pessoa = lambda l: l["status"] != "pendente" and not eh_robo(l.get("status_por"))
    pend_dia = [l for l in do_dia if l["status"] == "pendente"]
    top = max(pend_dia or [l for l in lista if l["status"] == "pendente"] or [None],
              key=lambda l: float(l.get("valor") or 0) if l else 0)
    return {
        "dia": len(do_dia),                                                     # clientes que entraram hoje
        "falou": sum(1 for l in do_dia if pessoa(l)),                           # já tiveram contato de alguém
        "pend": len(pend_dia),                                                  # da lista de hoje, sem contato
        "pend_todos": sum(1 for l in lista if l["status"] == "pendente"),
        "antigos": sum(1 for l in lista if l["status"] == "pendente" and not recebido_hoje(l, hoje, dia)),
        "ligacoes": sum(1 for l in do_dia if l.get("origem") == "ligacao"),
        "ligou": sum(1 for l in do_dia if l["status"] in ("nao_atende", "retornar", "sem_interesse") and pessoa(l)),
        "nao": sum(1 for l in lista if l["status"] == "nao_atende"),
        "msg": sum(1 for l in do_dia if l["status"] == "aguardando_wa"),
        "agend": sum(1 for l in do_dia if l["status"] == "agendou" and pessoa(l)),
        "ganha": sum(1 for l in do_dia if l["status"] == "venda_ganha"),
        "perdida": sum(1 for l in do_dia if l["status"] == "venda_perdida"),
        "ag_hoje": sum(1 for l in lista if l["status"] == "agendou" and l.get("agendado_para") == h),
        "ag_atras": sum(1 for l in lista if l["status"] == "agendou" and l.get("agendado_para") and l["agendado_para"] < h),
        "top": top,
    }


def resultado(n: dict) -> str:
    """'Resultado: 1 venda, 2 agendaram e 1 aguardando retorno no WhatsApp.' (só o que aconteceu)"""
    partes = [x for x in (plural(n["ganha"], "venda", "vendas") if n["ganha"] else "",
                          ("1 agendou" if n["agend"] == 1 else f"{n['agend']} agendaram") if n["agend"] else "",
                          f"{n['msg']} aguardando retorno no WhatsApp" if n["msg"] else "",
                          plural(n["ligou"], "ligação sem agendar", "ligações sem agendar") if n["ligou"] else "",
                          plural(n["perdida"], "venda perdida", "vendas perdidas") if n["perdida"] else "") if x]
    return ("Resultado: " + _lista_nomes(partes) + ".") if partes else "Ainda sem venda ou agendamento hoje."


def _linhas_vendedores(meus: list, vendedores: list, hoje: date, dia) -> list:
    """['Lurdes falou com 5 (faltam 3)', 'Ana ainda não falou com nenhum (8)'] · piores primeiro."""
    out = []
    for v in vendedores:
        n = numeros([l for l in meus if l.get("responsavel_id") == v["id"]], hoje, dia)
        if not n["dia"]:
            continue
        nome = nome_curto(v)
        if not n["falou"]:
            out.append((0, -n["dia"], f"{nome} ainda não falou com nenhum ({n['dia']})"))
        elif n["pend"]:
            out.append((n["falou"] / n["dia"], 0, f"{nome} falou com {n['falou']} ({faltam(n['pend'])})"))
        else:
            out.append((2, 0, f"{nome} falou com todos os {n['dia']} 👏"))
    return [t for _, _, t in sorted(out)]


def _lista_nomes(nomes: list) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def montar_aviso(turno: str, p: dict, ligs: list, hoje: date, ctx: dict = None):
    """Mensagem da Fernanda para uma pessoa. São SEMPRE 4 por dia (decisão do TI, 24/11/2026):
      · vendedor: lembrete dos clientes dele e, no fim do dia, como foi o dia dele (para ficar ciente);
      · gerente da loja: aviso sobre os vendedores dele;
      · Jonathan (gerente de todas) e admin: resumo de tudo o que está acontecendo nas lojas.
    Só não manda para quem não tem nenhum cliente na lista (ou está de férias / desativado).
    Vai no aviso do computador/celular e aparece na raposa da página das Ligações.
    Fala o nome dos vendedores e das lojas, mas NUNCA nome ou telefone de cliente."""
    ctx = ctx or {}
    pap, nome = papel(p), nome_curto(p)
    if not pap or not p.get("ativo", True) or (pap == "vendedor" and p.get("ferias")):
        return None
    dia = dia_da_lista(ligs, hoje)
    oi = f", {nome}" if nome else ""
    ativos_hoje = ctx.get("ativos_hoje") or set()
    vendedores = ctx.get("vendedores") or []
    saud = {"manha1": "Bom dia", "manha2": "Já são 10h", "manha3": "Hora do almoço", "tarde1": "Boa tarde",
            "tarde2": "Já são 16h", "fim": "Como foi o seu dia"}[turno]
    titulo = f"🦊 {saud}{oi}!" if turno != "fim" else f"🦊 Como foi o seu dia{oi}"

    def resumo_dia(n):   # "X ligações, X mensagens no WhatsApp, X agendamentos e X vendas"
        return (f"{plural(n['ligou'], 'ligação', 'ligações')} sem agendar, {plural(n['msg'], 'mensagem', 'mensagens')} no WhatsApp esperando retorno, "
                f"{plural(n['agend'], 'agendamento', 'agendamentos')}, {plural(n['ganha'], 'venda', 'vendas')} e {plural(n['perdida'], 'venda perdida', 'vendas perdidas')}")

    # ── VENDEDOR: os clientes dele ──
    if pap == "vendedor":
        meus = [l for l in ligs if l.get("responsavel_id") == p["id"]]
        if not meus:
            return None
        n = numeros(meus, hoje, dia)
        ag = f" 📅 Hoje tem {plural(n['ag_hoje'], 'cliente agendado', 'clientes agendados')} para vir na loja: confirme pelo WhatsApp!" if n["ag_hoje"] else ""
        atras = f" ⚠️ {plural(n['ag_atras'], 'agendamento passou', 'agendamentos passaram')} da data: ligue e dê o resultado." if n["ag_atras"] else ""
        top = n["top"]
        maior = f" O de maior valor é {reais(top['valor'])} (cotação {top.get('cotacao')})." if top and n["pend_todos"] else ""
        pend = [l for l in meus if l["status"] == "pendente"]
        de = origem_pendentes(pend, p)
        ver = " Toque aqui que eu te mostro a lista. 👇" if pend else ""
        lig = (" 📞 1 cliente ligou para a loja e não foi atendido: retorne primeiro!" if n["ligacoes"] == 1 else
               f" 📞 {n['ligacoes']} clientes ligaram para a loja e não foram atendidos: retorne primeiro!") if n["ligacoes"] and turno == "manha1" else ""
        if turno == "manha1":
            corpo = ((f"Você recebeu {plural(n['dia'], 'cliente', 'clientes')} hoje." if n["dia"] else "Hoje não chegou cliente novo para você.") +
                     (f" Que tal começar agora ligando (ou mandando mensagem)?{maior}" if n["pend_todos"] else "") +
                     (f" Ainda tem {plural(n['antigos'], 'cliente', 'clientes')} de dias anteriores sem contato." if n["antigos"] else "") +
                     lig + ag + atras + " Tenha um excelente dia, conto contigo: vamos vender muito juntos! 💪")
        elif turno == "manha2":
            corpo = ((f"Você ainda tem {plural(len(pend), 'cliente pendente', 'clientes pendentes')} de contato" + (f" ({de})" if de else "") + "." + ver)
                     if pend else "Você já falou com todos os seus clientes. Mandou bem! 👏") + lig + \
                    (f" {plural(n['nao'], 'cliente não atendeu', 'clientes não atenderam')}: tente pelo WhatsApp." if n["nao"] else "") + ag
        elif turno == "manha3":
            corpo = ("Você está indo para o almoço, bom apetite! 🍽️ " +
                     (f"Mas lembre que à tarde temos uma missão: {plural(len(pend), 'cliente ainda sem contato', 'clientes ainda sem contato')}" + (f" ({de})" if de else "") + "." + ver
                      if pend else "E com a manhã fechada: todos os seus clientes já tiveram contato. 👏") + atras)
        elif turno == "tarde1":
            corpo = ("Espero que tenha tido um bom almoço! 😊 " +
                     (f"Agora vamos focar em finalizar os clientes que ainda estão pendentes de contato: {len(pend)}" + (f" ({de})" if de else "") + "." + ver
                      if pend else "Todos os seus clientes já tiveram contato: agora é retomar quem não atendeu e confirmar os agendados.") +
                     (f" {plural(n['nao'], 'não atendeu', 'não atenderam')}: tente pelo WhatsApp." if n["nao"] else "") + ag + atras)
        elif turno == "tarde2":
            corpo = ("Já estamos quase encerrando o nosso expediente. ⏳ " +
                     (f"Reforço: ainda {'tem 1 cliente pendente' if len(pend) == 1 else f'tem {len(pend)} clientes pendentes'} de contato" + (f" ({de})" if de else "") + "." + ver
                      if pend else "Você já falou com todos os seus clientes hoje. Mandou bem! 👏") + atras)
        else:   # 17h55 (sábado 11h55): como foi o dia dele
            ficou = "ficou 1 pendente" if n["pend"] == 1 else f"ficaram {n['pend']} pendentes"
            corpo = (f"Você recebeu {plural(n['dia'], 'cliente', 'clientes')}" + (f" ({plural(n['ligacoes'], 'ligação não atendida', 'ligações não atendidas')})" if n["ligacoes"] else "") +
                     f", entrou em contato com {n['falou']} e {ficou}. " if n["dia"] else "Hoje não chegou cliente novo. ") + \
                    resultado(n) + \
                    (f" Ainda {faltam(n['pend_todos'])} sem contato no total." if n["pend_todos"] else " Todos tiveram contato. 👏") + \
                    " Obrigada pelo empenho! Amanhã vamos com tudo. 💪"

    # ── GERENTE DA LOJA: os vendedores dele ──
    elif pap == "gerente":
        loja = p.get("loja")
        meus = [l for l in ligs if l.get("loja") == loja]
        if not meus:
            return None
        n = numeros(meus, hoje, dia)
        vs = [v for v in vendedores if v.get("loja") == loja and v.get("ativo", True) and not v.get("ferias")]
        linhas = _linhas_vendedores(meus, vs, hoje, dia)
        lista_v = " · ".join(linhas[:8])
        sumidos = [nome_curto(v) for v in vs if nome_historico(v) not in ativos_hoje and
                   any(l.get("responsavel_id") == v["id"] and l["status"] == "pendente" for l in meus)]
        cobrar = f" {_lista_nomes(sumidos)} ainda não {'entrou' if len(sumidos) == 1 else 'entraram'} hoje no sistema de ligações." if sumidos else ""
        if turno == "manha1":
            div = {}
            for l in meus:
                if l.get("data_cotacao") == dia and l.get("responsavel_id"):
                    div[l["responsavel_id"]] = div.get(l["responsavel_id"], 0) + 1
            nomes = {v["id"]: nome_curto(v) for v in vendedores}
            divisao = ", ".join(f"{nomes.get(i, '?')} {c}" for i, c in sorted(div.items(), key=lambda x: -x[1]))
            corpo = ((f"Sua loja recebeu hoje {plural(n['dia'], 'cliente', 'clientes')}" + (f" ({divisao})" if divisao else "") + "." if n["dia"] else
                      "Hoje não chegou cliente novo para a sua loja.") +
                     (f" Ainda tem {plural(n['antigos'], 'cliente', 'clientes')} de dias anteriores sem contato." if n["antigos"] else "") +
                     (f" 📅 {plural(n['ag_hoje'], 'cliente agendado', 'clientes agendados')} para vir hoje." if n["ag_hoje"] else "") +
                     " Vamos começar cedo com os vendedores? Quanto mais rápido o contato, mais vendas para a meta da loja! 💪")
        elif turno == "manha2":
            if n["dia"] and not n["falou"]:
                corpo = f"Os vendedores ainda não entraram em contato com nenhum dos {n['dia']} clientes de hoje. Vamos agir, temos que vender muito para a meta da loja!"
            else:
                corpo = (f"Como estão os vendedores: {lista_v}." if lista_v else f"Ainda {faltam(n['pend_todos'])} sem contato." if n["pend_todos"] else "Todos os clientes já tiveram contato. 👏") + \
                        (" Vamos falar com quem está atrasado? Temos que vender muito para a meta da loja!" if n["pend_todos"] else "")
            corpo += cobrar
        elif turno in ("manha3", "tarde1", "tarde2"):
            corpo = ({"manha3": "Antes do almoço, como estão os vendedores? ", "tarde1": "Tudo bem por aí? Que tal falarmos de novo com os vendedores? ",
                      "tarde2": "Já estamos quase encerrando o expediente. "}[turno] +
                     (f"Os clientes de hoje estão assim: {lista_v}." if lista_v else f"Ainda {faltam(n['pend_todos'])} sem contato." if n["pend_todos"] else "Todos os clientes já tiveram contato. 👏") +
                     (" Eles têm até as 17h: quanto mais rápido, mais chance de converter em venda." if n["pend_todos"] else "") + cobrar +
                     (f" ⚠️ {plural(n['ag_atras'], 'agendamento atrasado', 'agendamentos atrasados')} sem resultado." if n["ag_atras"] else ""))
        else:
            corpo = (f"Hoje finalizamos assim: {resumo_dia(n)}." +
                     (f" Por vendedor: {lista_v}." if lista_v else "") +
                     (f" {_lista_nomes(sumidos)} não {'entrou' if len(sumidos) == 1 else 'entraram'} hoje no sistema de ligações: vamos cobrar?" if sumidos else "") +
                     (f" Ainda dá tempo de converter os {n['pend_todos']} que faltam. Conto contigo!" if n["pend_todos"] else " Todos os clientes tiveram contato. 👏"))

    # ── JONATHAN (gerente de todas as lojas) e ADMIN: resumo de tudo nas lojas (TI, 06/12/2026) ──
    else:
        if not ligs:
            return None
        corpo, titulo = aviso_rede(turno, ligs, hoje, dia, ctx, oi, titulo)
    return {"titulo": titulo, "corpo": corpo.strip(), "url": LINK + ("?pendentes=1" if turno in ("manha2", "manha3", "tarde1", "tarde2") else ""),
            "tag": "fe-lig-" + turno}


# ── Rede (Jonathan e admin) · TI, 06/12/2026 ──────────────────────────────────────────────────────────────
def _quando(h: dict):
    try:
        return datetime.fromisoformat(str(h.get("quando")).replace("Z", "+00:00")).astimezone(TZ_LOJA)
    except (TypeError, ValueError):
        return None


def contatos_de_hoje(ligs: list, hist: list, hoje: date) -> list:
    """[(ligacao, quem, quando)] · o 1º registro de PESSOA (não robô/divisão) de cada cliente hoje."""
    por_id = {l["id"]: l for l in ligs}
    vistos, out = set(), []
    for h in sorted(hist, key=lambda h: str(h.get("quando") or "")):
        q, w = _quando(h), str(h.get("quem") or "")
        if not q or q.date() != hoje or eh_robo(w) or h.get("ligacao_id") not in por_id or h["ligacao_id"] in vistos:
            continue
        if str(h.get("obs") or "").lower().startswith(("responsável", "responsavel", "férias", "ferias", "divis")):
            continue
        vistos.add(h["ligacao_id"])
        out.append((por_id[h["ligacao_id"]], w.strip().lower(), q))
    return out


def tempo(minutos: float) -> str:
    m = int(round(minutos))
    return f"{m} min" if m < 60 else f"{m // 60}h{m % 60:02d}"


def aviso_rede(turno: str, ligs: list, hoje: date, dia, ctx: dict, oi: str, titulo: str):
    """Jonathan / admin: 8h a divisão · 10h quem não está trabalhando · 12h resumo da manhã e quem cobrar · 14h quais lojas
    estão trabalhando (%) · 16h o que mudou desde as 14h · 17h55 o dia: % por loja, 3 melhores e 3 piores vendedores e as
    ligações não atendidas (quantas retornadas e quanto tempo demorou)."""
    gerentes = ctx.get("gerentes") or {}
    hist = ctx.get("hist") or []
    n = numeros(ligs, hoje, dia)
    lojas = []
    for lj in sorted({l["loja"] for l in ligs if l.get("loja")}):
        nl = numeros([l for l in ligs if l.get("loja") == lj], hoje, dia)
        if nl["dia"] or nl["pend_todos"]:
            lojas.append((lj, nl))
    pct = lambda nl: round(100 * nl["falou"] / nl["dia"]) if nl["dia"] else 100
    ger = lambda lj: f" (gerente {gerentes[lj]})" if gerentes.get(lj) else ""
    com = [(lj, nl) for lj, nl in lojas if nl["dia"]]
    zerados = [lj for lj, nl in com if not nl["falou"]]
    fracos = [lj for lj, nl in com if nl["falou"] and pct(nl) < 30]
    trabalhando = sorted([(lj, nl) for lj, nl in com if nl["falou"]], key=lambda x: -pct(x[1]))
    quadro = lambda lst: ", ".join(f"{lj} {pct(nl)}% ({nl['falou']}/{nl['dia']})" for lj, nl in lst)
    cobrar = zerados + fracos
    if turno == "manha1":
        corpo = ((f"Hoje as lojas receberam {plural(n['dia'], 'cliente', 'clientes')}, divididos assim: " +
                  ", ".join(f"{lj} {nl['dia']}" for lj, nl in sorted(com, key=lambda x: -x[1]['dia'])) + "." if n["dia"] else
                  "Hoje não chegou cliente novo para as lojas.") +
                 (f" 📞 {plural(n['ligacoes'], 'é ligação não atendida', 'são ligações não atendidas')}." if n["ligacoes"] else "") +
                 (f" Ainda tem {plural(n['antigos'], 'cliente', 'clientes')} de dias anteriores sem contato." if n["antigos"] else ""))
    elif turno == "manha2":
        if not cobrar:
            corpo = f"As lojas estão trabalhando: {quadro(trabalhando)}. 👏" if trabalhando else "Ainda sem clientes de hoje nas lojas."
        else:
            corpo = ((("🚨 Não entraram em contato com ninguém hoje: " + ", ".join(lj + ger(lj) for lj in zerados) + ".") if zerados else "") +
                     ((" Entraram em contato com poucos (menos de 30%): " + ", ".join(f"{lj}{ger(lj)} {pct(dict(com)[lj])}%" for lj in fracos) + ".") if fracos else "")).strip()
            if trabalhando:
                corpo += f" Trabalhando: {quadro(trabalhando)}."
    elif turno == "manha3":
        corpo = (f"Resumo da manhã: {n['falou']} de {n['dia']} clientes com contato ({pct(n)}%), {plural(n['agend'], 'agendamento', 'agendamentos')} e "
                 f"{plural(n['ganha'], 'venda', 'vendas')}." if n["dia"] else "Resumo da manhã: sem clientes novos hoje.") + \
                (" Aconselho cobrar " + _lista_nomes([lj + ger(lj) for lj in cobrar]) + ": " +
                 ("não estão" if len(cobrar) > 1 else "não está") + " entrando em contato com os clientes de hoje." if cobrar else " Todas as lojas trabalharam de manhã. 👏")
    elif turno == "tarde1":
        titulo = f"🦊 Boa tarde{oi}, tudo bem?"
        if not com:
            corpo = "Já estamos na parte da tarde. Hoje não tem cliente novo nas lojas."
        elif not zerados:
            corpo = f"Já estamos na parte da tarde e todas as lojas estão trabalhando: {quadro(trabalhando)}."
        else:
            corpo = (f"Já estamos na parte da tarde. Estão trabalhando: {quadro(trabalhando)}." if trabalhando else "Já estamos na parte da tarde e nenhuma loja entrou em contato com os clientes de hoje.") + \
                    " Ainda sem nenhum contato: " + ", ".join(lj + ger(lj) for lj in zerados) + "."
    elif turno == "tarde2":
        desde = datetime(hoje.year, hoje.month, hoje.day, 14, 0, tzinfo=TZ_LOJA)
        depois = [(l, q) for l, _, q in contatos_de_hoje(ligs, hist, hoje) if q >= desde]
        por = {}
        for l, _ in depois:
            por[l.get("loja")] = por.get(l.get("loja"), 0) + 1
        if not depois:
            corpo = "Depois do último aviso (14h) não teve mudança: está tudo igual. "
        else:
            corpo = "Depois do último aviso (14h): " + ", ".join(f"{lj} +{k} {'contato' if k == 1 else 'contatos'}" for lj, k in sorted(por.items(), key=lambda x: -x[1])) + ". "
        corpo += (f"Agora: {quadro(trabalhando)}." if trabalhando else "") + \
                 (" Ainda sem nenhum contato: " + ", ".join(lj + ger(lj) for lj in zerados) + "." if zerados else "")
    else:   # 17h55: como foi o dia
        titulo = f"🦊 Como foi o dia nas lojas{oi}"
        contatos = contatos_de_hoje(ligs, hist, hoje)
        corpo = ((f"Trabalho das lojas hoje: {quadro(sorted(com, key=lambda x: -pct(x[1])))}. Rede: {pct(n)}% ({n['falou']}/{n['dia']}). " if com else "Hoje não teve cliente novo. ") +
                 resultado(n) + " ")
        # 3 melhores e 3 piores vendedores (contatos de hoje nos clientes deles)
        vend = [v for v in ctx.get("vendedores") or [] if v.get("ativo", True) and not v.get("ferias")]
        feitos = {}
        for l, quem, _ in contatos:
            feitos[quem] = feitos.get(quem, 0) + 1
        linhas = []
        for v in vend:
            meus = [l for l in ligs if l.get("responsavel_id") == v["id"]]
            tem = sum(1 for l in meus if recebido_hoje(l, hoje, dia) or l["status"] == "pendente")
            if tem:
                linhas.append((feitos.get(nome_historico(v), 0), tem, f"{nome_curto(v)} ({v.get('loja') or ''})"))
        if linhas:
            melhores = sorted([x for x in linhas if x[0]], key=lambda x: (-x[0], x[1]))[:3]
            piores = sorted([x for x in linhas if x not in melhores], key=lambda x: (x[0], -x[1]))[:3]
            if melhores:
                corpo += "🏆 Destaques: " + ", ".join(f"{nm} {k} {'contato' if k == 1 else 'contatos'}" for k, _, nm in melhores) + ". "
            if piores:
                corpo += "⚠️ Fizeram menos: " + ", ".join(f"{nm} {'nenhum contato' if k == 0 else str(k) + (' contato' if k == 1 else ' contatos')} ({t} na lista)" for k, t, nm in piores) + ". "
        # Ligações não atendidas de hoje: quantas retornadas e quanto tempo depois de entrar no sistema
        lig_hoje = [l for l in ligs if l.get("origem") == "ligacao" and l.get("data_cotacao") == hoje.isoformat()]
        if lig_hoje:
            prim = {l["id"]: q for l, _, q in contatos if l.get("origem") == "ligacao"}
            esperas = []
            for l in lig_hoje:
                if l["id"] in prim and l.get("criado_em"):
                    try:
                        c = datetime.fromisoformat(str(l["criado_em"]).replace("Z", "+00:00"))
                        esperas.append(max(0, (prim[l["id"]] - c).total_seconds() / 60))
                    except ValueError:
                        pass
            ret = sum(1 for l in lig_hoje if l["id"] in prim)
            corpo += (f"📞 Ligações não atendidas: {len(lig_hoje)}, a equipe retornou {ret}" +
                      (f" (em média {tempo(sum(esperas) / len(esperas))} depois de entrar no sistema)" if esperas else "") +
                      (f" e {len(lig_hoje) - ret} {'ficou' if len(lig_hoje) - ret == 1 else 'ficaram'} sem retorno." if len(lig_hoje) > ret else ". 👏"))
    return corpo, titulo


# ── Aviso NA HORA da ligação não atendida (TI, 06/12/2026; chamado pelo ligacoes_voip.py) ─────────────────
DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def aviso_ligacao(l: dict, p: dict, hoje: date) -> dict:
    """'Você recebeu um cliente que ligou para a sua loja e não foi atendido.' Tocar abre a página direto nesse cliente.
    Sem nome nem telefone do cliente: só a hora da ligação."""
    nome = nome_curto(p)
    hora = str(l.get("ligacao_hora") or "")[:5]
    d = l.get("data_cotacao") or hoje.isoformat()
    quando = "" if d == hoje.isoformat() else " no sábado" if date.fromisoformat(d).weekday() == 5 else \
             " ontem" if d == (hoje - timedelta(days=1)).isoformat() else f" na {DIAS_SEMANA[date.fromisoformat(d).weekday()]}"
    ura = l.get("ligacao_tipo") == "ura"
    return {"titulo": f"📞 Ligação não atendida{', ' + nome if nome else ''}!",
            "corpo": (f"Você recebeu um cliente que ligou para a sua loja{quando}{' às ' + hora if hora else ''} e "
                      + ("ficou retido na URA" if ura else "não foi atendido") + ". Consegue retornar agora? Toque aqui que eu te levo direto nele. 👇"),
            "url": f"{LINK}?cliente={l['id']}", "tag": f"fe-lig-ligacao-{l['id']}"}


def mandar_avisos(cli, chave, avisos: dict, dry: bool = False) -> dict:
    """Manda {perfil_id: aviso} para os aparelhos de cada pessoa (push_inscricoes). Sem a chave dos avisos, não manda."""
    out = {"enviados": 0, "removidos": 0, "falhas": 0}
    avisos = {k: v for k, v in avisos.items() if v}
    if not avisos:
        return out
    conf = sb_get(cli, chave, "push_config?select=chave_publica,chave_privada&id=eq.1")
    if not conf:
        return out
    publica, privada = conf[0]["chave_publica"], conf[0]["chave_privada"]
    ids = ",".join(sorted(avisos))
    for insc in sb_get(cli, chave, f"push_inscricoes?select=id,perfil_id,endpoint,p256dh,auth,falhas&perfil_id=in.({ids})"):
        aviso = avisos.get(insc["perfil_id"])
        if not aviso:
            continue
        if dry:
            out["enviados"] += 1
            continue
        try:
            st = enviar(cli, insc, aviso, publica, privada)
        except httpx.HTTPError:
            st = 0
        if st in (200, 201, 202):
            out["enviados"] += 1
        elif st in (404, 410):
            out["removidos"] += 1
            cli.delete(f"{SUPABASE_URL}/rest/v1/push_inscricoes?id=eq.{insc['id']}", headers=sb_headers(chave))
        else:
            out["falhas"] += 1
    return out


def avisar_ligacoes(cli, chave, ids: list, hoje: date, dry: bool = False) -> dict:
    """As ligações não atendidas que acabaram de entrar (já divididas): avisa o responsável de cada uma, no aparelho e na
    raposa da página (avisos_fernanda, turno 'lig-ID')."""
    if not ids:
        return {"enviados": 0}
    ligs = sb_get(cli, chave, "ligacoes?select=id,loja,responsavel_id,data_cotacao,ligacao_hora,ligacao_tipo"
                              f"&id=in.({','.join(str(i) for i in ids)})")
    resp = sorted({l["responsavel_id"] for l in ligs if l.get("responsavel_id")})
    if not resp:
        return {"enviados": 0, "sem_responsavel": len(ligs)}
    pessoas = {p["id"]: p for p in sb_get(cli, chave, f"perfis?select=id,nome,apelido,ativo,ferias&id=in.({','.join(resp)})")}
    avisos, guardar = {}, []
    for l in sorted(ligs, key=lambda x: (x.get("data_cotacao") or "", x.get("ligacao_hora") or "")):
        p = pessoas.get(l.get("responsavel_id"))
        if not p or not p.get("ativo", True) or p.get("ferias"):
            continue
        a = aviso_ligacao(l, p, hoje)
        avisos[p["id"]] = a                                   # o aparelho mostra a mais nova de cada pessoa
        guardar.append({"perfil_id": p["id"], "dia": hoje.isoformat(), "turno": f"lig-{l['id']}", "titulo": a["titulo"], "texto": a["corpo"]})
    if guardar and not dry:
        try:
            cli.post(f"{SUPABASE_URL}/rest/v1/avisos_fernanda?on_conflict=perfil_id,dia,turno",
                     headers=sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}), json=guardar)
        except httpx.HTTPError:
            pass
    out = mandar_avisos(cli, chave, avisos, dry)
    out["pessoas"] = len(avisos)
    return out


# ── Registro da rodada (🩺 Monitor; só contagens) ─────────────────────────────
def registrar(ok: bool, mensagem: str, detalhes: dict, teste: bool, inicio: datetime):
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        return
    corpo = {"robo": "avisos_ligacoes", "ok": ok, "teste": teste, "inicio": inicio.isoformat(),
             "fim": datetime.now(timezone.utc).isoformat(), "conferidos": detalhes.get("aparelhos"),
             "encontrados": detalhes.get("enviados"), "mensagem": (mensagem or "")[:300] or None, "detalhes": detalhes}
    try:
        with httpx.Client(timeout=20) as cli:
            r = cli.post(f"{SUPABASE_URL}/rest/v1/robo_execucoes", headers=sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
            if r.status_code == 400:      # SQL 18 ainda não rodou
                corpo.pop("detalhes")
                cli.post(f"{SUPABASE_URL}/rest/v1/robo_execucoes", headers=sb_headers(chave, {"Prefer": "return=minimal"}), json=corpo)
    except Exception as e:
        print(f"⚠️ Não consegui registrar a rodada: {type(e).__name__}")


DETALHES = {}


def rodar() -> int:
    inicio = datetime.now(timezone.utc)
    DETALHES.clear()
    teste = os.environ.get("DRY_RUN", "") == "1"
    try:
        codigo = main()
    except Exception as e:      # mensagem curta, sem dados de clientes
        print(f"❌ Erro: {type(e).__name__}: {str(e)[:200]}")
        registrar(False, f"{type(e).__name__}: {str(e)[:200]}", DETALHES, teste, inicio)
        return 1
    registrar(codigo == 0, None if codigo == 0 else "rodada terminou com erro", DETALHES, teste, inicio)
    return codigo


def ja_enviado(cli, chave, turno: str, hoje: date) -> bool:
    """Já houve rodada de verdade (não teste) deste turno hoje? (lê o registro das rodadas)"""
    inicio_dia = datetime(hoje.year, hoje.month, hoje.day, tzinfo=TZ_LOJA).astimezone(timezone.utc).isoformat()
    try:
        r = cli.get(f"{SUPABASE_URL}/rest/v1/robo_execucoes", headers=sb_headers(chave), params={
            "select": "detalhes", "robo": "eq.avisos_ligacoes", "ok": "eq.true", "teste": "eq.false",
            "inicio": f"gte.{inicio_dia}", "limit": "50"})
        if r.status_code != 200:
            return False
        return any((x.get("detalhes") or {}).get("turno") == turno and not (x.get("detalhes") or {}).get("repetido")
                   for x in r.json())
    except httpx.HTTPError:
        return False


def guardar_para_fernanda(cli, chave, avisos: dict, turno: str, hoje: date, dry: bool):
    """Guarda a mensagem de cada pessoa para a Fernanda mostrar na página (SQL 23). Sem o SQL, só não guarda."""
    linhas = [{"perfil_id": pid, "dia": hoje.isoformat(), "turno": turno, "titulo": a["titulo"], "texto": a["corpo"]}
              for pid, a in avisos.items() if a]
    DETALHES["mensagens_fernanda"] = len(linhas)
    if dry or not linhas:
        return
    try:
        r = cli.post(f"{SUPABASE_URL}/rest/v1/avisos_fernanda?on_conflict=perfil_id,dia,turno",
                     headers=sb_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"}), json=linhas)
        if r.status_code in (404, 400):
            print("⚠️ Falta rodar o SQL 23 (mensagens da Fernanda na página): os avisos saem só no computador/celular.")
            return
        r.raise_for_status()
        antigo = (hoje - timedelta(days=15)).isoformat()
        cli.delete(f"{SUPABASE_URL}/rest/v1/avisos_fernanda?dia=lt.{antigo}", headers=sb_headers(chave))
        print(f"🦊 Mensagens guardadas para a Fernanda: {len(linhas)}")
    except httpx.HTTPError as e:
        print(f"⚠️ Não consegui guardar as mensagens da Fernanda: {type(e).__name__}")


# ── Principal ─────────────────────────────────────────────────────────────────
def main() -> int:
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    if not chave:
        print("❌ Falta o segredo SUPABASE_SERVICE_KEY no GitHub")
        return 1
    dry = os.environ.get("DRY_RUN", "") == "1"
    agora = datetime.now(TZ_LOJA)
    hoje = agora.date()
    # Avisos só de segunda a sábado (decisão do TI). Em 29/11/2026 um disparo à mão num domingo mandou o aviso do fim do dia.
    if agora.weekday() == 6 and not dry:
        print("😴 Domingo: sem avisos (só de segunda a sábado).")
        return 0
    turno = (os.environ.get("TURNO", "") or "").strip() or turno_do_horario(agora)
    if turno not in TURNOS:
        print(f"❌ Turno desconhecido: {turno}")
        return 1
    print(f"🕗 Turno: {turno} · {agora.strftime('%d/%m %H:%M')}" + (" (teste: não envia)" if dry else ""))
    # Cada aviso sai na hora certa (8h, 10h, 12h, 14h, 16h, 17h55): o despertador acorda este robô uns minutos antes
    espera = esperar_ate(agora, turno, dry or bool((os.environ.get("TURNO", "") or "").strip()))
    if espera:
        print(f"⏳ Este aviso sai às {'%dh%02d' % hora_do_turno(turno, hoje)}: esperando {espera // 60} min")
        time.sleep(espera)

    with httpx.Client(timeout=30) as cli:
        conf = sb_get(cli, chave, "push_config?select=chave_publica,chave_privada&id=eq.1")
        if conf:
            publica, privada = conf[0]["chave_publica"], conf[0]["chave_privada"]
        else:
            publica, privada = nova_chave()
            if not dry:
                cli.post(f"{SUPABASE_URL}/rest/v1/push_config", headers=sb_headers(chave, {"Prefer": "return=minimal"}),
                         json={"id": 1, "chave_publica": publica, "chave_privada": privada}).raise_for_status()
            print("🔑 Chave dos avisos criada (agora as pessoas já podem ligar os avisos)")

        # O mesmo aviso (turno) não sai duas vezes no dia: o robô pode ser acordado pelo despertador
        # (Sync Televendas) e também pelo horário agendado do GitHub, que às vezes chega atrasado.
        if not dry and ja_enviado(cli, chave, turno, hoje):
            print(f"✅ O aviso '{turno}' de hoje já foi enviado. Nada a fazer.")
            DETALHES.update(turno=turno, repetido=True)
            return 0
        inscs = sb_get(cli, chave, "push_inscricoes?select=id,perfil_id,endpoint,p256dh,auth,falhas")
        print(f"📱 Aparelhos com aviso: {len(inscs)}")
        DETALHES.update(turno=turno, aparelhos=len(inscs), chave_pronta=True)
        # Todas as pessoas das Ligações recebem a mensagem na raposa da página (mesmo sem o aviso ligado);
        # quem ligou o aviso recebe também no computador/celular.
        pessoas = sb_get(cli, chave, "perfis?select=id,nome,apelido,email,loja,papel_ligacoes,ativo,ferias,funcoes"
                                     "&or=(papel_ligacoes.not.is.null,funcoes.cs.{admin})")
        perfis = {p["id"]: p for p in pessoas}
        desde = (hoje - timedelta(days=DIAS)).isoformat()
        q_ligs = ("ligacoes?select=id,cotacao,loja,status,status_por,valor,data_cotacao,agendado_para,responsavel_id,origem,operador,criado_em"
                  f"&data_cotacao=gte.{desde}&order=id")
        try:   # "fora do controle" (SQL 40) não entra nos avisos
            ligs = sb_get(cli, chave, q_ligs + "&fora_controle=is.false")
        except Exception:
            ligs = sb_get(cli, chave, q_ligs)
        inicio_dia = datetime(hoje.year, hoje.month, hoje.day, tzinfo=TZ_LOJA).astimezone(timezone.utc).isoformat()
        try:
            hist = sb_get(cli, chave, f"ligacoes_historico?select=ligacao_id,quem,quando,obs&quando=gte.{inicio_dia}")
        except Exception:
            hist = []
        ctx = {
            "vendedores": [p for p in pessoas if p.get("papel_ligacoes") == "vendedor"],
            "gerentes": {p["loja"]: nome_curto(p) for p in pessoas if p.get("papel_ligacoes") == "gerente" and p.get("loja") and p.get("ativo", True)},
            "ativos_hoje": {str(h.get("quem") or "").strip().lower() for h in hist},
            "hist": hist,
        }
        avisos = {pid: montar_aviso(turno, p, ligs, hoje, ctx) for pid, p in perfis.items()}
        guardar_para_fernanda(cli, chave, avisos, turno, hoje, dry)
        if not inscs:
            print("✅ Fim (ninguém ligou os avisos ainda).")
            return 0
        ids = sorted({i["perfil_id"] for i in inscs})
        enviados = sem_nada = falhas = removidos = 0
        for insc in inscs:
            aviso = avisos.get(insc["perfil_id"])
            if not aviso:
                sem_nada += 1
                continue
            if dry:
                enviados += 1
                continue
            try:
                st = enviar(cli, insc, aviso, publica, privada)
            except httpx.HTTPError:
                st = 0
            if st in (200, 201, 202):
                enviados += 1
                cli.patch(f"{SUPABASE_URL}/rest/v1/push_inscricoes?id=eq.{insc['id']}", headers=sb_headers(chave, {"Prefer": "return=minimal"}),
                          json={"ultimo_envio": datetime.now(timezone.utc).isoformat(), "falhas": 0})
            elif st in (404, 410):   # a pessoa desligou o aviso ou o aparelho não existe mais
                removidos += 1
                cli.delete(f"{SUPABASE_URL}/rest/v1/push_inscricoes?id=eq.{insc['id']}", headers=sb_headers(chave))
            else:
                falhas += 1
                cli.patch(f"{SUPABASE_URL}/rest/v1/push_inscricoes?id=eq.{insc['id']}", headers=sb_headers(chave, {"Prefer": "return=minimal"}),
                          json={"falhas": int(insc.get("falhas") or 0) + 1})
        print(f"📨 Avisos enviados: {enviados} · nada a avisar: {sem_nada} · aparelhos removidos: {removidos} · falhas: {falhas}")
        DETALHES.update(enviados=enviados, nada_a_avisar=sem_nada, removidos=removidos, falhas=falhas, pessoas=len(ids))
    print("✅ Fim.")
    return 0


if __name__ == "__main__":
    sys.exit(rodar())
