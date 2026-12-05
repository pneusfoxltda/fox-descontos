"""Teste (sem gravar): conferência do Varejo com o motivo "Venda da equipe do Atacado". Registro público: só nº de nota/O.S., dia, vendedor, operador e valor."""
import datetime
import conferencia_bi as cb
c = cb.conferir_varejo(datetime.date.today(), gravar_no_banco=False)
for g, v in sorted(c.items()):
    for m in v["motivos"]:
        if m["motivo"] == cb.MOTIVO_ATACADO:
            print("ATAC", g, m["dia"], "nota", m["nota"], "O.S.", m["os"], m["vendedor"], "· operador:", m["operador"] or "nenhum", "· R$", m["api"])
