"""Diagnóstico (só leitura, nada gravado): as cotações avulsas dos vendedores do Truck nos últimos 3 dias
batem com a Rotina 11 (nome e telefone digitados) e trazem os produtos pela API? Só contagens (registro público)."""
import os, re
from datetime import datetime, timedelta
import httpx
import movere_api as ma
import carteira_truck as ct
import conversao_cotacoes as cc
import cotacoes_movere as cm

hoje = datetime.now(ct.PVH).date()
ini = hoje - timedelta(days=3)
with httpx.Client(timeout=120) as cli:
    sb = ct.Supa(cli, os.environ["SUPABASE_SERVICE_KEY"].strip(), True)
    vend = sb.get("carteira_truck_vendedores", "select=cod,nome&ativo=is.true")
    por_cod = {ct.digitos(v["cod"]): v["cod"] for v in vend}
    por_nome = {ct._sem_acento(v["nome"]): v["cod"] for v in vend}
    tok = ma.login(cli)
    nomes = ct.nomes_lojas(cli, tok)
    abertas = cc.buscar(cli, tok, list(nomes), [(5, ini, hoje)])
    av = {}
    for o in abertas:
        ln = ct.avulsa_de(o, por_cod, por_nome, nomes)
        if ln:
            av[ln["numero"]] = (ln, o)
    print(f"📝 Avulsas dos vendedores do Truck de {ini:%d/%m} a {hoje:%d/%m}: {len(av)}")
    campos = {}
    for _, o in av.values():
        for k, v in (o.get("cliente") or {}).items():
            if v not in (None, "", 0, "0"):
                campos[k] = campos.get(k, 0) + 1
    print("   campos do cliente preenchidos na API (só o nome do campo e quantas):", dict(sorted(campos.items())))
    com_prod = sum(1 for _, o in av.values() if any((p.get("descricao") or "").strip() for p in o.get("produtos") or []))
    com_med = sum(1 for _, o in av.values() if any(re.search(r"\d{3}/\d{2}", p.get("descricao") or "") or re.search(r"\d{2}[.,]?\d?R\d", p.get("descricao") or "") for p in o.get("produtos") or []))
    print(f"   com produto na API: {com_prod} · com medida de pneu: {com_med}")
    print(f"   telefone na API (cadastro): {sum(1 for _, o in av.values() if cm.telefone_cadastro(o.get('cliente')))}")
    r11 = cm.rotina11(ini, hoje)
    print(f"📄 Rotina 11 ({ini:%d/%m} a {hoje:%d/%m}, todas as lojas): {len(r11)} cotações lidas")
    achou = [r11[n] for n in av if n in r11]
    fone = sum(1 for t in achou if cm.telefone_texto(t))
    nome = sum(1 for t in achou if cm.nome_texto(t) and not any(x in ct._sem_acento(cm.nome_texto(t)) for x in ct.AVULSO_NOMES))
    print(f"   avulsas achadas na Rotina 11: {len(achou)} de {len(av)} · com telefone: {fone} · com nome: {nome}")
    porv = {}
    for ln, _ in av.values():
        porv[ln["vendedor_cod"]] = porv.get(ln["vendedor_cod"], 0) + 1
    print(f"   por vendedor (código: quantas): {dict(sorted(porv.items()))}")
