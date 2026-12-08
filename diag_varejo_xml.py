"""diag_varejo_xml.py · Só LEITURA (TI, 08/12/2026): o Varejo pela API fica mais perto do BI do Jonathan (1111480) usando o nome do produto do
XML da NF-e (NF.NFe.XMLNFE) no lugar do Produtos.descricao ("II E IPI EM GM", "COD FAB ANTIGO…")? 4 jeitos, loja por loja:
  A · hoje: descrição da API + cadastro de pneus de carro (item fora do cadastro com medida ou nome estranho sai)
  B · nome do XML + a mesma regra de hoje
  C · nome do XML + sai SÓ pneu de caminhão/agrícola (pela medida do XML), sem olhar o cadastro
  D · nome do XML + sai o que não está no cadastro E é de caminhão pelo XML
Só totais e contagens (nada de cliente). Novembro inteiro e dezembro até ontem."""
import os, re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import httpx
import conferir_vendas_movere as cv
import conferencia_bi as cb
import movere_api as ma
from varejo_filtros import LOJAS_VAREJO, TIPOS_VAREJO, fora_do_varejo, vendedor_do_atacado, eh_caminhao, eh_pneu, NOME_ESTRANHO

RX_DET = re.compile(r"<det\b.*?</det>", re.S)


def xml_itens(nf):
    x = str((nf.get("NFe") or {}).get("XMLNFE") or "")
    out = []
    for d in RX_DET.findall(x):
        c = re.search(r"<cProd>(.*?)</cProd>", d); n = re.search(r"<xProd>(.*?)</xProd>", d)
        out.append(((c.group(1) if c else "").strip(), (n.group(1) if n else "").strip()))
    return out


def variantes(notas, cad, ini, fim, cont):
    tot = {k: defaultdict(float) for k in "ABCD"}
    for x in notas:
        nf = x.get("NF") or x
        cm = nf.get("Comercial") or {}
        loja = LOJAS_VAREJO.get(str(x.get("_loja", "")))
        d = ma._dia(nf.get("dtaemissao"))
        if not loja or cm.get("tipopreco") not in TIPOS_VAREJO or not d or not (ini <= d <= fim):
            continue
        if vendedor_do_atacado(cm.get("nomevendedor"), cm.get("idvendedor")):
            continue
        tipo = ma.tipo_nota(nf)
        if tipo == "outra":
            continue
        prods = nf.get("Produtos") or []
        xi = xml_itens(nf)
        nomes = []
        for i, p in enumerate(prods):
            cod = str(p.get("codigo") or "")
            alt = next((n for c, n in xi if c == cod), None) or (xi[i][1] if i < len(xi) else None)
            nomes.append(alt or str(p.get("descricao") or ""))
            if NOME_ESTRANHO.search(str(p.get("descricao") or "")):
                cont["itens com nome estranho na API"] += 1
                cont["  · com XML: " + ("pneu de caminhão/agrícola" if eh_caminhao(alt or "") else "pneu de carro" if eh_pneu(alt or "")
                                        else "não é pneu" if alt else "sem XML")] += 1
                if str(p.get("codigo")) in cad:
                    cont["  · está no cadastro de pneus de carro"] += 1
        tval = sum(float(p.get("valortotalitem") or 0) for p in prods)
        regras = {
            "A": [not fora_do_varejo(p.get("codigo"), p.get("descricao"), cad) for p in prods],
            "B": [not fora_do_varejo(p.get("codigo"), n, cad) for p, n in zip(prods, nomes)],
            "C": [not eh_caminhao(n) for n in nomes],
            "D": [not (str(p.get("codigo")) not in cad and eh_caminhao(n)) for p, n in zip(prods, nomes)],
        }
        s = 1 if tipo == "venda" else -1
        for k, dentro in regras.items():
            if prods and not any(dentro):
                continue
            parte = (sum(float(p.get("valortotalitem") or 0) for p, ok in zip(prods, dentro) if ok) / tval) if tval else 1.0
            tot[k][loja] += s * float(nf.get("valortotalnota") or 0) * parte
    return tot


def rodar(ini, fim):
    notas, cad = cb.notas_das_lojas(list(LOJAS_VAREJO), ini, fim)
    com_xml = sum(1 for x in notas if ((x.get("NF") or x).get("NFe") or {}).get("XMLNFE"))
    cont = Counter()
    tot = variantes(notas, cad, ini, fim, cont)
    with httpx.Client(timeout=180) as cli:
        tt = cv.login_analytics(cli, os.environ["ANALYTICS_LOGIN"], os.environ["ANALYTICS_SENHA"])
        bi = cb.bi_por_cliente_dia(cli, tt, cb.REL_VAREJO, ini, fim, attr_grupo=cb.A_ESTAB, log=lambda *a: None)
    B = defaultdict(float)
    for x in bi:
        B[x["grupo"]] += x["valor"]
    print(f"\n===== {ini:%d/%m} a {fim:%d/%m} · {len(notas)} notas ({com_xml} com XML) · cadastro de pneus de carro: {len(cad)} itens")
    for k, n in cont.items():
        print(f"   {k}: {n}")
    print(f"   {'loja':12} {'BI':>14} " + " ".join(f"{k + ' (dif %)':>22}" for k in "ABCD"))
    soma = defaultdict(float)
    for loja in sorted(LOJAS_VAREJO.values()):
        b = B.get(loja, 0.0); soma["BI"] += b
        linha = f"   {loja:12} {b:>14,.2f} "
        for k in "ABCD":
            v = tot[k].get(loja, 0.0); soma[k] += v
            linha += f"{v:>14,.2f} ({(v / b - 1) * 100 if b else 0:+.2f}%)"
        print(linha)
    print(f"   {'TOTAL':12} {soma['BI']:>14,.2f} " + " ".join(f"{soma[k]:>14,.2f} ({(soma[k] / soma['BI'] - 1) * 100 if soma['BI'] else 0:+.2f}%)" for k in "ABCD"))


hoje = datetime.now(cv.TZ_LOJA).date()
rodar(date(2026, 11, 1), date(2026, 11, 30))
rodar(date(2026, 12, 1), hoje - timedelta(days=1))
