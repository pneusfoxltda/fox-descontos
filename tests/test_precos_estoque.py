import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import precos_estoque as pe
assert pe.medida("PNEU 185/65R15 88H ENERGY XM2") == "185/65R15"
assert pe.medida("PNEU 175/70 R14 ") == "175/70R14"
assert pe.medida("PNEU 275/80R22,5 X MULTI") == "275/80R22.5"
assert pe.medida("PNEU 31X10.50R15 AT") == "31X10.50R15"
assert pe.medida("OLEO 5W30 1L") == ""
assert pe.numero("4,0000") == 4 and pe.numero("1.234,50") == 1234.5 and pe.numero("12.0") == 12 and pe.numero(None) == 0
x = {"codigoItem": 7, "descricao": "PNEU 185/65R15 TESTE", "estoque": "3,0000", "precoCusto": 99.9,
     "precosVendaPorTabela": [{"codigoTabelaPreco": 2, "precoVenda": 300}, {"codigoTabelaPreco": 1, "precoVenda": 459.9}]}
l = pe.linha(x, "1", "2026-12-09T15:00:00+00:00")
assert l["preco_varejo"] == 459.9 and l["estoque"] == 3 and l["loja"] == "MATRIZ" and l["medida"] == "185/65R15"
assert "precoCusto" not in l and 99.9 not in l.values()        # o custo NUNCA é guardado
assert pe.linha({"codigoItem": 8, "descricao": "BICO VALVULA"}, "1", "x") is None      # sem estoque e sem preço
b = pe.linha({"codigoItem": 9, "descricao": "BICO VALVULA", "estoque": "10,000", "precosVendaPorTabela": [{"codigoTabelaPreco": 1, "precoVenda": 12.5}]}, "5", "x")
assert b["medida"] == "" and b["preco_varejo"] == 12.5 and b["estoque"] == 10 and b["loja"] == "JI-PARANA"
assert pe.preco_varejo({"precosVendaPorTabela": [{"codigoTabelaPreco": 2, "precoVenda": 1}]}) is None
print("✅ test_precos_estoque: tudo certo")
c = pe.linha({"codigoItem": 62953, "descricao": "225/55R18 LISO MISTO H/T DUELER 684II 98H", "estoque": "4,000",
              "precosVendaPorTabela": [{"codigoTabelaPreco": 1, "precoVenda": 1207.78}]}, "1", "x", {"62953": ["BRIDGESTONE", "10016084"]})
assert c["marca"] == "BRIDGESTONE" and c["cod_fabricacao"] == "10016084" and c["medida"] == "225/55R18"
assert pe.linha({"codigoItem": 1, "descricao": "X", "estoque": "1,000"}, "1", "x")["marca"] == ""
print("✅ marca e código de fabricação")
