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
