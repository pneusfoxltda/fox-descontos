"""
diag_api_varejo3.py · Parte 3: Varejo e Atacado pela API usando o TIPO DE PREÇO (rotina 440) e a FAMÍLIA dos itens.
=================================================================================================================
Só LÊ. Registro PÚBLICO: só diferenças em %, contagens e nomes de famílias (nada de cliente, valor ou vendedor).
Tipos de preço (rotina 440, print do TI em 29/11/2026): 1 e 11 VAREJO (Varejo) · 2 SUPERMERCADO · 3 LICITAÇÃO · 4 ATACADO ·
5 FROTA · 6 e 12 FROTISTA · 7 INTERNO · 8 B2 FLEET · 13 PROJETO SISTEMA (todos "Atacado").
"""
import os, time, unicodedata
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import conferir_vendas_movere as cv
from varejo_filtros import LOJAS_VAREJO, FAMILIAS_VAREJO

TZ = timezone(timedelta(hours=-4))
TIPOS = {1: "VAREJO", 2: "SUPERMERCADO", 3: "LICITACAO", 4: "ATACADO", 5: "FROTA", 6: "FROTISTA", 7: "INTERNO", 8: "B2 FLEET",
         11: "VAREJO", 12: "FROTISTA", 13: "PROJETO SISTEMA"}
VAREJO = {1, 11}
norm = lambda s: " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper().split())


def pct(a, b):
    if not b:
        return "sem 553" if a else "0 e 0"
    return f"{(a - b) / abs(b) * 100:+.2f}%"


def main():
    hoje = datetime.now(TZ).date()
    mes_ini = hoje.replace(day=1)
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    with httpx.Client(timeout=120) as cli:
        H = cv._sb_headers(chave)
        l553 = {x["loja"]: x for x in cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=loja,venda,dia&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()}
        ate = max((date.fromisoformat(str(x["dia"])[:10]) for x in l553.values() if x.get("dia")), default=hoje - timedelta(days=1))
        a553 = {x["nome"]: float(x["venda"] or 0) for x in
                cli.get(f"{cv.SUPABASE_URL}/rest/v1/atacado_vendedores?select=nome,venda&periodo=eq.mes&mes=eq.{mes_ini}", headers=H).json()}
        print(f"📸 553 no banco: Varejo {len(l553)} lojas e Atacado {len(a553)} da equipe, mês até {ate:%d/%m}")
        tok = ma.login(cli)

        # Família de cada item: cadastro de itens (todas as páginas) + nomes das famílias (EstruturasDeItens)
        nome_fam = {}
        for linha in ma._lista(ma._get(cli, tok, "/api/EstruturasDeItens")):
            for f in linha.get("familiasDeItens") or []:
                nome_fam[str(f.get("codigoFamilia"))] = norm(f.get("nomeFamilia"))
        print(f"\n🌳 Famílias na API: {len(nome_fam)}")
        fams = {norm(f) for f in FAMILIAS_VAREJO}
        print(f"   das 11 do Varejo, achei: {sorted(fams & set(nome_fam.values()))}")
        print(f"   não achei: {sorted(fams - set(nome_fam.values()))}")
        t0, fam_item, paginas = time.monotonic(), {}, 0
        for modo in ("false", None):
            for p in range(1, 3000):
                params = {"pagina": p}
                if modo:
                    params["somenteModificados"] = modo
                l = ma._lista(ma._get(cli, tok, "/api/Itens", params))
                paginas += 1
                antes = len(fam_item)
                for x in l:
                    fam_item[str(x.get("codigoItem"))] = nome_fam.get(str(x.get("codigoFamiliaDeItens")), "?")
                if not l or len(fam_item) == antes:   # acabou, ou a página veio repetida
                    break
            if len(fam_item) > 50:
                break
        print(f"📦 Itens lidos: {len(fam_item)} em {paginas} página(s), {time.monotonic() - t0:.0f}s")

        # Notas do mês de todas as lojas
        t0, notas = time.monotonic(), []
        lojas = {str(c): LOJAS_VAREJO.get(str(c), f"loja {c}") for c in ma.lojas(cli, tok)}
        for cod, loja in lojas.items():
            for p in range(1, 400):
                l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas",
                                      {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
                for x in l:
                    nf = x.get("NF") or x
                    cm = nf.get("Comercial") or {}
                    notas.append({"loja": loja, "tipo": ma.tipo_nota(nf), "tp": cm.get("tipopreco"), "vend": cm.get("nomevendedor"),
                                  "valor": float(nf.get("valortotalnota") or 0),
                                  "itens": [(str(i.get("codigo")), float(i.get("valortotalitem") or 0)) for i in (nf.get("Produtos") or [])]})
                if len(l) < ma.POR_PAGINA:
                    break
        print(f"\n⏱️ Notas do mês (01 a {ate:%d/%m}): {len(notas)} em {time.monotonic() - t0:.0f}s")
        sinal = lambda n: 1 if n["tipo"] == "venda" else -1 if n["tipo"] == "devolucao" else 0
        sem_fam = sum(1 for n in notas for c, _ in n["itens"] if c not in fam_item)
        print(f"   itens das notas sem família achada no cadastro: {sem_fam}")

        def por_loja(filtro_nota, filtro_item=None):
            s = {}
            for n in notas:
                if not sinal(n) or not filtro_nota(n):
                    continue
                v = n["valor"] if filtro_item is None else sum(val for c, val in n["itens"] if filtro_item(c))
                s[n["loja"]] = s.get(n["loja"], 0.0) + sinal(n) * v
            return s
        a = por_loja(lambda n: n["tp"] in VAREJO)
        b = por_loja(lambda n: n["tp"] in VAREJO, lambda c: fam_item.get(c) in fams)
        c_ = por_loja(lambda n: True, lambda c: fam_item.get(c) in fams)
        print("\n⚖️ VAREJO × 553 (diferença):  tipo 1/11  ·  tipo 1/11 + 11 famílias  ·  só 11 famílias (todos os tipos)")
        for loja in LOJAS_VAREJO.values():
            v = float((l553.get(loja) or {}).get("venda") or 0)
            print(f"   {loja:11} {pct(a.get(loja, 0), v):>9}   ·   {pct(b.get(loja, 0), v):>9}   ·   {pct(c_.get(loja, 0), v):>9}")
        tv = sum(float(x.get("venda") or 0) for x in l553.values())
        print(f"   {'TOTAL':11} {pct(sum(a.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}   ·   "
              f"{pct(sum(b.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}   ·   {pct(sum(c_.get(l, 0) for l in LOJAS_VAREJO.values()), tv):>9}")

        # ATACADO: equipe, por tipo de preço
        from resultados_atacado import apelido
        def equipe(filtro):
            s = {}
            for n in notas:
                k = apelido(n.get("vend") or "")
                if k and sinal(n) and filtro(n):
                    s[k] = s.get(k, 0.0) + sinal(n) * n["valor"]
            return s
        e4 = equipe(lambda n: n["tp"] == 4)
        ea = equipe(lambda n: n["tp"] not in VAREJO)
        et = equipe(lambda n: True)
        print("\n📦 ATACADO (equipe) × 553:   só tipo 4 ATACADO  ·  todos os tipos de atacado  ·  todas as vendas dela")
        for nome in sorted(set(a553) | set(et)):
            v = a553.get(nome, 0)
            print(f"   {nome:13} {pct(e4.get(nome, 0), v):>9}   ·   {pct(ea.get(nome, 0), v):>9}   ·   {pct(et.get(nome, 0), v):>9}")
        ta = sum(a553.values())
        print(f"   {'TOTAL':13} {pct(sum(e4.values()), ta):>9}   ·   {pct(sum(ea.values()), ta):>9}   ·   {pct(sum(et.values()), ta):>9}")
        cont = {}
        for n in notas:
            if apelido(n.get("vend") or ""):
                cont[n["tp"]] = cont.get(n["tp"], 0) + 1
        print(f"   notas da equipe por tipo de preço: {{{', '.join(f'{k} {TIPOS.get(k, k)}: {q}' for k, q in sorted(cont.items(), key=lambda x: -x[1]))}}}")
    print("\n✅ Fim (nada foi gravado).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
