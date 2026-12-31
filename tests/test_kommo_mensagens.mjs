// Testes da leitura das mensagens do Kommo (supabase/functions/kommo-mensagens/index.ts), sem rede. Rodar: node tests/test_kommo_mensagens.mjs
import fs from "fs"; import os from "os"; import path from "path"; import assert from "assert";
const tmp = path.join(os.tmpdir(), "kommo-mensagens-" + process.pid + ".mjs");
fs.writeFileSync(tmp, fs.readFileSync(new URL("../supabase/functions/kommo-mensagens/index.ts", import.meta.url), "utf8"));
const f = await import(tmp);

assert.deepEqual(f.medidas("preciso de 2 pneus 175/70 r14 e um 185 65 15"), ["175/70R14", "185/65R15"]);
assert.deepEqual(f.medidas("pneu 205/55R16 91V"), ["205/55R16"]);
assert.deepEqual(f.medidas("295/80R22.5 de caminhão"), ["295/80R22.5"]);
assert.deepEqual(f.medidas("175/65/14"), ["175/65R14"]);
assert.deepEqual(f.medidas("Pode me passar a medida do pneu? Ex: 175/65R14"), []);                // exemplo da IA não conta
assert.deepEqual(f.medidas("999/99R99 ou 100/50R10"), []);                                         // fora da faixa
assert.deepEqual(f.segmentoDe("quero um A/T, misto"), ["Misto"]);
assert.deepEqual(f.segmentoDe("pneu lameiro M/T pra off road"), ["Lameiro"]);
assert.deepEqual(f.segmentoDe("liso mesmo, só asfalto"), ["Liso"]);
assert.deepEqual(f.categorias("achei mais barato em outro lugar"), ["preco"]);
assert.deepEqual(f.categorias("já comprei, obrigado"), ["comprou_outro"]);
assert.deepEqual(f.categorias("agora não, depois vejo"), ["sem_interesse"]);
assert.equal(f.frase("me liga no 69 99999-1234 por favor"), "me liga no •••• por favor");

const ia = f.resumir({cliente: false, texto: "Segue o orçamento:\n⦿ 185/65R15 LISO Pirelli por *R$ 399,00*\n⦿ 205/60R15 A/T por *R$ 650,00*\nPode me passar a medida do pneu? Ex: 175/65R14"});
assert.deepEqual(ia.medidas_ia.sort(), ["185/65R15|Liso", "205/60R15|Misto"]);
assert.equal(ia.preco, true);
assert.equal(f.resumir({cliente: false, texto: "Infelizmente no momento não temos essa medida"}).sem_estoque, true);
assert.equal(f.resumir({cliente: false, texto: "Oi! Qual a medida?"}).preco, false);

// Cartão inteiro: cliente pede, IA manda preço, cliente some
const a = f.agregar(7, [{cliente: true, em: 1000, texto: "tem 175/70R14 misto?"},
                        {cliente: false, em: 2000, texto: "⦿ 175/70R14 A/T por *R$ 480,00*"}]);
assert.deepEqual([a.medidas, a.medidas_ia, a.segmentos], [["175/70R14"], ["175/70R14|Misto"], ["Misto"]]);
assert.ok(a.preco_ult > a.cli_ult, "sumiu depois do preço");
const b = f.agregar(8, [{cliente: false, em: 2000, texto: "⦿ 175/70R14 LISO por *R$ 400,00*"}, {cliente: true, em: 3000, texto: "tá caro"}]);
assert.ok(b.cli_ult > b.preco_ult); assert.deepEqual(b.categorias, ["preco"]);

// Webhook do Kommo (formulário)
const form = new URLSearchParams({"message[add][0][text]": "quero 185/65R15", "message[add][0][entity_type]": "lead", "message[add][0][entity_id]": "50296276",
  "message[add][0][element_type]": "2", "message[add][0][type]": "incoming", "message[add][0][created_at]": "1782389132",
  "message[add][1][text]": "oi", "message[add][1][entity_type]": "contact", "message[add][1][entity_id]": "33"});
const w = f.doWebhook(form);
assert.equal(w.length, 1); assert.deepEqual([w[0].lead, w[0].cliente, w[0].em], [50296276, true, 1782389132]);
assert.equal(f.doWebhook(new URLSearchParams({"message[add][0][text]": "⦿ x", "message[add][0][entity_id]": "5", "message[add][0][type]": "outgoing"}))[0].cliente, false);
fs.unlinkSync(tmp);
console.log("✅ test_kommo_mensagens: tudo certo");
// Outros jeitos de escrever (TI, 08/12/2026)
for (const t of ["Pneu 185/65-R15", "185/65 15", "185x65 r15", "185/65r-15"]) assert.deepStrictEqual([...f.medidas(t)], ["185/65R15"], t);
for (const t of ["custa 185,65", "185/65 150"]) assert.deepStrictEqual([...f.medidas(t)], [], t);
console.log("✅ formatos ok (função do webhook)");
// Sem barra e polegadas (TI, 31/12/2026): os mesmos exemplos do tests/test_mercado_conversas.py
for (const t of ["175 70 14", "175.70.14", "175  70  14", "175-70-14", "175x70x14", "175 70 aro 14", "175 70 r14", "17570 14", "17570r14", "17570 aro 14", "1757014", "175\\70r14", "175.70    14", "175/70 ar 14", "175/70,aro14", "175/70zp14", "175,70 r14", "175,70 aro 14", "quero 4 175 70 14", "4 pneus 175 70 14, tem?", "175 70 14.", "175 70 14 88T", "175. 70. 14"])
  assert.deepStrictEqual(f.medidas(t), ["175/70R14"], t);
for (const t of ["R$ 185.65 15", "R$185.65 15 dias", "185.65 15 dias", "175,70 14", "custa 185,65 em 15x", "185 65 15x", "69 99 235 50 15", "69 99235-5015", "992355015", "185 65 150", "175 71 14", "176 70 14", "175 70 25", "1185 65 15", "185.65.15.20", "185.651.514-20", "175 e 70 e 14"])
  assert.deepStrictEqual(f.medidas(t), [], t);
for (const t of ["31X10.5R15", "31x10,5r15", "31x10.50R15", "31 10.5 r15", "3110.5r15", "31 10.5 15", "31x10.5-15", "31/10.5/15", "31/10.5 r15", "31x1050r15", "31x105 r15", "31 1050 r15", "31 10 50 r15", "31 10 5 r15", "31x10.5 aro 15", "31x10 r15", "31*10,5*15", "tem 31 10.5 r15 lameiro?", "31x10.5r15 LT"])
  assert.deepStrictEqual(f.medidas(t), ["31X10.5R15"], t);
for (const t of ["31/10 às 15h", "31/10 15h", "dia 31 10 15", "R$ 31 10,50 15", "31/10/2026", "31 99105-1500", "31 10 15", "310.50 15", "21x10.5r15"])
  assert.deepStrictEqual(f.medidas(t), [], t);
assert.deepStrictEqual(f.medidas("185.65.15"), ["185/65R15"]);
assert.deepStrictEqual(f.resumir({cliente: false, texto: "⦿ 31X10.5R15 MISTO A/T por *R$ 990,00*\n⦿ 185 65 15 por *R$ 1,00*"}).medidas_ia, ["31X10.5R15|Misto"]);
console.log("✅ sem barra e polegadas ok (função do webhook)");
