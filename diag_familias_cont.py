"""Diagnóstico (só leitura, TI 24/12/2026): quais famílias e grupos do Movere o novo Cont. (planilha "Novo Cont Truck") usa,
comparando com a regra antiga (famílias 17, 31, 35, 10, 7, 1 + item 10074). Só nomes e códigos de família/grupo, nada de cliente."""
import unicodedata
from concurrent.futures import ThreadPoolExecutor
import httpx
import movere_api as ma

NOVAS = ["MULTIMARCAS TRUCK", "PNEUS IMPORTADOS TRUCK", "TRUCK PROMETEON", "TRUCK/AGRO BRIDGESTONE",
         "VULCANIZAÇÃO / CONSERTO", "RECAPAGEM", "SERVICOS PRESTADOS"]
FORA = ["2-SERVIÇOS INATIVOS", "2-SERVICOS DE TERCEIROS", "2-SERVICO TROCA", "2-SERVICO DESEMPENO DE RODA FOX", "2-SERVICO DESEMPENO DE RODA",
        "2-SERVIÇO DE SCANNER", "2-SERVICO DE LAVAGEM TERCERIZADA", "2-SERVICO BALANCEAMENTO", "2-SERVICO ALINHAMENTO TRASEIRO",
        "2-SERVICO ALINHAMENTO DIANTEIRO", "2-OUTROS SERVICOS", "2-MONTAGEM PASSEIO", "2-MONTAGEM TRUCK"]
ANTIGAS = {"17", "31", "35", "10", "7", "1"}


def nome(t):
    t = unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


with httpx.Client(base_url=ma.BASE, timeout=180) as cli:
    tok = ma.login(cli)
    est = ma._lista(ma._get(cli, tok, "/api/EstruturasDeItens", {}))
    fam_nome, grupos_de = {}, {}
    for li in est or []:
        for f in li.get("familiasDeItens") or []:
            c = str(f.get("codigoFamilia"))
            fam_nome[c] = nome(f.get("nomeFamilia"))
            grupos_de[c] = {str(g.get("codigoGrupo")): nome(g.get("nomeGrupo")) for g in f.get("gruposDeItens") or []}
    print(f"🌳 Famílias na lista do Movere: {len(fam_nome)}")
    quer, fora = {nome(n) for n in NOVAS}, {nome(n) for n in FORA}
    novas = {c for c, n in fam_nome.items() if n in quer}
    print("\n✅ NOVA regra (planilha): famílias achadas pelo nome")
    for c in sorted(novas, key=lambda x: int(x) if x.isdigit() else 0):
        g_fora = sorted(n for n in grupos_de[c].values() if n in fora)
        print(f"   {c:>4} · {fam_nome[c]} · {len(grupos_de[c])} grupos" + (f" · fora: {len(g_fora)} ({', '.join(g_fora)})" if g_fora else ""))
    print("   não achei pelo nome:", sorted(quer - set(fam_nome.values())) or "nenhuma")
    print("   grupos de fora não achados em nenhuma família:", sorted(fora - {n for c in fam_nome for n in grupos_de[c].values()}) or "nenhum")
    print("\n📋 Regra ANTIGA (códigos 17, 31, 35, 10, 7, 1):")
    for c in sorted(ANTIGAS, key=int):
        print(f"   {c:>4} · {fam_nome.get(c, '(não está na lista)')}" + ("  ← também na nova" if c in novas else "  ← SAI na nova"))
    for c in sorted(novas - ANTIGAS, key=int):
        print(f"   {c:>4} · {fam_nome[c]}  ← ENTRA na nova")
    # itens no cadastro por família (nova regra), e onde está o item 10074
    grupos_fora = {g for c in novas for g, n in grupos_de[c].items() if n in fora}
    cont, p, item10074 = {}, 1, None

    def pagina(n):
        return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": n, "somenteModificados": "false"}))
    with ThreadPoolExecutor(8) as ex:
        while p < 3000:
            lotes = list(ex.map(pagina, range(p, p + 8)))
            for l in lotes:
                for x in l:
                    f, g = str(x.get("codigoFamiliaDeItens") or ""), str(x.get("codigoGrupoDeItens") or "")
                    if str(x.get("codigoItem")) == "10074":
                        item10074 = (f, fam_nome.get(f), g, grupos_de.get(f, {}).get(g))
                    if f in novas:
                        k = (f, "fora" if g in grupos_fora else "conta")
                        cont[k] = cont.get(k, 0) + 1
            if any(not l for l in lotes):
                break
            p += 8
    print("\n📦 Itens no cadastro (nova regra):")
    for c in sorted(novas, key=int):
        print(f"   {c:>4} · {fam_nome[c]} · contam {cont.get((c, 'conta'), 0)} · fora pelo grupo {cont.get((c, 'fora'), 0)}")
    print("\n🔎 Item 10074 (regra antiga):", item10074, "· conta na nova" if item10074 and item10074[0] in novas and item10074[2] not in grupos_fora else "· NÃO conta na nova")
