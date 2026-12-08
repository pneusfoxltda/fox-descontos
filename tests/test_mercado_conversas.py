"""Testes da leitura das conversas pela API (mercado_conversas.py), os mesmos exemplos da função kommo-mensagens. Sem rede.
Rodar: python tests/test_mercado_conversas.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import mercado_conversas as mc

assert mc.medidas("preciso de 2 pneus 175/70 r14 e um 185 65 15") == ["175/70R14"]
assert mc.medidas("pneu 205/55R16 91V") == ["205/55R16"]
assert mc.medidas("295/80R22.5 de caminhão") == ["295/80R22.5"]
assert mc.medidas("175/65/14") == ["175/65R14"]
assert mc.medidas("Pode me passar a medida do pneu? Ex: 175/65R14") == []
assert mc.medidas("999/99R99 ou 100/50R10") == []
assert mc.segmento_de("quero um A/T, misto") == ["Misto"]
assert mc.segmento_de("pneu lameiro M/T pra off road") == ["Lameiro"]
assert mc.segmento_de("liso mesmo, só asfalto") == ["Liso"]
assert mc.categorias("achei mais barato em outro lugar") == ["preco"]
assert mc.categorias("já comprei, obrigado") == ["comprou_outro"]
assert mc.categorias("agora não, depois vejo") == ["sem_interesse"]
assert mc.frase("me liga no 69 99999-1234 por favor") == "me liga no •••• por favor"
ia = mc.resumir({"cliente": False, "texto": "Segue o orçamento:\n⦿ 185/65R15 LISO Pirelli por *R$ 399,00*\n⦿ 205/60R15 A/T por *R$ 650,00*\nPode me passar a medida do pneu? Ex: 175/65R14"})
assert sorted(ia["medidas_ia"]) == ["185/65R15|Liso", "205/60R15|Misto"] and ia["preco"]
assert mc.resumir({"cliente": False, "texto": "Infelizmente no momento não temos essa medida"})["sem_estoque"]
assert not mc.resumir({"cliente": False, "texto": "Oi! Qual a medida?"})["preco"]
a = mc.agregar(7, [{"cliente": True, "em": 1000, "texto": "tem 175/70R14 misto?"}, {"cliente": False, "em": 2000, "texto": "⦿ 175/70R14 A/T por *R$ 480,00*"}])
assert [a["medidas"], a["medidas_ia"], a["segmentos"]] == [["175/70R14"], ["175/70R14|Misto"], ["Misto"]] and a["preco_ult"] > a["cli_ult"]
b = mc.agregar(8, [{"cliente": False, "em": 2000, "texto": "⦿ 175/70R14 LISO por *R$ 400,00*"}, {"cliente": True, "em": 3000, "texto": "tá caro"}])
assert b["cli_ult"] > b["preco_ult"] and b["categorias"] == ["preco"]
# continua de onde parou: cartão lido pela API depois da última mensagem é pulado
assert mc.ja_lida({"fonte": "carga", "atualizado_em": "2026-12-07T12:00:00+00:00"}, 1765000000)
assert not mc.ja_lida({"fonte": "webhook", "atualizado_em": "2026-12-07T12:00:00+00:00"}, 1765000000)
assert not mc.ja_lida({"fonte": "carga", "atualizado_em": "2025-01-01T00:00:00+00:00"}, 1765000000)
print("✅ test_mercado_conversas: tudo certo")

# Medida em partes (TI, 08/12/2026: print do Jean)
ms = [{"cliente": False, "em": 100, "texto": "Qual é a medida do pneu que você precisa?"},
      {"cliente": True, "em": 160, "texto": "185/65"}, {"cliente": True, "em": 200, "texto": "Quantas vezes sem juros"},
      {"cliente": True, "em": 210, "texto": "15"}, {"cliente": False, "em": 220, "texto": "Qual o aro do pneu?"},
      {"cliente": True, "em": 300, "texto": "2"}, {"cliente": True, "em": 310, "texto": "ARO 15"}]
assert mc.medidas_em_partes(ms) == ["185/65R15"], mc.medidas_em_partes(ms)
assert mc.agregar(1, ms)["medidas"] == ["185/65R15"]
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65 aro 15"}]) == ["185/65R15"]
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "175/70"}, {"cliente": True, "em": 9, "texto": "r14"}]) == ["175/70R14"]
# não inventa: sem aro, aro fora da faixa, aro depois de 30 min, número que não é aro, preço "185,65"
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65"}, {"cliente": True, "em": 5, "texto": "2"}]) == []
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65"}, {"cliente": True, "em": 9999, "texto": "15"}]) == []
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65"}, {"cliente": True, "em": 5, "texto": "15 reais"}]) == []
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "custa 185,65"}, {"cliente": True, "em": 5, "texto": "15"}]) == []
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "dia 18/12"}, {"cliente": True, "em": 5, "texto": "15"}]) == []
# mensagem com a medida inteira não é lida de novo em partes; outra medida no meio não mistura
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65R15"}, {"cliente": True, "em": 5, "texto": "16"}]) == []
assert mc.medidas_em_partes([{"cliente": True, "em": 1, "texto": "185/65"}, {"cliente": True, "em": 5, "texto": "175/70"},
                             {"cliente": True, "em": 9, "texto": "14"}]) == ["175/70R14"]
# releitura: cartão com orçamento da IA e sem medida do cliente, lido antes da regra nova
c = {"fonte": "carga", "atualizado_em": "2026-12-07T10:00:00+00:00", "medidas": [], "medidas_ia": ["185/65R15|Liso"]}
assert not mc.ja_lida(c, 1) and mc.ja_lida(dict(c, medidas=["185/65R15"]), 1)
assert mc.ja_lida(dict(c, atualizado_em="2026-12-09T10:00:00+00:00"), 1)
print("✅ medida em partes ok")

# Outros jeitos de escrever (TI, 08/12/2026)
for t in ("Pneu 185/65-R15", "185/65 15", "185x65 r15", "185/65r-15", "185 65 R15", "185/65/R15", "185-65-R15"):
    assert mc.medidas(t) == ["185/65R15"], t
for t in ("185.65.15", "custa 185,65", "dia 18/12 15h", "185/65 150"):
    assert mc.medidas(t) == [], t
assert mc.medidas("preciso de 2 pneus 175/70 r14 e um 185 65 15") == ["175/70R14"]
print("✅ formatos ok")
