// kommo-mensagens · Edge Function do Supabase · TI Fox Pneus, 06/12/2026 (Inteligência de mercado, seção 12 das Estatísticas)
// Recebe as mensagens das conversas do Kommo e guarda SÓ o resumo de cada cartão em mercado_conversas (SQL 49):
//   · webhook do Kommo (Configurações → Integrações → WebHooks: "Incoming message received" e "Outgoing message sent"),
//     formulário message[add][0][text], [element_id], [entity_type], [type] incoming|outgoing, [created_at];
//   · carga única pelo Chrome (public/mercado-carga.js): JSON {leads: [{lead_id, msgs: [{cliente, em, texto}]}]}.
// O endereço leva o segredo: …/functions/v1/kommo-mensagens?k=SEGREDO (segredo KOMMO_WEBHOOK_SEGREDO nas Edge Function Secrets).
// O texto inteiro NÃO é guardado: só medidas, segmento, preço, datas, tipo de frase e as 3 últimas frases curtas (números → ••••).
// "Verify JWT" desligado nesta função (o Kommo não manda o cabeçalho do Supabase); quem não tem o segredo recebe 403.

const SEG = ["Liso", "Misto", "Lameiro"];

// ── Leitura das mensagens (a mesma regra na carga e no webhook) ────────────────────────────────────────────────────
const RX_MED = [
  /(\d{3})\s*[\/\sxX-]\s*(\d{2})\s*(?:[\/\s-]\s*)?(?:z?r)\s*-?\s*(\d{2}(?:[.,]5)?)/gi,
  /(\d{3})\s*\/\s*(\d{2})\s*[\/-]\s*(\d{2}(?:[.,]5)?)/g,
  /(?<![\d\/])(\d{3})\s*\/\s*(\d{2})\s+(\d{2}(?:[.,]5)?)(?![\d\/,.])/g,   // "185/65 15" (TI, 08/12/2026)
];

// Medida sem barra e em polegadas (TI, 31/12/2026): "175 70 14" = 175/70R14, "185.65.15" = 185/65R15, "31 10.5 r15" = 31X10.5R15.
// As MESMAS expressões do mercado_conversas.py (RX_SOLTA, RX_SOLTA_R, RX_POL, RX_POL_CLI). As soltas valem só no texto do cliente.
const RX_SOLTAS = [
  /(?<!\d)(?<!\d\d[ .\-])(?<!R\$)(?<!R\$ )([1-3]\d5)[ \t\u00a0]*[.\/\\x*-]?[ \t\u00a0]*([2-8][05])[ \t\u00a0]*[.\/\\x*,-]?[ \t\u00a0]*(?:z?r|zp|aro|ar)?[ \t\u00a0]*[.:-]?[ \t\u00a0]*((?:1[2-9]|2[0-4])(?:[.,]5)?)(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
  /(?<!\d)(?<!R\$)(?<!R\$ )([1-3]\d5)[ \t\u00a0]*,[ \t\u00a0]*([2-8][05])[ \t\u00a0]*,?[ \t\u00a0]*(?:z?r|aro)[ \t\u00a0]*-?[ \t\u00a0]*((?:1[2-9]|2[0-4])(?:[.,]5)?)(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
];
const RX_POL = /(?<!\d)(2[7-9]|3\d|40)\s*x\s*(8|9|1[0-4])[.,]50?\s*(?:\/\s*)?z?r\s*-?\s*(1[4-9]|2[0-2])(?!\d)/gi;
const RX_POL_CLI = [
  /(?<![\d.,])(?<!R\$)(?<!R\$ )(2[7-9]|3\d|40)[ \t\u00a0]*[x*\/\\.-]?[ \t\u00a0]*(8|9|1[0-4])[.,]50?[ \t\u00a0]*[x*\/\\-]?[ \t\u00a0]*(?:z?r|aro)[ \t\u00a0]*-?[ \t\u00a0]*(1[4-9]|2[0-2])(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
  /(?<![\d.,])(?<!R\$)(?<!R\$ )(2[7-9]|3\d|40)(?:[ \t\u00a0]*[x*\/\\-][ \t\u00a0]*|[ \t\u00a0]+)(8|9|1[0-4])[.,]50?(?:[ \t\u00a0]*[x*\/\\-][ \t\u00a0]*|[ \t\u00a0]+)(1[4-9]|2[0-2])(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
  /(?<![\d.,])(?<!R\$)(?<!R\$ )(2[7-9]|3\d|40)[ \t\u00a0]*[x*\/\\-]?[ \t\u00a0]*(8|9|1[0-4])[ \t\u00a0]*50?[ \t\u00a0]*[\/-]?[ \t\u00a0]*(?:z?r|aro)[ \t\u00a0]*-?[ \t\u00a0]*(1[4-9]|2[0-2])(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
  /(?<![\d.,])(2[7-9]|3\d|40)[ \t\u00a0]*[x*][ \t\u00a0]*(8|9|1[0-4])[ \t\u00a0]*(?:z?r|aro)[ \t\u00a0]*-?[ \t\u00a0]*(1[4-9]|2[0-2])(?!\d)(?![.,\/-]\d)(?![ \t\u00a0]*(?:x\b|h\b|hs\b|hrs?\b|horas?|vezes|dias?|reais|parcelas?|%))/gi,
];

export function medidas(texto, solto = true) {
  const out = new Set();
  const t = String(texto || "").replace(/ex(?:emplo)?\s*[:.]?\s*\d{3}\s*\/\s*\d{2}\s*r?\s*\d{2}/gi, " ");   // "Ex: 175/65R14" da IA
  for (const rx of [...RX_MED, ...(solto ? RX_SOLTAS : [])]) {
    for (const m of t.matchAll(rx)) {
      const l = +m[1], p = +m[2], a = m[3].replace(",", ".");
      const an = parseFloat(a);
      if (l >= 135 && l <= 335 && p >= 25 && p <= 85 && an >= 12 && an <= 24) out.add(`${l}/${p}R${a}`);
    }
  }
  for (const rx of [RX_POL, ...(solto ? RX_POL_CLI : [])]) for (const m of t.matchAll(rx)) out.add(`${m[1]}X${m[2]}.5R${m[3]}`);
  return [...out];
}

export function segmentoDe(texto) {
  const t = " " + String(texto || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "") + " ";
  const s = new Set();
  if (/\b(liso|lisos|h\s*\/\s*t|asfalto)\b/.test(t)) s.add("Liso");
  if (/\b(misto|mistos|a\s*\/\s*t)\b/.test(t)) s.add("Misto");
  if (/\b(lameiro|lameiros|m\s*\/\s*t|borrachudo|borrachudos|off\s*-?\s*road)\b/.test(t)) s.add("Lameiro");
  return [...s];
}

const CAT = {
  preco: /\b(caro|cara|carissimo|mais barato|barato em outro|outro lugar faz|outra loja faz|faz por|ta salgado|preco alto|valor alto|muito alto|desconto|abaixa)\b/,
  comprou_outro: /\b(ja comprei|comprei em outro|comprei la|fechei com outr|ja fechei|ja resolvi|ja troquei|comprei no)\b/,
  sem_interesse: /\b(depois vejo|agora nao|so pesquisando|so cotando|vou ver|vou pensar|mais pra frente|mais para frente|nao tenho interesse|nao quero|outro dia|semana que vem|mes que vem)\b/,
};

export function categorias(texto) {
  const t = " " + String(texto || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "") + " ";
  return Object.keys(CAT).filter(k => CAT[k].test(t));
}

export function frase(texto) {
  const t = String(texto || "").replace(/\d[\d\s.\-()]{3,}\d/g, "••••").replace(/\s+/g, " ").trim();
  return t.length >= 3 ? t.slice(0, 100) : "";
}

// Uma mensagem → o que vai para o banco
export function resumir(msg) {
  const texto = String(msg.texto || "");
  if (msg.cliente) {
    return {cliente: true, medidas: medidas(texto), medidas_ia: [], segmentos: segmentoDe(texto), preco: false,
            sem_estoque: false, categorias: categorias(texto), frase: frase(texto)};
  }
  // Mensagem enviada (IA ou atendente): medidas e segmento só das linhas de orçamento "⦿ …"
  const linhas = texto.split(/\n/).filter(l => l.includes("⦿"));
  const ia = new Set();
  for (const l of linhas) {
    const seg = segmentoDe(l);
    for (const m of medidas(l, false)) ia.add(`${m}|${seg.length === 1 ? seg[0] : ""}`);
  }
  const t = texto.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  return {cliente: false, medidas: [], medidas_ia: [...ia], segmentos: [], preco: texto.includes("⦿") && /por\s*\*?\s*r\$/i.test(texto),
          sem_estoque: /no momento nao temos|^\s*infelizmente/.test(t), categorias: [], frase: null};
}

// Várias mensagens de um cartão → um registro para o banco (a ordem não importa: datas pela mais antiga/mais nova)
export function agregar(lead, msgs) {
  const r = {lead, medidas: new Set(), medidas_ia: new Set(), segmentos: new Set(), categorias: new Set(), frases: [],
             sem_estoque: false, preco_prim: null, preco_ult: null, cli_prim: null, cli_ult: null};
  const iso = s => new Date(s * 1000).toISOString();
  const menor = (a, b) => (!a || b < a ? b : a), maior = (a, b) => (!a || b > a ? b : a);
  for (const m of [...msgs].sort((a, b) => (+a.em || 0) - (+b.em || 0))) {
    const x = resumir(m), em = iso(+m.em || Math.floor(Date.now() / 1000));
    x.medidas.forEach(v => r.medidas.add(v)); x.medidas_ia.forEach(v => r.medidas_ia.add(v));
    x.segmentos.forEach(v => r.segmentos.add(v)); x.categorias.forEach(v => r.categorias.add(v));
    if (x.frase) r.frases.push(x.frase);
    r.sem_estoque = r.sem_estoque || x.sem_estoque;
    if (x.preco) { r.preco_prim = menor(r.preco_prim, em); r.preco_ult = maior(r.preco_ult, em); }
    if (x.cliente) { r.cli_prim = menor(r.cli_prim, em); r.cli_ult = maior(r.cli_ult, em); }
  }
  return {...r, medidas: [...r.medidas], medidas_ia: [...r.medidas_ia], segmentos: [...r.segmentos], categorias: [...r.categorias],
          frases: [...new Set(r.frases)].slice(-3)};
}

// Formulário do webhook do Kommo → [{lead, cliente, em, texto}]
export function doWebhook(form) {
  const por = {};
  for (const [k, v] of form) {
    const m = /^message\[add\]\[(\d+)\]\[([a-z_]+)\]$/.exec(k);
    if (m) (por[m[1]] ||= {})[m[2]] = String(v);
  }
  return Object.values(por).filter(x => (x.entity_type || "lead") === "lead" && (x.element_type || "2") === "2" && +(x.entity_id || x.element_id))
    .map(x => ({lead: +(x.entity_id || x.element_id), cliente: (x.type || "") !== "outgoing", em: +(x.created_at || 0) || Math.floor(Date.now() / 1000), texto: x.text || ""}));
}

// ── Servidor ──────────────────────────────────────────────────────────────────────────────────────────────────────────
const CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "content-type"};

async function gravarLote(lote, fonte) {
  if (!lote.length) return 0;
  const chave = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  const resp = await fetch(Deno.env.get("SUPABASE_URL") + "/rest/v1/rpc/mercado_juntar_lote", {method: "POST",
    headers: {apikey: chave, Authorization: "Bearer " + chave, "Content-Type": "application/json"}, body: JSON.stringify({p_lote: lote, p_fonte: fonte})});
  if (!resp.ok) throw new Error("banco " + resp.status + " " + (await resp.text()).slice(0, 160));
  return lote.length;
}

if (typeof Deno !== "undefined" && Deno.serve) Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", {headers: CORS});
  const segredo = Deno.env.get("KOMMO_WEBHOOK_SEGREDO") || "";
  const k = new URL(req.url).searchParams.get("k") || "";
  if (!segredo || k !== segredo) return new Response("sem acesso", {status: 403, headers: CORS});
  try {
    const tipo = req.headers.get("content-type") || "";
    let n = 0;
    if (tipo.includes("application/json")) {          // carga pelo Chrome: {leads: [{lead_id, msgs: [{cliente, em, texto}]}]}
      const j = await req.json();
      n = await gravarLote((j.leads || []).filter(l => +l.lead_id).map(l => agregar(+l.lead_id, l.msgs || [])), "carga");
    } else {                                          // webhook do Kommo (formulário)
      const por = {};
      for (const m of doWebhook(await req.formData())) (por[m.lead] ||= []).push(m);
      n = await gravarLote(Object.entries(por).map(([lead, ms]) => agregar(+lead, ms)), "webhook");
    }
    return new Response(JSON.stringify({ok: true, cartoes: n}), {headers: {...CORS, "Content-Type": "application/json"}});
  } catch (e) {
    return new Response(JSON.stringify({ok: false, erro: String(e).slice(0, 200)}), {status: 500, headers: {...CORS, "Content-Type": "application/json"}});
  }
});
