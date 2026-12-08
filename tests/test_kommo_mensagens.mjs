// Testes da leitura das mensagens do Kommo (supabase/functions/kommo-mensagens/index.ts), sem rede. Rodar: node tests/test_kommo_mensagens.mjs
import fs from "fs"; import os from "os"; import path from "path"; import assert from "assert";
const tmp = path.join(os.tmpdir(), "kommo-mensagens-" + process.pid + ".mjs");
fs.writeFileSync(tmp, fs.readFileSync(new URL("../supabase/functions/kommo-mensagens/index.ts", import.meta.url), "utf8"));
const f = await import(tmp);

assert.deepEqual(f.medidas("preciso de 2 pneus 175/70 r14 e um 185 65 15"), ["175/70R14"]);       // "185 65 15" sem R não vale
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
for (const t of ["185.65.15", "custa 185,65", "185/65 150"]) assert.deepStrictEqual([...f.medidas(t)], [], t);
console.log("✅ formatos ok (função do webhook)");
