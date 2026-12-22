/* funil-televendas.js · Painel "Funil do televendas" no fim do /televendas.html (pedido do TI, 27/11/2026)
   Lê funil_resumo e funil_abertos (SQL 33), gravados pelo robô funil_televendas.py (Kommo + Movere).
   Só aparece com login (televendas, gerente ou admin). Nada de nome ou telefone de cliente: o lead abre no Kommo.
   Nível 1: funil e gargalo, tempo de compra (mediana, IQR, P90, outliers, histograma, boxplot), velocidade do pipeline,
   oportunidades paradas (acima do P75 da etapa), coortes. Nível 2: ranking justo (z-score + Wilson, "inconclusivo"),
   diagnóstico por etapa, curva de sobrevivência, controle semanal (média ± 2 desvios). Nível 3: lead scoring, previsão
   do mês, alertas. No fim, a leitura estruturada. */
(function () {
  const KOMMO = "https://foxpneusltda.kommo.com/leads/detail/";
  const E = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const pct = (v, d = 0) => v == null ? "" : (v * 100).toFixed(d).replace(".", ",") + "%";
  const num = v => v == null ? "" : Number(v).toLocaleString("pt-BR", {maximumFractionDigits: 0});
  const dia = v => v == null ? "" : Number(v).toLocaleString("pt-BR", {maximumFractionDigits: 1}) + " d";
  const brl = v => v == null ? "" : Number(v).toLocaleString("pt-BR", {style: "currency", currency: "BRL", maximumFractionDigits: 0});
  const fmtD = iso => iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) : "";
  const NOME_ETAPA = {entrou: "Entrou", cotou: "Cotou", negociou: "Negociou", agendou: "Agendou", comprou: "Comprou"};
  const CLASSE = {"destaque": ["⭐ Destaque", "#16a34a"], "dentro do esperado": ["✓ Dentro do esperado", "#475569"],
                  "precisa de apoio": ["⚠ Precisa de apoio", "#CC1F1F"], "inconclusivo": ["… Inconclusivo", "#9aabb8"]};
  let R = {}, ABERTOS = [], periodo = "mes", operadora = "", soAtrasados = true;
  let M = {}, M_EM = "", mPer = "90d", mLoja = "";        // 12. Inteligência de mercado (mercado_resumo, SQL 49)
  // Lista venda por venda (SQL 50, mercado_vendas; só o admin lê): carregada ao abrir, filtrada na tela
  let V = null, vAberta = false, vBusca = "", vCam = "", vMais = 100;
  // Clicar na medida: os cartões do Kommo daquela medida (TI, 08/12/2026; SQL 51, mercado_cartoes)
  let mMed = "", cSit = "", cPerda = "", cMais = 100; const CART = {};
  const CAM = {telefone: "📞 mesmo telefone", cotacao: "🧾 cotação virou O.S.", codigo: "🪪 mesmo cadastro (código do cliente)",
    cotacao_outro_tel: "🧾 sem cartão: cotação do televendas, telefone de outra pessoa",
    inserido_validacao: "✍️ sem cartão: operador incluído na validação (rotina 348)",
    cartao_sem_medida: "🗂️ sem cartão com medida: o cartão do Kommo não tem medida",
    antes_do_cartao: "🕒 sem cartão: comprou antes de o cartão ser criado no Kommo"};
  // Vendas com o operador do televendas na O.S. que não ligam a nenhum cartão com medida (TI, 07/12/2026): de onde vieram
  const ORIGEM_SC = {
    cotacao_outro_tel: ["🧾 Cotação do televendas que virou venda com o telefone de outra pessoa", "A cotação foi feita pelo televendas, mas o telefone dela (e da nota) não é o do cartão no Kommo. Ex.: o cliente cotou com um número e a compra saiu no nome e no telefone de outra pessoa."],
    inserido_validacao: ["✍️ Operador incluído na validação (rotina 348)", "A cotação foi feita na loja (ou a venda não tem cotação) e o operador do televendas foi colocado depois, na validação. Ex.: o cliente falou com o televendas e quem foi à loja foi o pai, o irmão, o primo."],
    cartao_sem_medida: ["🗂️ O cliente tem cartão no Kommo, mas sem medida", "O telefone ou a cotação é de um cartão do Kommo que não tem medida de pneu (ex.: pediu peça, serviço, ou a medida não foi escrita). Por isso não entra nas procuras."],
    antes_do_cartao: ["🕒 Comprou antes de o cartão ser criado no Kommo", "O telefone bate com um cartão do Kommo, mas a compra foi antes desse cartão ser criado (ex.: comprou e depois chamou de novo no WhatsApp). Não pode contar como venda daquele cartão."]};

  const css = `
  #funil-tv{margin-top:28px}#funil-tv[hidden]{display:none}
  .ft-botao[hidden]{display:none!important}
  .ft-botao{display:inline-block;text-decoration:none;border:1px solid var(--fx-hd,#0F1F3D);background:var(--fx-hd,#0F1F3D);color:#fff;border-radius:8px;padding:7px 14px;font-weight:700;font-size:13px;cursor:pointer;white-space:nowrap}
  .ft-botao.on{background:var(--fx-s1,#fff);color:var(--fx-hd,#0F1F3D)}
  #funil-tv h2{font-size:20px;font-weight:800;color:var(--fx-tx0,#0f1f3d);margin:0 0 4px}
  #funil-tv .sub{font-size:12px;color:var(--fx-tx3,#7a8ba0);margin-bottom:14px}
  #funil-tv .ft-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:14px}
  #funil-tv .ft-bar button,#funil-tv .ft-bar select{border:1px solid var(--fx-bd,#e2e8f0);background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border-radius:8px;padding:7px 12px;font-weight:700;font-size:12px;cursor:pointer}
  #funil-tv .ft-bar button.on{background:var(--fx-hd,#0F1F3D);color:#fff;border-color:var(--fx-hd,#0F1F3D)}
  #funil-tv .ft-sec{background:var(--fx-s1,#fff);border:1px solid var(--fx-bd,#e2e8f0);border-radius:12px;padding:16px 18px;margin-bottom:14px;box-shadow:0 1px 3px #0001}
  #funil-tv .ft-sec h3{font-size:14px;font-weight:800;margin:0 0 4px;color:var(--fx-tx0,#0f1f3d)}
  #funil-tv .ft-sec .ex{font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-bottom:10px}
  #funil-tv .ft-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
  #funil-tv .ft-k{background:var(--fx-s1,#fff);border:1px solid var(--fx-bd,#e2e8f0);border-radius:10px;padding:12px 14px}
  #funil-tv .ft-k b{display:block;font-size:20px;font-weight:800;color:var(--fx-tx0,#0f1f3d)}
  #funil-tv .ft-k span{font-size:10px;text-transform:uppercase;letter-spacing:.5px;font-weight:700;color:var(--fx-tx3,#7a8ba0)}
  #funil-tv .ft-k small{display:block;font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:2px}
  #funil-tv table{font-size:12px}#funil-tv th{font-size:11px;padding:8px 6px;background:var(--fx-hd,#0F1F3D);color:#fff}
  #funil-tv td{padding:7px 6px;border-top:1px solid var(--fx-bd,#eef2f7)}
  #funil-tv .ft-tw{overflow-x:auto}
  #funil-tv .ft-bad{background:var(--fx-erbg,#fde8e8)}#funil-tv .ft-bad td{color:var(--fx-ertx,#b91c1c)}
  #funil-tv .ft-tag{display:inline-block;border-radius:99px;padding:2px 9px;font-size:11px;font-weight:700;color:#fff}
  #funil-tv .ft-alerta{background:var(--fx-avbg,#fff8e7);border:1px solid #fde68a;color:var(--fx-avtx,#92400e);border-radius:10px;padding:10px 14px;margin-bottom:14px;font-size:13px}
  #funil-tv .ft-leitura p{font-size:13px;line-height:1.6;margin:0 0 10px;color:var(--fx-tx,#1a2332)}
  #funil-tv .ft-leitura h4{font-size:13px;margin:14px 0 4px;color:var(--fx-tx0,#0f1f3d)}
  #funil-tv .ft-2{display:grid;grid-template-columns:1fr 1fr;gap:14px}@media(max-width:900px){#funil-tv .ft-2{grid-template-columns:1fr}}
  #funil-tv svg text{font-family:inherit}`;

  function sec(titulo, ex, corpo) { return `<div class="ft-sec"><h3>${titulo}</h3>${ex ? `<div class="ex">${ex}</div>` : ""}${corpo}</div>`; }

  // ── Gráficos (SVG feito à mão, sem biblioteca) ──
  function barrasFunil(f) {
    const et = ["entrou", "cotou", "agendou", "comprou"], max = f.etapas.entrou || 1, W = 560;
    const gar = f.gargalo;
    return `<svg viewBox="0 0 ${W} ${et.length * 46}" style="width:100%;max-width:${W}px">` + et.map((e, i) => {
      const v = f.etapas[e], w = Math.max(4, v / max * (W - 210)), y = i * 46;
      const p = i ? f.passos[i - 1] : null, ruim = p && gar === p.de + "→" + p.para;
      return `<rect x="0" y="${y + 6}" width="${w}" height="30" rx="5" fill="${ruim ? "#CC1F1F" : "#0F1F3D"}" opacity="${1 - i * .15}"/>
        <text x="${w + 8}" y="${y + 26}" font-size="13" font-weight="700" fill="currentColor">${NOME_ETAPA[e]}: ${num(v)}</text>
        ${p ? `<text x="${W - 4}" y="${y + 26}" font-size="12" text-anchor="end" fill="${ruim ? "#CC1F1F" : "#64748b"}">${pct(p.taxa)} da etapa anterior${ruim ? " · gargalo" : ""}</text>` : ""}`;
    }).join("") + `</svg>`;
  }
  function histograma(h) {
    // TI, 30/11/2026: títulos e faixas em português simples; número de cima não pode ficar cortado (T = folga no topo)
    const max = Math.max(1, ...h.map(x => x.n)), W = 520, H = 150, T = 18, bw = W / h.length;
    const faixa = x => x.ate == null ? x.de + " ou mais" : x.ate - 1 === x.de ? (x.de === 0 ? "mesmo dia" : x.de + " dia" + (x.de > 1 ? "s" : "")) : x.de + " a " + (x.ate - 1);
    return `<div style="font-size:12px;font-weight:700;margin-bottom:4px">Em quantos dias os clientes compraram (da entrada à compra)</div>
      <svg viewBox="0 0 ${W} ${H + T + 30}" style="width:100%;max-width:${W}px">` + h.map((x, i) => {
      const hh = x.n / max * H;
      return `<rect x="${i * bw + 3}" y="${T + H - hh}" width="${bw - 6}" height="${hh}" fill="#3b82f6" rx="3"/>
        <text x="${i * bw + bw / 2}" y="${T + H - hh - 4}" font-size="11" text-anchor="middle" fill="currentColor">${x.n ? num(x.n) : ""}</text>
        <text x="${i * bw + bw / 2}" y="${T + H + 16}" font-size="10" text-anchor="middle" fill="#64748b">${faixa(x)}</text>`;
    }).join("") + `<text x="${W / 2}" y="${T + H + 29}" font-size="10" text-anchor="middle" fill="#64748b">dias · o número em cima de cada barra = quantos clientes</text></svg>`;
  }
  function boxplot(ops) {
    const L = Object.entries(ops).filter(([, x]) => x.q1 != null);
    if (!L.length) return "<p>Ainda sem compras suficientes.</p>";
    const max = Math.max(...L.map(([, x]) => x.max || 0), 1), W = 560, x0 = 120, esc = v => x0 + v / max * (W - x0 - 20);
    const marcas = [0, Math.round(max / 2), max], yb = L.length * 34 + 6;
    return `<div style="font-size:12px;font-weight:700;margin-bottom:4px">Dias até a compra, por operadora</div>
      <svg viewBox="0 0 ${W} ${L.length * 34 + 26}" style="width:100%;max-width:${W}px">` + marcas.map(v => `<line x1="${esc(v)}" x2="${esc(v)}" y1="4" y2="${yb}" stroke="#e2e8f0"/>
        <text x="${esc(v)}" y="${yb + 14}" font-size="10" text-anchor="middle" fill="#64748b">${num(v)} d</text>`).join("") + L.map(([n, x], i) => {
      const y = i * 34 + 16;
      return `<text x="0" y="${y + 4}" font-size="12" fill="currentColor">${E(n)}</text>
        <line x1="${esc(x.min)}" x2="${esc(x.max)}" y1="${y}" y2="${y}" stroke="#94a3b8"/>
        <rect x="${esc(x.q1)}" y="${y - 9}" width="${Math.max(2, esc(x.q3) - esc(x.q1))}" height="18" fill="#bfdbfe" stroke="#3b82f6"/>
        <line x1="${esc(x.tempo_mediano)}" x2="${esc(x.tempo_mediano)}" y1="${y - 9}" y2="${y + 9}" stroke="#0F1F3D" stroke-width="2.5"/>`;
    }).join("") + `</svg><div style="font-size:11px;color:#64748b;line-height:1.5">▮ <b>Traço escuro</b>: o normal (metade dos clientes dela compra até ali) ·
      <span style="background:#bfdbfe;border:1px solid #3b82f6;padding:0 6px">caixa azul</span> onde fica a maioria (a metade do meio) ·
      <b>linha cinza</b>: do cliente mais rápido ao mais demorado. Quanto mais à esquerda, mais rápido a operadora fecha.</div>`;
  }
  // Curva de compra (Kaplan-Meier) em português simples (TI, 30/11/2026): grade, marcas em 7/15/30 dias e cartões "de cada 100"
  function curvaCompra(curva, chance) {
    const P = curva.map(([d, s]) => [d, 1 - s]);
    if (P.length < 2) return "<p>Ainda sem compras suficientes.</p>";
    const xmax = Math.max(...P.map(p => p[0]), 1), topo = Math.max(...P.map(p => p[1]), .01);
    const passo = topo <= .05 ? .01 : topo <= .1 ? .02 : topo <= .25 ? .05 : .1, ymax = Math.ceil(topo / passo) * passo;
    const W = 560, H = 190, x0 = 44, X = v => x0 + v / xmax * (W - x0 - 16), Y = v => 12 + (1 - v / ymax) * H;
    const em = d => { let v = 0; P.forEach(p => { if (p[0] <= d) v = p[1]; }); return v; };
    const de100 = v => Math.round(v * 100 * 10) / 10;
    let g = `<svg viewBox="0 0 ${W} ${H + 44}" style="width:100%;max-width:${W}px">`;
    for (let v = 0; v <= ymax + 1e-9; v += passo) g += `<line x1="${x0}" x2="${W - 16}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e2e8f0"/><text x="${x0 - 6}" y="${Y(v) + 4}" font-size="10" text-anchor="end" fill="#64748b">${Math.round(v * 100)}%</text>`;
    const tx = [0, 7, 15, 30, 45, 60, 90].filter(d => d <= xmax);
    if (!tx.includes(xmax)) tx.push(xmax);
    tx.forEach(d => { g += `<text x="${X(d)}" y="${H + 28}" font-size="10" text-anchor="middle" fill="#64748b">${d}</text>`; });
    g += `<text x="${(x0 + W) / 2}" y="${H + 42}" font-size="10" text-anchor="middle" fill="#64748b">dias depois de entrar</text>`;
    let pts = "", ant = null;
    P.forEach(p => { if (ant) pts += ` ${X(p[0])},${Y(ant[1])}`; pts += ` ${X(p[0])},${Y(p[1])}`; ant = p; });   // degraus: só sobe quando alguém compra
    g += `<polygon fill="#dbeafe" points="${X(P[0][0])},${Y(0)}${pts} ${X(ant[0])},${Y(0)}"/><polyline fill="none" stroke="#2563eb" stroke-width="2.4" points="${pts}"/>`;
    [7, 15, 30].filter(d => d <= xmax).forEach(d => {
      const v = em(d);
      g += `<line x1="${X(d)}" x2="${X(d)}" y1="${Y(v)}" y2="${Y(0)}" stroke="#0F1F3D" stroke-dasharray="3"/><circle cx="${X(d)}" cy="${Y(v)}" r="4.5" fill="#0F1F3D"/>
        <text x="${X(d)}" y="${Y(v) - 9}" font-size="11" font-weight="700" text-anchor="middle" fill="currentColor">${String(de100(v)).replace(".", ",")} em 100</text>`;
    });
    g += `</svg>`;
    const dias_ = Object.keys(chance).map(Number).sort((a, b) => a - b);
    const cartoes = dias_.map(d => `<div class="ft-k"><span>Em até ${d} dias</span><b>${pct(chance[d], 1)}</b><small>${d > xmax ? "a curva só vai até " + xmax + " dias: pode subir" : "≈ " + String(de100(chance[d])).replace(".", ",") + " de cada 100 clientes"}</small></div>`).join("");
    const c7 = chance["7"], c30 = chance["30"];
    const parte = c7 != null && c30 ? Math.round(c7 / c30 * 100) : null;
    const leitura = `<p style="font-size:12.5px;margin:8px 0 0"><b>Como ler:</b> a linha sobe cada vez que um cliente compra; quanto mais alta, mais clientes já compraram.` +
      (parte == null ? "" : ` <b>${parte}% das compras dos primeiros 30 dias acontecem na 1ª semana</b>.` + (parte >= 60
        ? " A linha sobe rápido no começo e depois quase para: quem não comprou em 7 dias dificilmente compra sozinho. É aí que o contato da equipe faz diferença."
        : " As compras se espalham pelo mês: vale manter o contato com o cliente nas semanas seguintes.")) + `</p>`;
    return `<div class="ft-grid" style="grid-template-columns:repeat(auto-fit,minmax(120px,1fr))">${cartoes}</div>${g}${leitura}`;
  }
  // Conversão semana a semana em português simples (TI, 30/11/2026): cartões, grade, todas as semanas no eixo e mouse em cada ponto
  function controleSemanal(s) {
    const S = s.semanas || [];
    if (!S.length || s.media == null) return "";
    const fora = new Set(s.fora || []), topo = Math.max(s.lim_sup || 0, ...S.map(w => w.taxa), .02);
    const passo = topo <= .05 ? .01 : topo <= .15 ? .02 : topo <= .3 ? .05 : .1, ymax = Math.ceil(topo * 1.08 / passo) * passo;
    const W = 560, H = 170, x0 = 40, X = i => x0 + 10 + i / Math.max(1, S.length - 1) * (W - x0 - 30), Y = v => 10 + (1 - v / ymax) * H;
    let g = `<svg viewBox="0 0 ${W} ${H + 44}" style="width:100%;max-width:${W}px">`;
    for (let v = 0; v <= ymax + 1e-9; v += passo) g += `<line x1="${x0}" x2="${W - 10}" y1="${Y(v)}" y2="${Y(v)}" stroke="#eef2f7"/><text x="${x0 - 6}" y="${Y(v) + 4}" font-size="10" text-anchor="end" fill="#64748b">${Math.round(v * 100)}%</text>`;
    g += `<rect x="${x0}" y="${Y(s.lim_sup)}" width="${W - x0 - 10}" height="${Math.max(1, Y(s.lim_inf) - Y(s.lim_sup))}" fill="#dcfce7"/>
      <line x1="${x0}" x2="${W - 10}" y1="${Y(s.media)}" y2="${Y(s.media)}" stroke="#16a34a" stroke-dasharray="4"/>
      <text x="${x0 + 4}" y="${Y(s.media) - 4}" font-size="10" fill="#15803d">média ${pct(s.media, 1)}</text>`;
    g += `<polyline fill="none" stroke="#0F1F3D" stroke-width="2.2" points="${S.map((w, i) => X(i) + "," + Y(w.taxa)).join(" ")}"/>`;
    const passoX = S.length > 10 ? 2 : 1;
    S.forEach((w, i) => {
      const vm = fora.has(w.semana), cor = !vm ? "#0F1F3D" : w.taxa > s.media ? "#16a34a" : "#CC1F1F";
      g += `<circle cx="${X(i)}" cy="${Y(w.taxa)}" r="${vm ? 5.5 : 3.5}" fill="${cor}"><title>Semana de ${fmtD(w.semana)}: ${pct(w.taxa, 1)} compraram em até 14 dias (${num(w.n)} clientes)${vm ? " · fora do normal" : ""}</title></circle>`;
      if (vm) g += `<text x="${X(i)}" y="${Y(w.taxa) + (w.taxa > s.media ? -9 : 17)}" font-size="10.5" font-weight="700" text-anchor="middle" fill="${cor}">${pct(w.taxa, 1)}</text>`;
      if (i % passoX === 0 || i === S.length - 1) g += `<text x="${X(i)}" y="${H + 26}" font-size="9.5" text-anchor="middle" fill="#64748b">${fmtD(w.semana)}</text>`;
    });
    g += `<text x="${(x0 + W) / 2}" y="${H + 40}" font-size="10" text-anchor="middle" fill="#64748b">semana em que o cliente entrou (começa na segunda-feira) · passe o mouse nos pontos</text></svg>`;
    const ult = S[S.length - 1], melhor = S.reduce((a, w) => w.taxa > a.taxa ? w : a), pior = S.reduce((a, w) => w.taxa < a.taxa ? w : a);
    const situ = fora.has(ult.semana) ? (ult.taxa > s.media ? "acima do normal 🎉" : "abaixo do normal ⚠️") : "dentro do normal";
    return `<div class="ft-grid" style="grid-template-columns:repeat(auto-fit,minmax(120px,1fr))">
      <div class="ft-k"><span>Última semana</span><b>${pct(ult.taxa, 1)}</b><small>sem. de ${fmtD(ult.semana)} · ${situ}</small></div>
      <div class="ft-k"><span>Média</span><b>${pct(s.media, 1)}</b><small>normal: ${pct(s.lim_inf, 1)} a ${pct(s.lim_sup, 1)}</small></div>
      <div class="ft-k"><span>Melhor semana</span><b>${pct(melhor.taxa, 1)}</b><small>sem. de ${fmtD(melhor.semana)}</small></div>
      <div class="ft-k"><span>Pior semana</span><b>${pct(pior.taxa, 1)}</b><small>sem. de ${fmtD(pior.semana)}</small></div></div>${g}
      <p style="font-size:12px;color:#64748b;margin:6px 0 0">Só aparecem semanas que já tiveram 14 dias para o cliente comprar (a semana atual e a anterior ainda não).</p>`;
  }
  function linha(pontos, {ymax = 1, faixa = null, W = 560, H = 160, rotX = v => v, rotY = v => pct(v)} = {}) {
    if (!pontos.length) return "";
    const xs = pontos.map(p => p[0]), xmin = Math.min(...xs), xmax = Math.max(...xs, xmin + 1);
    const X = v => 40 + (v - xmin) / (xmax - xmin) * (W - 60), Y = v => 10 + (1 - v / ymax) * H;
    let s = `<svg viewBox="0 0 ${W} ${H + 40}" style="width:100%;max-width:${W}px">`;
    if (faixa) s += `<rect x="40" y="${Y(faixa[1])}" width="${W - 60}" height="${Math.max(1, Y(faixa[0]) - Y(faixa[1]))}" fill="#dcfce7"/>
      <line x1="40" x2="${W - 20}" y1="${Y(faixa[2])}" y2="${Y(faixa[2])}" stroke="#16a34a" stroke-dasharray="4"/>`;
    s += `<polyline fill="none" stroke="#0F1F3D" stroke-width="2.2" points="${pontos.map(p => X(p[0]) + "," + Y(p[1])).join(" ")}"/>`;
    s += pontos.map(p => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="3.2" fill="${p[2] ? "#CC1F1F" : "#0F1F3D"}"/>`).join("");
    s += `<text x="4" y="${Y(ymax) + 4}" font-size="10" fill="#64748b">${rotY(ymax)}</text><text x="4" y="${Y(0)}" font-size="10" fill="#64748b">${rotY(0)}</text>`;
    s += `<text x="40" y="${H + 30}" font-size="10" fill="#64748b">${rotX(xmin)}</text><text x="${W - 20}" y="${H + 30}" font-size="10" text-anchor="end" fill="#64748b">${rotX(xmax)}</text></svg>`;
    return s;
  }

  // ── Leitura estruturada (texto automático, no fim do painel) ──
  function leitura(r, ops) {
    const f = r.funil, et = f.etapas, t = r.tempos.entrada_compra || {}, v = r.velocidade, prev = r.previsao || {};
    const apoio = Object.entries(ops).filter(([, x]) => x.classe === "precisa de apoio");
    const dest = Object.entries(ops).filter(([, x]) => x.classe === "destaque");
    const inc = Object.entries(ops).filter(([, x]) => x.classe === "inconclusivo");
    const paradas = ABERTOS.filter(a => a.atrasado).length;
    const coo = (r.coortes || []).filter(c => c.conv_30d != null), ult = coo[coo.length - 1], pen = coo[coo.length - 2];
    const p = [];
    p.push(`<h4>1. Resumo do período</h4><p>De ${fmtD(r.desde)} a ${fmtD(r.ate)} entraram <b>${num(et.entrou)}</b> clientes no Funil Principal (sem disparos e sem ${num(Object.values(r.fora_da_conta || {}).reduce((a, b) => a + b, 0))} contatos que não eram oportunidade). <b>${num(et.cotou)}</b> cotaram, <b>${num(et.agendou)}</b> agendaram e <b>${num(et.comprou)}</b> compraram: conversão geral de <b>${pct(f.geral, 1)}</b>.</p>`);
    if (f.gargalo) { const g = f.passos.find(x => x.de + "→" + x.para === f.gargalo);
      p.push(`<h4>2. Onde mais se perde (gargalo)</h4><p>A passagem <b>${NOME_ETAPA[g.de]} → ${NOME_ETAPA[g.para]}</b> tem a menor conversão (${pct(g.taxa)}): ${num(g.perdidos)} clientes ficam nessa etapa. É aqui que um ponto de melhoria rende mais.</p>`); }
    p.push(`<h4>3. Equipe</h4><p>${dest.length ? `Destaque: ${dest.map(([n]) => "<b>" + E(n) + "</b>").join(", ")}. ` : ""}${apoio.length ? `Precisa de apoio: ${apoio.map(([n, x]) => "<b>" + E(n) + "</b>" + (x.pior_etapa ? ` (perde mais em ${x.pior_etapa.replace("→", " → ")})` : "")).join(", ")}. ` : "Ninguém está claramente abaixo da equipe. "}${inc.length ? `Inconclusivo (poucos clientes ou intervalo que cruza a média, a diferença pode ser sorte): ${inc.map(([n]) => E(n)).join(", ")}.` : ""}</p>`);
    if (t.n) p.push(`<h4>4. Tempo até a compra</h4><p>Metade dos clientes compra em até <b>${dia(t.mediana)}</b> depois de entrar (mediana); a média é ${dia(t.media)} porque poucos clientes lentos puxam para cima. 50% ficam entre ${dia(t.q1)} e ${dia(t.q3)}; 90% compram em até ${dia(t.p90)}. ${t.outliers ? `${t.outliers} compra(s) muito fora do normal foram separadas.` : ""} Chance de comprar em até 30 dias: <b>${pct((r.sobrevivencia.chance || {})["30"], 1)}</b>.</p>`);
    if (v.por_dia != null) p.push(`<h4>5. Velocidade do pipeline</h4><p>Passam pelo funil cerca de <b>${brl(v.por_dia)} por dia</b> (${num(v.oportunidades)} oportunidades abertas × ${pct(v.conversao, 1)} de conversão × ${brl(v.ticket)} de ticket ÷ ${dia(v.ciclo_dias)} de ciclo). Para aumentar: mais oportunidades, mais conversão, ticket maior ou ciclo menor.</p>`);
    p.push(`<h4>6. Follow-up de hoje</h4><p>${paradas ? `<b>${num(paradas)}</b> oportunidade(s) estão paradas há mais tempo que o normal da etapa (acima do percentil 75). Comece pelas de maior chance de compra na lista de oportunidades paradas.` : "Nenhuma oportunidade parada além do normal."}</p>`);
    if (ult) p.push(`<h4>7. Tendência</h4><p>Dos clientes que entraram em ${ult.mes.slice(5, 7)}/${ult.mes.slice(0, 4)} (já com 30 dias), ${pct(ult.conv_30d, 1)} compraram em até 30 dias${pen ? `, contra ${pct(pen.conv_30d, 1)} de quem entrou em ${pen.mes.slice(5, 7)}/${pen.mes.slice(0, 4)}` : ""}. ${(r.semanal || {}).fora && r.semanal.fora.length ? "<b>Atenção:</b> houve semana fora dos limites normais no controle semanal." : "A conversão semanal está dentro da variação normal."}</p>`);
    if (prev.previsao != null) p.push(`<h4>8. Previsão do mês</h4><p>Já vendido pelo funil: ${brl(prev.vendido)}. Com a chance de compra de cada oportunidade aberta, a previsão para o fim do mês é <b>${brl(prev.previsao)}</b> (faixa provável de ${brl(prev.minimo)} a ${brl(prev.maximo)}). ${r.modelo && r.modelo.auc ? `O modelo acertou a ordem de quem compra em ${pct(r.modelo.auc)} dos pares testados (AUC).` : ""}</p>`);
    p.push(`<h4>9. Qualidade dos dados</h4><p>A previsão só é tão boa quanto as datas: manter marcadas no cartão do Kommo as etapas (cotação, negociação, agendamento) e mover para VENDA GANHA quem foi à loja deixa os números mais certos.</p>`);
    return p.join("");
  }

  // ── 12. Inteligência de mercado (briefing do TI, 06/12/2026) ─────────────────────────────────────────────────────────
  const TIPO_PERDA = {comprou_outro: "🏪 Comprou em outro lugar", preco: "💲 Preço", sem_estoque: "📦 Sem estoque / não trabalhamos",
                      sem_interesse: "⏸️ Sem interesse / adiou", sumiu: "🔇 Sumiu (recebeu o preço e não falou mais nada)", outros: "❔ Outros"};
  const COR_SEG = {Liso: "#475569", Misto: "#b45309", Lameiro: "#7c2d12", "Não identificado": "#9aabb8"};
  function segMix(segs) {
    const t = Object.values(segs || {}).reduce((a, b) => a + b, 0);
    return Object.entries(segs || {}).sort((a, b) => b[1] - a[1]).map(([s, n]) =>
      `<span style="color:${COR_SEG[s] || "#475569"};font-weight:${s === "Misto" || s === "Lameiro" ? 700 : 400}">${E(s)} ${pct(t ? n / t : null)}</span>`).join(" · ");
  }
  function mercado() {
    const ps = [["mes", "Este mês"], ["90d", "Últimos 90 dias"], ["desde_0109", "Desde 01/09/2026"]].filter(([k]) => M[k]);
    const titulo = "12. Inteligência de mercado";
    if (!ps.length) return sec(titulo, "Quais medidas cada loja mais procura, quanto vira venda e por que o resto se perde.",
      `<div style="font-size:13px;color:var(--fx-tx3,#7a8ba0)">Ainda sem dados. O robô roda todo dia à meia-noite.</div>`);
    if (!M[mPer]) mPer = ps[0][0];
    const r = M[mPer], lojas = Object.keys(r.lojas || {});
    if (mLoja && !r.lojas[mLoja]) mLoja = "";
    const g = mLoja ? r.lojas[mLoja] : r.geral, top = mLoja ? r.lojas[mLoja].top : r.top_geral;
    const SC = r.sem_cartao || null, scG = !SC ? {} : mLoja ? ((SC.lojas || {})[mLoja] || {vendas: 0, valor: 0}) : SC;
    let h = `<div class="ft-bar" style="margin-bottom:10px">${ps.map(([k, n]) => `<button data-mp="${k}" class="${k === mPer ? "on" : ""}">${n}</button>`).join("")}
      <select id="ft-mloja"><option value="">Todas as lojas</option>${lojas.map(l => `<option ${l === mLoja ? "selected" : ""}>${E(l)}</option>`).join("")}</select></div>`;
    h += `<div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-bottom:10px">Atualizado ${E(M_EM)} · ${num(r.leads)} clientes entraram no Kommo · ${num(r.com_medida)} informaram a medida · ${num(r.com_conversa)} com a conversa lida</div>`;
    const avisos = [];
    if (r.recentes) avisos.push(`${num(r.recentes)} clientes entraram nos últimos 60 dias e ainda podem comprar: a conversão das últimas semanas parece menor e sobe nas próximas rodadas.`);
    avisos.push(`Em muitas medidas de carro só existe pneu liso: o "Liso" que vem da cotação da IA mostra o que foi orçado, não uma escolha do cliente.`);
    if (r.com_medida && r.com_conversa < r.com_medida * 0.8) avisos.push(`As conversas ainda estão sendo lidas pela API do Kommo (a 1ª carga vai em partes): sem a conversa, não dá para saber quem sumiu depois do preço, e esses clientes ficam em "Outros".`);
    h += `<div class="ft-alerta">ℹ️ ${avisos.map(E).join("<br>ℹ️ ")}</div>`;
    const perdidos = Math.max(0, g.cotacoes - g.fechadas);
    h += `<div class="ft-grid">
      <div class="ft-k"><span>Procuras</span><b>${num(g.procuras)}</b><small>clientes que pediram uma medida</small></div>
      <div class="ft-k"><span>Cotações</span><b>${num(g.cotacoes)}</b><small>receberam o preço · ${pct(g.procuras ? g.cotacoes / g.procuras : null)}</small></div>
      <div class="ft-k"><span>Fechadas</span><b>${num(g.fechadas)}</b><small>${num(g.vendas)} vendas · ${brl(g.faturamento)}${scG.vendas ? `<br>+ ${num(scG.vendas)} vendas sem cartão (operador) · ${brl(scG.valor)}` : ""}</small></div>
      <div class="ft-k"><span>Conversão da cotação</span><b>${pct(g.conv_cotacao, 1)}</b><small>quem recebeu o preço e fechou ÷ recebeu preço</small></div>
      <div class="ft-k"><span>Conversão geral</span><b>${pct(g.conv_geral, 1)}</b><small>fechou ÷ procurou</small></div></div>`;
    // Funil das perdas
    const maxP = Math.max(1, ...Object.values(g.perdas || {}));
    let perdas = `<div style="font-size:13px;margin-bottom:8px">De <b>${num(g.cotacoes)}</b> cotações, <b>${num(g.fechadas)}</b> fecharam (${pct(g.conv_cotacao, 1)}) e <b>${num(perdidos)}</b> se perderam (${pct(g.cotacoes ? perdidos / g.cotacoes : null, 1)}). Cada cliente perdido entra em um tipo só, nesta ordem de prioridade:</div>`;
    perdas += `<div class="ft-tw"><table><tr><th style="text-align:left">Por que perdemos</th><th>Clientes</th><th>% das perdas</th><th style="width:35%"></th></tr>` +
      Object.keys(TIPO_PERDA).map(t => { const n = (g.perdas || {})[t] || 0; return `<tr><td style="text-align:left">${TIPO_PERDA[t]}</td><td>${num(n)}</td><td>${pct(perdidos ? n / perdidos : null, 1)}</td><td><div style="height:10px;border-radius:5px;background:${t === "sumiu" || t === "preco" ? "#CC1F1F" : "#64748b"};width:${(n / maxP * 100).toFixed(0)}%"></div></td></tr>`; }).join("") + `</table></div>`;
    const om = g.outros_motivos || [], of = g.outros_frases || [];
    if (om.length || of.length) perdas += `<div style="font-size:12px;margin-top:8px;color:var(--fx-tx2,#475569)">${om.length ? `<b>Em "Outros", o motivo do Kommo:</b> ${om.map(([m, n]) => `${E(m)} (${num(n)})`).join(" · ")}<br>` : ""}${of.length ? `<b>Frases mais comuns em "Outros":</b> ${of.map(([f, n]) => `"${E(f)}" (${num(n)})`).join(" · ")}` : ""}</div>`;
    if (g.perdas_sem_conversa) perdas += `<div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:6px">${num(g.perdas_sem_conversa)} perdas sem a conversa lida: o tipo saiu só do motivo do Kommo.</div>`;
    h += `<h4 style="font-size:13px;margin:6px 0">📉 Funil de conversão e perdas${mLoja ? " · " + E(mLoja) : ""}</h4>` + perdas;
    // Pediu a medida e não aparece que recebeu o preço (TI, 07/12/2026): por que conv. geral ≠ conv. da cotação, com os cartões para conferir
    if (g.sem_preco != null) {
      const lk = ids => (ids || []).map(i => `<a href="${KOMMO}${encodeURIComponent(i)}" target="_blank" rel="noopener" style="display:inline-block;margin:2px 4px 2px 0;padding:1px 7px;border:1px solid var(--fx-bd,#e2e8f0);border-radius:99px;font-size:11px;color:inherit">#${E(i)}</a>`).join("");
      h += `<div style="margin-top:12px;padding:10px 12px;border:1px solid var(--fx-bd,#e2e8f0);border-radius:10px;font-size:12.5px;line-height:1.55">
        <b>🔍 Pediram a medida, mas não aparece que receberam o preço: ${num(g.sem_preco)}</b> (${pct(g.procuras ? g.sem_preco / g.procuras : null, 1)} das procuras).
        É a diferença entre as procuras (${num(g.procuras)}) e as cotações (${num(g.cotacoes)}), e por isso a conversão geral fica um pouco menor que a da cotação.
        ${g.sem_preco_fechou ? `<b>${num(g.sem_preco_fechou)}</b> deles compraram mesmo assim.` : ""}<br>
        <span style="color:var(--fx-tx3,#7a8ba0);font-size:11.5px">Motivos mais comuns: a conversa ainda não foi lida (a carga vai em partes) · o preço foi passado de outro jeito (ligação, áudio, mensagem sem o "⦿ … por R$") e o cartão não foi marcado "2 - Fez cotação" nem "3 - Cotação criada pela IA" · o cliente foi direto à loja e a cotação foi feita lá (o relatório de cotações usado é o do televendas) · o cliente não tinha a medida em estoque ou era de outra cidade.</span>
        ${(g.ids_sem_preco_fechou || []).length ? `<details style="margin-top:6px"><summary style="cursor:pointer;font-weight:700">Compraram sem cotação registrada: abrir os cartões no Kommo (${num(g.ids_sem_preco_fechou.length)} mais recentes)</summary><div style="margin-top:4px">${lk(g.ids_sem_preco_fechou)}</div></details>` : ""}
        ${(g.ids_sem_preco || []).length ? `<details style="margin-top:4px"><summary style="cursor:pointer;font-weight:700">Todos sem preço registrado: abrir os cartões no Kommo (${num(g.ids_sem_preco.length)} mais recentes)</summary><div style="margin-top:4px">${lk(g.ids_sem_preco)}</div></details>` : ""}
      </div>`;
    }
    // Top 10 medidas (clicar na medida abre os cartões do Kommo; "Vendidos no período" = todas as vendas do televendas pelo dia da venda)
    const VEND = r.vendidos ? ((mLoja ? (r.vendidos_lojas || {})[mLoja] : r.vendidos) || {}) : null;
    const vd = m => { const v = VEND && VEND[m]; return v ? `${num(v.vendas)}${v.pneus ? ` <small style="color:#64748b">· ${num(v.pneus)} pneus</small>` : ""}` : "0"; };
    h += `<h4 style="font-size:13px;margin:16px 0 6px">🛞 As 10 medidas mais procuradas${mLoja ? " · " + E(mLoja) : " · todas as lojas"}</h4>
      <div class="ft-tw"><table><tr><th>#</th><th>Medida</th><th style="text-align:left">Segmento</th><th>Procuras</th><th>Cotações</th><th>Fechadas</th><th>Conv. da cotação</th><th>Conv. geral</th>${VEND ? `<th title="Todas as vendas do televendas desta medida no período, pelo dia da venda: também de quem entrou no Kommo antes do período e de quem não tem cartão no Kommo (operador do televendas na O.S.)">Vendidos no período</th>` : ""}</tr>` +
      (top || []).map((x, i) => `<tr${x.medida === mMed ? ` style="background:var(--fx-acbg,#eef2ff)"` : ""}><td>${i + 1}</td><td><a href="#" data-mmed="${E(x.medida)}" style="color:inherit;font-weight:800" title="Ver os cartões do Kommo desta medida">${E(x.medida)} 🔎</a></td><td style="text-align:left;font-size:11px">${segMix(x.segs)}</td><td>${num(x.procuras)}</td><td>${num(x.cotacoes)}</td><td>${num(x.fechadas)}</td><td>${pct(x.conv_cotacao, 1)}</td><td><b>${pct(x.conv_geral, 1)}</b></td>${VEND ? `<td>${vd(x.medida)}</td>` : ""}</tr>`).join("") + `</table></div>
      <div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:4px">Clique na medida para ver cada cliente do Kommo que pediu (quem fechou, quem recebeu o preço e não fechou, e por quê). <b>Fechadas</b> = clientes que ENTRARAM no período e compraram; <b>Vendidos no período</b> = todas as vendas do televendas daquela medida feitas no período (pelo dia da venda), também de quem entrou antes ou não tem cartão no Kommo.</div>
      <div class="ft-bar" style="margin:8px 0"><input id="ft-mmed-busca" placeholder="Outra medida, ex.: 175/70R14" value="${E(mMed)}" style="border:1px solid var(--fx-bd,#e2e8f0);background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border-radius:8px;padding:7px 10px;font-size:12px;width:200px"><button type="button" id="ft-mmed-ver" class="ft-botao on">Ver cartões</button>${mMed ? `<button type="button" id="ft-mmed-fechar" class="ft-botao">Fechar a lista</button>` : ""}</div>
      <div id="ft-cart">${mMed ? cartoesHtml() : ""}</div>`;
    if (VEND && Object.keys(VEND).length) {
      const mv = Object.entries(VEND).sort((a, b) => b[1].vendas - a[1].vendas).slice(0, 10);
      h += `<div style="font-size:12px;margin-top:8px"><b>🏆 Medidas mais vendidas no período (televendas):</b> ${mv.map(([m, v]) => `<a href="#" data-mmed="${E(m)}" style="color:inherit">${E(m)}</a> (${num(v.vendas)})`).join(" · ")}</div>`;
    }
    // Por loja
    if (!mLoja) {
      h += `<h4 style="font-size:13px;margin:16px 0 6px">🏬 Por loja</h4><div class="ft-tw"><table><tr><th style="text-align:left">Loja</th><th>Procuras</th><th>Cotações</th><th>Fechadas</th><th>Conv. da cotação</th><th>Conv. geral</th><th>Medida mais procurada</th><th style="text-align:left">Maior perda</th>${SC ? "<th>Vendas sem cartão<br><small>(operador na O.S.)</small></th>" : ""}</tr>` +
        lojas.map(l => { const s = SC ? (SC.lojas || {})[l] : null; const x = r.lojas[l], t = (x.top || [])[0], mp = Object.entries(x.perdas || {}).sort((a, b) => b[1] - a[1])[0];
          return `<tr><td style="text-align:left"><a href="#" data-ml="${E(l)}" style="color:inherit;font-weight:700">${E(l)}</a></td><td>${num(x.procuras)}</td><td>${num(x.cotacoes)}</td><td>${num(x.fechadas)}</td><td>${pct(x.conv_cotacao, 1)}</td><td><b>${pct(x.conv_geral, 1)}</b></td><td>${t ? `${E(t.medida)} <small style="color:#64748b">(${E(t.segmento)})</small>` : ""}</td><td style="text-align:left">${mp && mp[1] ? `${TIPO_PERDA[mp[0]]} (${num(mp[1])})` : ""}</td>${SC ? `<td>${s ? `${num(s.vendas)} <small style="color:#64748b">${brl(s.valor)}</small>` : ""}</td>` : ""}</tr>`; }).join("") + `</table></div>
        <div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:4px">Clique na loja para ver as 10 medidas dela. Loja = campo "Lojas" do cartão no Kommo.</div>`;
      const sg = r.segmentos || {}, ts = Object.values(sg).reduce((a, b) => a + b, 0);
      h += `<div class="ft-2" style="margin-top:14px"><div><h4 style="font-size:13px;margin:0 0 6px">Segmento pedido</h4>${["Liso", "Misto", "Lameiro", "Não identificado"].map(s => `<div style="font-size:13px">${E(s)}: <b>${pct(ts ? (sg[s] || 0) / ts : null)}</b> <small style="color:#64748b">(${num(sg[s] || 0)})</small></div>`).join("")}</div>
        <div><h4 style="font-size:13px;margin:0 0 6px">Misto (A/T) mais procurado</h4>${(r.misto_top || []).slice(0, 6).map(([m, n]) => `<div style="font-size:13px">${E(m)} <small style="color:#64748b">(${num(n)})</small></div>`).join("") || "<small>Nenhum ainda</small>"}</div></div>`;
    }
    // Caminhos
    const c = r.caminhos || {};
    // Cada cliente que comprou numa linha só, pela combinação de caminhos que confirmou a venda (TI, 07/12/2026: "não entendi")
    const COMBO = {
      "cotacao+telefone": ["📞🧾 Telefone e cotação batem", "Cotou com o telefone do Kommo, a cotação virou O.S. e a nota saiu com o mesmo telefone. É a confirmação mais forte."],
      "telefone": ["📞 Só pelo telefone", "A nota de venda (ou a O.S.) tem o mesmo telefone do Kommo, mas a venda não veio de uma cotação do televendas. Ex.: o cliente foi direto à loja e comprou."],
      "cotacao": ["🧾 Só pela cotação", "A cotação do cliente virou O.S., mas a nota saiu com outro telefone ou sem telefone (ex.: no nome do marido, da esposa ou da empresa). Não é erro: o nº da cotação não repete. Vale abrir o cartão para conferir."],
      "codigo": ["🪪 Só pelo código do cadastro", "A venda saiu com outro telefone, mas no cadastro do mesmo cliente (código achado numa venda ou O.S. dele)."],
      "codigo+telefone": ["📞🪪 Telefone e código do cadastro", "Comprou com o mesmo telefone e também em outra venda no mesmo cadastro."],
      "codigo+cotacao": ["🧾🪪 Cotação e código do cadastro", "A cotação virou O.S. e o mesmo cadastro comprou de novo com outro telefone."],
      "codigo+cotacao+telefone": ["📞🧾🪪 Os 3 caminhos", "Telefone, cotação e cadastro confirmam a venda."]};
    const cb = Object.entries(c.combos || {}).sort((a, b) => b[1] - a[1]), totCb = cb.reduce((a, [, n]) => a + n, 0);
    h += `<h4 style="font-size:13px;margin:16px 0 6px">🔗 Como confirmamos as vendas no Movere</h4>
      <div style="font-size:12px;margin-bottom:6px">Dos <b>${num(totCb || c.telefone)}</b> clientes que compraram (todas as lojas), cada um aparece em <b>uma linha só</b>, conforme o que confirmou a venda:</div>` +
      (cb.length ? `<div class="ft-tw"><table><tr><th style="text-align:left">Como a venda foi confirmada</th><th>Clientes</th><th>%</th><th style="text-align:left">O que quer dizer</th></tr>` +
        cb.map(([k, n]) => { const [t, d] = COMBO[k] || [k, ""], ids = (c.combos_ids || {})[k] || [];
          const lks = ids.length ? `<details style="margin-top:3px"><summary style="cursor:pointer;color:var(--fx-tx3,#7a8ba0)">ver ${ids.length < n ? "os " + ids.length + " mais recentes" : (ids.length === 1 ? "o cartão" : "os " + ids.length + " cartões")} no Kommo</summary>${ids.map(i => `<a href="${KOMMO}${encodeURIComponent(i)}" target="_blank" rel="noopener" style="display:inline-block;margin:2px 4px 0 0;padding:0 6px;border:1px solid var(--fx-bd,#e2e8f0);border-radius:99px;color:inherit">#${E(i)}</a>`).join("")}</details>` : "";
          return `<tr><td style="text-align:left;white-space:nowrap"><b>${E(t)}</b></td><td>${num(n)}</td><td>${pct(totCb ? n / totCb : null, 1)}</td><td style="text-align:left;font-size:11.5px">${E(d)}${lks}</td></tr>`; }).join("") +
        `<tr><td style="text-align:left"><b>Total</b></td><td><b>${num(totCb)}</b></td><td>100%</td><td></td></tr></table></div>`
      : `<div class="ft-tw"><table><tr><th style="text-align:left">Caminho</th><th>Clientes</th><th>Só por este caminho</th></tr>
      <tr><td style="text-align:left">1. Telefone direto na venda</td><td>${num(c.telefone)}</td><td>${num(c.so_telefone)}</td></tr>
      <tr><td style="text-align:left">2. A cotação virou venda (O.S.)</td><td>${num(c.cotacao)}</td><td>${num(c.so_cotacao)}</td></tr>
      <tr><td style="text-align:left">3. Código do cliente numa venda (cadastro com outro telefone)</td><td>${num(c.codigo)}</td><td>${num(c.so_codigo)}</td></tr></table></div>`) + `
      <div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:4px">Sempre pelos últimos 8 dígitos do telefone; telefones genéricos (88888888, 12345678…) ficam fora. A venda conta até 60 dias depois da entrada no Kommo ou de uma cotação nova${c.operador_depois_60 ? `; ${num(c.operador_depois_60)} clientes contaram depois dos 60 dias porque o operador do televendas estava na venda` : ""}. Cliente que fechou por mais de um caminho conta uma vez.</div>`;
    if (SC) {
      const sl = Object.entries(SC.lojas || {}).filter(([l]) => !mLoja || l === mLoja), so = Object.entries(SC.operadores || {});
      const orig = Object.keys(ORIGEM_SC).map(k => [k, (SC.origens || {})[k] || {vendas: 0, valor: 0}]);
      h += `<h4 style="font-size:13px;margin:16px 0 6px">📞 Vendas com operador do televendas que não estão ligadas a nenhum cartão do Kommo</h4>
        <div style="font-size:12.5px;margin-bottom:6px"><b>${num(scG.vendas || 0)}</b> vendas · <b>${brl(scG.valor || 0)}</b>${mLoja ? " · " + E(mLoja) : " · todas as lojas"} (pelo dia da venda no período escolhido).
        O.S. com um operador do televendas (gravado na cotação ou incluído depois pela rotina 348) que não batem com nenhum cliente que pediu medida no Kommo. Valor = a nota de venda (canceladas e transferências ficam fora, igual ao painel do Televendas).
        <b>Contam como venda do televendas para a loja que vendeu</b>, mas ficam fora das procuras e da conversão (não dá para saber o que o cliente pediu no Kommo).</div>` +
        (mLoja ? "" : `<div class="ft-tw"><table><tr><th style="text-align:left">De onde veio</th><th>Vendas</th><th>Valor</th><th style="text-align:left">O que quer dizer</th></tr>` +
          orig.map(([k, x]) => `<tr><td style="text-align:left"><b>${E(ORIGEM_SC[k][0])}</b></td><td>${num(x.vendas)}</td><td>${brl(x.valor)}</td><td style="text-align:left;font-size:11.5px">${E(ORIGEM_SC[k][1])}</td></tr>`).join("") +
          `<tr><td style="text-align:left"><b>Total</b></td><td><b>${num(SC.vendas)}</b></td><td><b>${brl(SC.valor)}</b></td><td></td></tr></table></div>`) +
        `<div class="ft-2" style="margin-top:8px">${sl.length && !mLoja ? `<div class="ft-tw"><table><tr><th style="text-align:left">Loja que vendeu</th><th>Vendas</th><th>Valor</th></tr>${sl.map(([l, x]) => `<tr><td style="text-align:left">${E(l)}</td><td>${num(x.vendas)}</td><td>${brl(x.valor)}</td></tr>`).join("")}</table></div>` : "<div></div>"}
          ${so.length && !mLoja ? `<div class="ft-tw"><table><tr><th style="text-align:left">Operador na O.S.</th><th>Vendas</th><th>Valor</th></tr>${so.map(([l, x]) => `<tr><td style="text-align:left">${E(l)}</td><td>${num(x.vendas)}</td><td>${brl(x.valor)}</td></tr>`).join("")}</table></div>` : "<div></div>"}</div>
        <div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:4px">Para ver cada uma (cotação, O.S., nota e loja): abra "🧾 Conferir venda por venda" logo abaixo e escolha a origem no filtro de caminhos.</div>`;
    }
    h += `<details id="ft-vendas" ${vAberta ? "open" : ""} style="margin-top:16px;font-size:12.5px"><summary style="cursor:pointer;font-weight:800;font-size:13px">🧾 Conferir venda por venda (cartão do Kommo → cotação → O.S. → nota)</summary><div id="ft-vendas-corpo" style="margin-top:8px">${vAberta ? listaVendas() : ""}</div></details>`;
    h += `<details style="margin-top:16px;font-size:12.5px;line-height:1.6;color:var(--fx-tx,#1a2332)"><summary style="cursor:pointer;font-weight:800;font-size:13px">ℹ️ Como cada número é calculado (de onde vem cada dado)</summary>
      <div style="margin-top:8px">
      <p><b>📥 Entrada (clientes que entraram)</b>: cada cartão (lead) criado no Kommo no período, em <b>qualquer funil</b>, com a data de criação do cartão. A <b>loja</b> é o campo "Lojas" do cartão (sem o campo = "Sem loja").</p>
      <p><b>🛞 Procura</b>: cartão com pelo menos uma medida de pneu. A medida vem do campo <b>Produtos</b> do Kommo ou do que o <b>cliente escreveu</b> na conversa (lida pela API do Kommo). Medida de exemplo da IA ("Ex: 175/65R14") não conta. O <b>segmento</b> (Liso, Misto, Lameiro) vem do campo Segmento ou do que o cliente falou; se ele não falou, do pneu que a IA orçou para aquela medida.</p>
      <p><b>🧩 Liso e Misto no mesmo orçamento</b>: não duplica. Cada cliente conta <b>1 procura por medida que ELE pediu</b>. Se a IA mandou a mesma medida em Liso e em Misto, o segmento daquela medida fica "Não identificado" (a IA ofereceu os dois, o cliente não escolheu). Se o cliente falou "quero misto", vale Misto, mesmo que a IA tenha mandado o liso também. Medida que só a IA ofereceu (alternativa) não conta como procura. Se o cliente pediu os dois ("liso ou misto"), a medida conta 1 vez nas procuras e aparece nos 2 segmentos no quadro de segmento.</p>
      <p><b>💲 Cotação (recebeu o preço)</b>: basta <b>um</b> destes: a mensagem da IA ou da equipe com o orçamento ("⦿ … por R$") na conversa · o campo "2 - Fez cotação" ou "3 - Cotação criada pela IA" do Trackeamento · uma cotação do televendas no Movere (relatório de cotações) com o mesmo telefone, a partir do dia da entrada.</p>
      <p><b>✅ Venda (fechou)</b>: conferida no <b>Movere</b>, sempre pelos <b>últimos 8 dígitos</b> do telefone do contato no Kommo:<br>
      1. <b>Telefone direto na venda</b>: nota de venda no BI do Movere (relatório de vendas de todas as lojas) ou O.S. na API do Movere com o telefone do cliente.<br>
      2. <b>A cotação virou venda</b>: o nº da cotação do Movere desse telefone aparece numa O.S. (com nota ou ainda aberta), mesmo que a nota tenha outro telefone ou nenhum.<br>
      3. <b>Código do cliente</b>: o código do cadastro achado nos caminhos 1 ou 2 aparece em outra venda com outro telefone (cadastro antigo). Código usado por muita gente (consumidor final) fica fora.<br>
      Regras: venda <b>antes</b> da entrada no Kommo nunca conta · conta até <b>60 dias</b> depois da entrada, de uma cotação nova ou de outro cartão do mesmo telefone · depois disso, só se o <b>operador do televendas</b> estiver na O.S. · telefones genéricos (88888888, 12345678, todos iguais) ficam fora · a mesma venda achada por 2 caminhos conta uma vez · na conversão, cada cliente conta uma vez (nunca passa de 100%) · <b>valor = a nota de venda da API do Movere</b> (a mesma base do painel do Televendas): nota cancelada, transferência e remessa não contam, nem quando o BI ainda mostra · <b>cliente com 2 cartões no Kommo</b> (mesmo telefone): a venda conta <b>uma vez só</b>, no cartão que entrou por último antes da compra.</p>
      <p><b>📉 Perdas</b>: quem recebeu o preço e não fechou, um tipo por cliente nesta ordem: 1 comprou em outro lugar · 2 preço · 3 sem estoque / não trabalhamos · 4 sem interesse / adiou · 5 sumiu (recebeu o preço e não escreveu mais nada) · 6 outros. Vem das frases do cliente na conversa, da resposta da IA ("No momento não temos") e do motivo de perda do Kommo.</p>
      <p><b>Conversões</b>: <b>da cotação</b> = quem recebeu o preço e fechou ÷ quem recebeu o preço · <b>geral</b> = todos que fecharam ÷ todos que pediram uma medida (inclui quem comprou sem cotação registrada). As duas ficam diferentes porque nem todo mundo que pede a medida aparece como "recebeu o preço": veja o quadro 🔍 logo abaixo das perdas, com os cartões para conferir no Kommo.</p></div></details>`;
    return sec(titulo, "Quais medidas cada loja mais procura, quanto vira venda e por que o resto se perde. Atualiza todo dia à meia-noite.", h);
  }

  // ── Cartões do Kommo de uma medida (SQL 51) ──
  function chaveCart() { const r = M[mPer] || {}; return [mMed, r.desde, r.ate, mLoja].join("|"); }
  function situacao(c) { return c.fechou ? "fechou" : c.recebeu_preco ? "perdeu" : "sem_preco"; }
  function cartoesHtml() {
    const L0 = CART[chaveCart()];
    let h = `<h4 style="font-size:13px;margin:14px 0 6px">🗂️ Clientes do Kommo que pediram <b>${E(mMed)}</b>${mLoja ? " · " + E(mLoja) : ""} · ${E(((M[mPer] || {}).desde || "").split("-").reverse().join("/"))} a ${E(((M[mPer] || {}).ate || "").split("-").reverse().join("/"))}</h4>`;
    if (!L0) return h + `<div style="color:var(--fx-tx3,#7a8ba0)">Carregando…</div>`;
    if (L0.erro) return h + `<div style="color:var(--fx-tx3,#7a8ba0)">${E(L0.erro)}</div>`;
    const n = {fechou: 0, perdeu: 0, sem_preco: 0}; L0.forEach(c => n[situacao(c)]++);
    const pc = {}; L0.filter(c => situacao(c) === "perdeu").forEach(c => { pc[c.perda || "outros"] = (pc[c.perda || "outros"] || 0) + 1; });
    const chip = (k, t) => `<button type="button" data-csit="${k}" class="${cSit === k ? "on" : ""}" style="margin:0 6px 6px 0">${t}</button>`;
    h += `<div class="ft-bar">${chip("", `Todos (${num(L0.length)})`)}${chip("fechou", `✅ Fecharam (${num(n.fechou)})`)}${chip("perdeu", `❌ Receberam o preço e não fecharam (${num(n.perdeu)})`)}${chip("sem_preco", `⚪ Não aparece que receberam o preço (${num(n.sem_preco)})`)}</div>`;
    if (cSit === "perdeu") h += `<div class="ft-bar">${[["", "Todos os motivos"], ...Object.keys(TIPO_PERDA).map(k => [k, `${TIPO_PERDA[k]} (${num(pc[k] || 0)})`])].map(([k, t]) => `<button type="button" data-cperda="${k}" class="${cPerda === k ? "on" : ""}" style="margin:0 6px 6px 0;font-size:11px">${t}</button>`).join("")}</div>`;
    const L = L0.filter(c => (!cSit || situacao(c) === cSit) && (!cPerda || cSit !== "perdeu" || (c.perda || "outros") === cPerda));
    if (!L.length) return h + `<div style="color:var(--fx-tx3,#7a8ba0)">Nenhum cliente com esse filtro.</div>`;
    const dh = t => t ? new Date(t).toLocaleString("pt-BR", {timeZone: "America/Porto_Velho", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}) : "";
    h += `<div class="ft-tw"><table><tr><th style="text-align:left">Cartão do Kommo</th><th>Entrou</th><th style="text-align:left">Loja</th><th>Segmento</th><th>Recebeu o preço</th><th>Fechou</th><th style="text-align:left">Por que não fechou</th><th style="text-align:left">Última mensagem do cliente</th></tr>` +
      L.slice(0, cMais).map(c => {
        const sit = situacao(c), sg = ((c.segmentos || {})[mMed] || []).join(", ");
        const porque = sit === "fechou" ? "" : sit === "sem_preco" ? `<small>não aparece que recebeu o preço</small>` :
          `${TIPO_PERDA[c.perda] || E(c.perda || "")}${c.motivo_kommo ? `<br><small>Kommo: ${E(c.motivo_kommo)}</small>` : ""}${c.conversa ? "" : `<br><small>conversa ainda não lida</small>`}`;
        return `<tr><td style="text-align:left"><a href="${KOMMO}${encodeURIComponent(c.lead_id)}" target="_blank" rel="noopener">#${E(c.lead_id)}</a></td><td>${fmtD(c.entrou)}</td><td style="text-align:left">${E(c.loja)}</td><td style="font-size:11px">${E(sg)}</td>
          <td>${c.recebeu_preco ? `✅ ${E(dh(c.preco_em))}` : "⚪"}</td><td>${c.fechou ? `✅ ${fmtD(c.comprou_em)} · ${brl(c.valor)}${c.vendas > 1 ? ` <small>(${num(c.vendas)} vendas)</small>` : ""}` : "❌"}</td>
          <td style="text-align:left;font-size:11.5px">${porque}</td><td style="text-align:left;font-size:11.5px">${c.frase ? `"${E(c.frase)}"<br><small style="color:#64748b">${E(dh(c.cliente_ult))}</small>` : ""}</td></tr>`; }).join("") + `</table></div>`;
    if (L.length > cMais) h += `<button id="ft-cmais" type="button" class="ft-botao on" style="margin-top:8px">Mostrar mais (${num(L.length - cMais)} restantes)</button>`;
    h += `<div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:6px">Clique no cartão para abrir a conversa no Kommo. "Fechou" = comprou no Movere (nota ou O.S.) depois de entrar no Kommo, pelas regras do quadro ℹ️. A última mensagem tem os números trocados por ••••. Nada de nome nem telefone.</div>`;
    return h;
  }
  async function carregarCartoes(box) {
    const k = chaveCart(); if (!mMed || CART[k]) return;
    const r = M[mPer] || {};
    try {
      const out = [];
      for (let ini = 0; ini < 50000; ini += 1000) {
        const q = await lerTV(`${SB_URL}/rest/v1/mercado_cartoes?select=lead_id,entrou,loja,segmentos,recebeu_preco,preco_em,fechou,comprou_em,valor,vendas,perda,motivo_kommo,conversa,cliente_ult,frase`
          + `&medidas=cs.${encodeURIComponent("{" + mMed + "}")}&entrou=gte.${r.desde}&entrou=lte.${r.ate}${mLoja ? `&loja=eq.${encodeURIComponent(mLoja)}` : ""}&order=entrou.desc,lead_id.desc&offset=${ini}&limit=1000`);
        if (!q.ok) throw new Error(q.status === 404 ? "A lista ainda não existe: falta rodar o passo 51 no Supabase." : "erro " + q.status);
        const p = await q.json(); out.push(...p);
        if (p.length < 1000) break;
      }
      CART[k] = out.length ? out : (Object.keys(CART).some(x => (CART[x] || []).length) ? [] : {erro: "Nenhum cartão ainda (ou o seu login não é de admin). O robô preenche a lista à meia-noite."});
    } catch (e) { CART[k] = {erro: "Não consegui carregar: " + e.message}; }
    const c = box.querySelector("#ft-cart"); if (c && chaveCart() === k) { c.innerHTML = cartoesHtml(); ligarCartoes(box); }
  }
  function ligarCartoes(box) {
    const abrir = m => { mMed = (m || "").trim().toUpperCase().replace(/\s+/g, ""); cSit = ""; cPerda = ""; cMais = 100; desenhar();
      const c = document.getElementById("ft-cart"); c && c.scrollIntoView({behavior: "smooth", block: "start"}); };
    box.querySelectorAll("[data-mmed]").forEach(a => a.onclick = ev => { ev.preventDefault(); abrir(a.dataset.mmed); });
    const b = box.querySelector("#ft-mmed-ver"), i = box.querySelector("#ft-mmed-busca");
    if (b && i) { b.onclick = () => abrir(i.value); i.onkeydown = e => { if (e.key === "Enter") abrir(i.value); }; }
    const f = box.querySelector("#ft-mmed-fechar"); if (f) f.onclick = () => { mMed = ""; desenhar(); };
    const corpo = () => { const c = box.querySelector("#ft-cart"); if (c) { c.innerHTML = cartoesHtml(); ligarCartoes(box); } };
    box.querySelectorAll("#ft-cart [data-csit]").forEach(x => x.onclick = () => { cSit = x.dataset.csit; cPerda = ""; cMais = 100; corpo(); });
    box.querySelectorAll("#ft-cart [data-cperda]").forEach(x => x.onclick = () => { cPerda = x.dataset.cperda; cMais = 100; corpo(); });
    const m = box.querySelector("#ft-cmais"); if (m) m.onclick = () => { cMais += 200; corpo(); };
    carregarCartoes(box);
  }

  // Uma linha por venda, no período e na loja escolhidos lá em cima (pela data em que o cliente entrou no Kommo, igual aos números)
  function listaVendas() {
    if (V === null) return `<div style="color:var(--fx-tx3,#7a8ba0)">Carregando a lista…</div>`;
    if (V.erro) return `<div style="color:var(--fx-tx3,#7a8ba0)">${E(V.erro)}</div>`;
    const r = M[mPer] || {}, de = r.desde || "", ate = r.ate || "9999";
    const b = vBusca.replace(/\D/g, "");
    const qd = v => v.lead_id ? (v.entrou || "") : (v.dia || "");      // sem cartão: pelo dia da venda
    const L = V.filter(v => qd(v) >= de && qd(v) <= ate && (!mLoja || v.loja_kommo === mLoja)
      && (!vCam || (v.caminhos || []).includes(vCam))
      && (!b || [v.lead_id, ...(v.cotacoes || []), ...(v.os || []), ...(v.notas || [])].some(x => String(x).includes(b))));
    const tot = L.reduce((a, v) => a + Number(v.valor || 0), 0), cli = new Set(L.filter(v => v.lead_id).map(v => v.lead_id)).size;
    let h = `<div style="margin-bottom:8px">Cada linha é <b>uma venda</b> de um cliente que passou pelo Kommo (período e loja escolhidos lá em cima, pela data em que entrou no Kommo). As vendas "sem cartão" (operador do televendas na O.S.) entram pelo dia da venda. Clique no cartão para abrir no Kommo; a cotação, a O.S. e a nota são os números do Movere. Nada de nome nem telefone.</div>
      <div class="ft-bar" style="margin-bottom:8px"><input id="ft-vbusca" type="search" inputmode="numeric" placeholder="Procurar nº (cartão, cotação, O.S. ou nota)" value="${E(vBusca)}" style="border:1px solid var(--fx-bd,#e2e8f0);background:var(--fx-s1,#fff);color:var(--fx-tx,#1a2332);border-radius:8px;padding:7px 10px;font-size:12px;min-width:290px;max-width:100%">
      <select id="ft-vcam"><option value="">Todos os caminhos</option>${Object.entries(CAM).map(([k, n]) => `<option value="${k}" ${k === vCam ? "selected" : ""}>${n}</option>`).join("")}</select>
      <span style="font-size:12px"><b>${num(L.length)}</b> vendas · <b>${num(cli)}</b> clientes · <b>${brl(tot)}</b></span></div>`;
    if (!L.length) return h + `<div style="color:var(--fx-tx3,#7a8ba0)">Nenhuma venda com esse filtro.</div>`;
    const ls = a => (a || []).map(E).join(", ");
    h += `<div class="ft-tw"><table><tr><th style="text-align:left">Cartão do Kommo</th><th>Entrou</th><th style="text-align:left">Loja do cartão</th><th>Cotação</th><th>O.S.</th><th>Nota</th><th style="text-align:left">Loja que vendeu</th><th>Data da venda</th><th>Valor</th><th style="text-align:left">Como achou</th></tr>` +
      L.slice().sort((a, c) => (c.dia || "").localeCompare(a.dia || "") || c.lead_id - a.lead_id).slice(0, vMais).map(v => {
        const como = (v.caminhos || []).map(k => CAM[k] || E(k)).join(" + ")
          + (v.regra === "operador" ? `<br><small>depois dos 60 dias: operador do televendas na O.S.</small>` : v.operador ? `<br><small>📞 operador do televendas na O.S.</small>` : "")
          + (v.recebeu_preco || !v.lead_id ? "" : `<br><small>⚠️ não aparece que recebeu o preço</small>`);
        return `<tr><td style="text-align:left">${v.lead_id ? `<a href="${KOMMO}${encodeURIComponent(v.lead_id)}" target="_blank" rel="noopener">#${E(v.lead_id)}</a>` : `<small>sem cartão</small>`}</td><td>${fmtD(v.entrou)}</td><td style="text-align:left">${E(v.loja_kommo)}</td>
          <td>${ls(v.cotacoes)}</td><td>${ls(v.os)}</td><td>${v.situacao === "os_aberta" ? "<small>O.S. aberta, sem nota</small>" : ls(v.notas)}</td><td style="text-align:left">${ls(v.lojas)}</td>
          <td>${fmtD(v.dia)}</td><td>${brl(v.valor)}</td><td style="text-align:left;font-size:11.5px">${como}</td></tr>`; }).join("") + `</table></div>`;
    if (L.length > vMais) h += `<button id="ft-vmais" type="button" class="ft-botao on" style="margin-top:8px">Mostrar mais (${num(L.length - vMais)} restantes)</button>`;
    h += `<div style="font-size:11px;color:var(--fx-tx3,#7a8ba0);margin-top:6px">Cotação em branco = o cliente não tem cotação do televendas com esse telefone. Nota em branco com loja = a venda veio da O.S. na API e o nº da nota não veio junto (confira pela O.S.). Duas notas ou O.S. no mesmo dia = a mesma compra achada no BI e na API (vale o maior valor).</div>`;
    return h;
  }

  function ligarVendas(box) {
    const d = box.querySelector("#ft-vendas"); if (!d) return;
    const corpo = () => { const c = box.querySelector("#ft-vendas-corpo"); if (c) { c.innerHTML = listaVendas(); ligarFiltros(); } };
    const ligarFiltros = () => {
      const i = box.querySelector("#ft-vbusca");
      if (i) i.oninput = () => { vBusca = i.value; vMais = 100; const pos = i.selectionStart; corpo(); const n = box.querySelector("#ft-vbusca"); if (n) { n.focus(); n.setSelectionRange(pos, pos); } };
      const c = box.querySelector("#ft-vcam"); if (c) c.onchange = () => { vCam = c.value; vMais = 100; corpo(); };
      const m = box.querySelector("#ft-vmais"); if (m) m.onclick = () => { vMais += 200; corpo(); };
    };
    d.ontoggle = async () => {
      vAberta = d.open;
      if (!d.open) return;
      if (V === null) {
        corpo();
        try {
          const out = [];
          for (let ini = 0; ini < 100000; ini += 1000) {
            const r = await lerTV(`${SB_URL}/rest/v1/mercado_vendas?select=lead_id,entrou,loja_kommo,dia,valor,caminhos,cotacoes,os,notas,lojas,situacao,regra,operador,recebeu_preco&order=id&offset=${ini}&limit=1000`);
            if (!r.ok) throw new Error(r.status === 404 ? "A lista ainda não existe: falta rodar o passo 50 no Supabase." : "erro " + r.status);
            const p = await r.json(); out.push(...p);
            if (p.length < 1000) break;
          }
          V = out;
          if (!V.length) V = {erro: "A lista ainda está vazia (ou o seu login não é de admin). O robô preenche na próxima rodada, à meia-noite."};
        } catch (e) { V = {erro: "Não consegui carregar a lista: " + e.message}; }
      }
      corpo();
    };
    ligarFiltros();
  }

  function desenhar() {
    const box = document.getElementById("funil-tv"); if (!box) return;
    // Períodos: os que o robô gravou (o ano passado só aparece quando a carga do histórico chegar lá)
    const NOMES_P = {mes: "Este mês", "30d": "Últimos 30 dias", "90d": "Últimos 90 dias", ano: "Este ano", tudo: "Desde o início"};
    const ps = ["mes", "30d", "90d", "ano", ...Object.keys(R).filter(k => /^\d{4}$/.test(k)).sort(), "tudo"].filter(k => R[k]);
    box.querySelector("#ft-periodos").innerHTML = ps.map(k => `<button data-p="${k}" class="${k === periodo ? "on" : ""}" style="margin-right:6px">${NOMES_P[k] || k}</button>`).join("");
    box.querySelectorAll("[data-p]").forEach(b => b.onclick = () => { periodo = b.dataset.p; desenhar(); });
    const r = R[periodo];
    if (!r) { box.querySelector(".ft-corpo").innerHTML = `<div class="ft-sec">Ainda não há dados do funil. O robô roda às 6h30, 12h30 e 18h30.</div>`; return; }
    const ops = r.operadoras || {}, opList = Object.keys(ops).filter(n => n !== "(sem operadora)" && n !== "Fox Pneus");
    const sel = operadora && ops[operadora] ? ops[operadora] : null;
    const f = sel ? {etapas: {entrou: sel.clientes, cotou: sel.cotou, agendou: sel.agendou, comprou: sel.comprou}, passos: sel.passos, geral: sel.conversao,
      gargalo: (() => { const v = sel.passos.filter(p => p.taxa != null); return v.length ? (m => m.de + "→" + m.para)(v.reduce((a, b) => a.taxa <= b.taxa ? a : b)) : null; })()} : r.funil;
    const t = r.tempos, v = r.velocidade, prev = r.previsao || {};
    let h = "";
    if (r.carga_desde && r.carga_desde > "2025-01-01") h += `<div class="ft-alerta" style="background:#eef6ff;border-color:#bfdbfe;color:#1e3a8a">📚 Histórico carregado desde ${fmtD(r.carga_desde)}/${r.carga_desde.slice(0, 4)}. O robô volta 2 meses por rodada até janeiro de 2025 (alguns dias).</div>`;
    if ((r.alertas || []).length) h += `<div class="ft-alerta">🔔 <b>Alertas</b><br>· ${r.alertas.map(E).join("<br>· ")}</div>`;
    h += `<div class="ft-grid">
      <div class="ft-k"><span>Entraram</span><b>${num(f.etapas.entrou)}</b><small title="No Kommo: Funil Principal, campo 1 - Contato Inicial = Sim, sem disparos. Fora da conta: não eram oportunidade (outros produtos, chamou errado, curtidas, RH, cidade sem loja).">${r.total_leads != null ? `no Kommo ${num(r.kommo ? r.kommo.contato : r.total_leads)} (Contato Inicial) · ${num(Object.values(r.fora_da_conta || {}).reduce((a, b) => a + b, 0))} fora da conta` : "Funil Principal, sem disparos"}</small></div>
      <div class="ft-k"><span>Cotaram</span><b>${num(f.etapas.cotou)}</b><small>${pct(f.etapas.entrou ? f.etapas.cotou / f.etapas.entrou : null)}</small></div>
      <div class="ft-k"><span>Agendaram</span><b>${num(f.etapas.agendou)}</b><small>${pct(f.etapas.entrou ? f.etapas.agendou / f.etapas.entrou : null)}</small></div>
      <div class="ft-k"><span>Compraram</span><b>${num(f.etapas.comprou)}</b><small>conversão ${pct(f.geral, 1)}</small></div>
      <div class="ft-k"><span>Velocidade</span><b>${v.por_dia != null ? brl(v.por_dia) : ""}</b><small>por dia no funil</small></div>
      <div class="ft-k"><span>Previsão do mês</span><b>${brl(prev.previsao)}</b><small>${brl(prev.minimo)} a ${brl(prev.maximo)}</small></div></div>`;
    // Pelo Kommo (Trackeamento): os mesmos números dos filtros do Kommo (campos = Sim agora), pedido do TI 28/11/2026
    const K = r.kommo;
    if (K && !sel) {
      const pc = (a, b) => b ? ` <i style="color:#64748b;font-style:normal">(${pct(a / b)})</i>` : "";
      const lin = (n, v, sub) => `<tr><td style="text-align:left">${n}</td><td><b>${num(v)}</b></td><td style="text-align:left;color:#64748b">${sub || ""}</td></tr>`;
      // Os 7 campos do Trackeamento com o significado do TI (05/12/2026). Cotação = 2 OU 3 (a IA fez o orçamento = fez cotação; sem contar 2x).
      const cotou23 = (K.cotou || 0) + (K.so_cotacao_ia || 0);
      const lin7 = (n, sig, v, det) => `<tr><td style="text-align:left;white-space:nowrap"><b>${n}</b></td><td style="text-align:left;color:#64748b">${sig}</td><td><b>${num(v)}</b></td><td>${n.startsWith("1 ") ? "" : pc(v, K.contato).replace(/[()]/g, "")}</td><td style="text-align:left;color:#64748b">${det || ""}</td></tr>`;
      h += sec("📋 Trackeamento do Kommo · campos 1 a 7", "Cartões criados no período (Funil Principal, sem disparos) com o campo marcado. O % é sobre quem chamou (1 · Contato Inicial).",
        `<div class="ft-tw"><table><tr><th style="text-align:left">Campo</th><th style="text-align:left">O que quer dizer</th><th>Clientes</th><th>% de quem chamou</th><th style="text-align:left">Detalhe</th></tr>` +
        lin7("1 · Contato Inicial", "Cliente que chamou: entrou no Kommo", K.contato, `${num(K.sem_contato)} cartões sem o Contato Inicial`) +
        lin7("2 + 3 · Fez cotação", "Cliente que fez orçamento, pela equipe (2) ou pela IA (3). Os dois são cotação: soma sem contar o mesmo cliente 2 vezes", cotou23,
             `só 2 (equipe) ${num(K.cotou_sem_ia)} · só 3 (IA) ${num(K.so_cotacao_ia)} · os dois ${num(K.cotou_ia_e_2)}`) +
        lin7("4 · Negociação realizada", "Cliente que em algum momento negociou", K.negociou, "") +
        lin7("5 · Recuperação Inicial", "Cliente que retornou de algum disparo", K.recuperacao, `${num(K.recuperacao_comprou)} compraram depois`) +
        lin7("6 · Agendamento IA", "A IA atendeu e agendou, porque o cliente disse que iria à loja", K.ag_ia, `só a IA ${num(K.ag_so_ia)} · confirmado pela equipe ${num(K.ag_ia_e_equipe)}`) +
        lin7("7 · Agendamento", "Cliente que fez agendamento", K.ag_equipe, `só a equipe ${num(K.ag_so_equipe)} · agendou de algum jeito (6 ou 7): ${num(K.agendou)}`) +
        lin7("🟢 VENDA GANHA", "Cartão na etapa VENDA GANHA", K.venda_ganha, `com nota ou O.S. no Movere: ${num(K.comprou_real)} compraram`) +
        `</table></div>`);
      h += sec("📋 Pelo Kommo (Trackeamento)", "Como os filtros do Kommo: campos do cartão marcados como Sim agora, nos cartões criados no período (Funil Principal, sem disparos). Bate com o que a equipe vê no Kommo.",
        `<div class="ft-tw"><table><tr><th style="text-align:left">No Kommo</th><th>Cartões</th><th style="text-align:left">Detalhe</th></tr>` +
        lin("Entrou no Kommo de alguma forma", K.alguma_forma, "todos os cartões criados") +
        lin("1 · Entrou (Contato Inicial)", K.contato, `${num(K.sem_contato)} adicionados sem Contato Inicial`) +
        lin("2 · Fez cotação", K.cotou, `${pc(K.cotou, K.contato).trim()} dos que entraram · cotou sem Contato Inicial: ${num(K.cotou_sem_contato)}`) +
        lin("&nbsp;&nbsp;3 · Cotação criada pela IA", K.cotou_ia, `orçamento que a IA fez${pc(K.cotou_ia, K.cotou)}${K.so_cotacao_ia ? ` · ${num(K.so_cotacao_ia)} sem o "Fez cotação"` : ""}`) +
        lin("&nbsp;&nbsp;Cotou sem passar pela IA", K.cotou_sem_ia, "a equipe fez o orçamento (Fez cotação sem o campo da IA)") +
        lin("4 · Negociou", K.negociou, "") +
        lin("6/7 · Agendou (IA ou equipe)", K.agendou, `só IA ${num(K.ag_so_ia)} · IA confirmado pela equipe ${num(K.ag_ia_e_equipe)} · só equipe ${num(K.ag_so_equipe)}`) +
        lin("&nbsp;&nbsp;Agendamento IA (campo 6)", K.ag_ia, "") +
        lin("&nbsp;&nbsp;Agendamento (campo 7)", K.ag_equipe, "") +
        lin("&nbsp;&nbsp;IA + Agendamento (os dois)", K.ag_ia_e_equipe, `VENDA GANHA ${num(K.ag_conf_ganha)} · venda perdida ${num(K.ag_conf_perdida)} · comprou no Movere ${num(K.ag_conf_comprou_real)}`) +
        lin("Contato Inicial + Fez cotação + Agendamento IA", K.caminho_cot_agia, `VENDA GANHA ${num(K.caminho_cot_agia_ganha)} · venda perdida ${num(K.caminho_cot_agia_perdida)}`) +
                lin("🟢 VENDA GANHA (etapa)", K.venda_ganha, `com o Movere (nota ou O.S.): ${num(K.comprou_real)} compraram`) +
        lin("🔴 venda perdida (etapa)", K.venda_perdida, "") +
        lin("5 · Recuperação Inicial", K.recuperacao, `cliente que retornou de algum disparo · ${num(K.recuperacao_comprou)} compraram depois`) +
        `</table></div>`);
      const D = K.disparo;
      if (D && D.recebeu && D.recebeu.n) {
        const tx = (a, b) => b ? pct(a / b, 1) : "";
        const lin2 = (nome, x) => `<tr><td style="text-align:left">${E(nome)}</td><td><b>${num(x.n)}</b></td><td>${num(x.cotou)}</td><td>${num(x.agendou)} <i style="color:#64748b;font-style:normal">${tx(x.agendou, x.n)}</i></td><td>${num(x.ganha)}</td><td>${num(x.comprou_real)} <i style="color:#64748b;font-style:normal">${tx(x.comprou_real, x.n)}</i></td></tr>`;
        const cab = `<tr><th style="text-align:left"></th><th>Clientes</th><th>Fez cotação</th><th>Agendou</th><th>VENDA GANHA</th><th>Comprou (Movere)</th></tr>`;
        h += sec("🌙 Disparo noturno (19h30)", "Quem passou pela etapa Disparo Noturno (campo 5) comparado com quem não passou, e o que cada um respondeu (grupo Disparos do Kommo: campos Respondeu e Disparo).",
          `<div class="ft-tw"><table>${cab}${lin2("Recebeu a mensagem", D.recebeu)}${lin2("Não recebeu (com Contato Inicial)", D.nao_recebeu)}</table></div>` +
          `<h4 style="margin:12px 0 6px">Respondeu?</h4><div class="ft-tw"><table>${cab}${Object.entries(D.respondeu || {}).sort((a, b) => b[1].n - a[1].n).map(([k, x]) => lin2(k, x)).join("")}</table></div>` +
          `<h4 style="margin:12px 0 6px">O que respondeu (campo Disparo)</h4><div class="ft-tw"><table>${cab}${Object.entries(D.resposta || {}).sort((a, b) => b[1].n - a[1].n).map(([k, x]) => lin2(k, x)).join("")}</table></div>`);
      }
    }
    h += `<div class="ft-2">` + sec("1. Funil de vendas" + (sel ? " · " + E(operadora) : ""), "Quem comprou conta como tendo passado pelas etapas anteriores. Em vermelho, o gargalo (a passagem com a menor conversão).", barrasFunil(f))
      + sec("Por que perdemos", "Motivo da venda perdida (Kommo). Fora da conta (não eram oportunidade): " + Object.entries(r.fora_da_conta || {}).map(([k, n]) => E(k) + " " + num(n)).join(" · "),
        (() => {
          const tab = (o, tit) => `<div class="ft-tw"><table><tr><th style="text-align:left">${tit}</th><th>Clientes</th></tr>${Object.entries(o || {}).slice(0, 12).map(([k, n]) => `<tr><td style="text-align:left">${E(k)}</td><td>${num(n)}</td></tr>`).join("")}</table></div>`;
          const tE = Object.values(r.motivos_equipe || {}).reduce((a, b) => a + b, 0), tA = Object.values(r.motivos_auto || {}).reduce((a, b) => a + b, 0);
          return (tE || tA) ? tab(r.motivos_equipe, `👤 Perdida pela equipe (motivo da etapa) · ${num(tE)}`) + `<div style="height:10px"></div>` + tab(r.motivos_auto, `🤖 Perdida automática (campo Motivo de perda) · ${num(tA)}`)
                            : tab(r.motivos_perda, "Motivo");
        })()) + `</div>`;
    // Ranking justo + diagnóstico
    h += sec("2. Desempenho das operadoras (ranking justo)", "z-score da conversão em relação à equipe e intervalo de confiança de 95% (Wilson). Com menos de 30 clientes ou quando o intervalo cruza a média da equipe (" + pct(r.media_equipe, 1) + "), a diferença pode ser sorte: fica \"inconclusivo\".",
      `<div class="ft-tw"><table><tr><th>Operadora</th><th>Clientes</th><th>Cotou</th><th>Agendou</th><th>Comprou</th><th>Conversão (IC 95%)</th><th>Entrou→Cotou</th><th>Cotou→Agendou</th><th>Agendou→Comprou</th><th>Receita</th><th>Ticket</th><th>Tempo mediano</th><th>z</th><th>Situação</th><th>Onde mais perde</th></tr>` +
      opList.sort((a, b) => (ops[b].conversao || 0) - (ops[a].conversao || 0)).map(n => { const x = ops[n], c = CLASSE[x.classe] || ["", "#999"];
        return `<tr><td style="text-align:left;font-weight:700">${E(n)}</td><td>${num(x.clientes)}</td><td>${num(x.cotou)}</td><td>${num(x.agendou)}</td><td>${num(x.comprou)}</td>
        <td><b>${pct(x.conversao, 1)}</b> <small style="color:#64748b">(${pct(x.ic_inf, 1)} a ${pct(x.ic_sup, 1)})</small></td>
        ${x.passos.map(p => `<td>${pct(p.taxa)}</td>`).join("")}<td>${brl(x.receita)}</td><td>${brl(x.ticket)}</td><td>${dia(x.tempo_mediano)}</td><td>${x.z.toFixed(2).replace(".", ",")}</td>
        <td><span class="ft-tag" style="background:${c[1]}">${c[0]}</span></td><td>${x.pior_etapa ? x.pior_etapa.replace("→", " → ") + ` (${pct(x.pior_dif)})` : ""}</td></tr>`; }).join("") + `</table></div>`);
    // Tempo
    // Português simples (TI, 30/11/2026): sem "mediana/Q1/P90/outliers" na tela; 0 dia = "mesmo dia"
    const dd = v => v == null ? "" : Math.round(v * 10) / 10 === 0 ? "mesmo dia" : Number(v).toLocaleString("pt-BR", {maximumFractionDigits: 1}) + (Number(v) <= 1 ? " dia" : " dias");
    const faixaD = (a, b) => a == null ? "" : Math.round(a) === Math.round(b) ? dd(a) : (Math.round(a * 10) / 10 === 0 ? "mesmo dia" : dd(a)) + " a " + dd(b);
    const linT = (n, k) => { const x = t[k] || {}; return `<tr><td style="text-align:left">${n}</td><td><b>${dd(x.mediana)}</b></td><td>${dd(x.media)}</td><td>${x.n ? faixaD(x.q1, x.q3) : ""}</td><td>${dd(x.p90)}</td><td>${num(x.outliers)}</td><td>${num(x.n)}</td></tr>`; };
    h += sec("3. Tempo de compra", "Quanto tempo o cliente leva em cada passo. Olhe a coluna <b>Normal</b>: metade dos clientes faz o passo em até esse tempo. A <b>média</b> fica maior porque alguns poucos clientes demoram muito e puxam a conta para cima. \"Mesmo dia\" = no dia em que entrou.",
      `<div class="ft-tw"><table><tr><th>Etapa</th><th title="Metade dos clientes faz o passo em até esse tempo (mediana)">Normal<br><small>metade em até</small></th><th>Média</th><th title="A metade do meio dos clientes (Q1 a Q3)">A maioria<br><small>leva entre</small></th><th title="P90">9 em cada 10<br><small>em até</small></th><th title="Muito acima do normal (outliers)">Demoraram<br><small>muito mais</small></th><th>Clientes</th></tr>${linT("Entrada → cotação", "entrada_cotacao")}${linT("Cotação → agendamento", "cotacao_agendamento")}${linT("Agendamento → compra", "agendamento_compra")}${linT("<b>Entrada → compra</b>", "entrada_compra")}</table></div>
      <div class="ft-2" style="margin-top:12px"><div>${histograma(t.histograma || [])}</div><div>${boxplot(ops)}</div></div>`
      + ((t.outliers || []).length ? `<div class="ex" style="margin-top:6px">Clientes que demoraram muito mais que o normal para comprar (clique para abrir no Kommo): ${t.outliers.slice(0, 20).map(id => `<a href="${KOMMO}${id}" target="_blank" rel="noopener">#${id}</a>`).join(" ")}</div>` : ""));
    // Velocidade
    h += sec("4. Velocidade do pipeline", "velocidade = oportunidades abertas × conversão × ticket médio ÷ ciclo (dias). Em vermelho, a alavanca que está abaixo da equipe.",
      `<div class="ft-tw"><table><tr><th>Quem</th><th>Oportunidades</th><th>Conversão</th><th>Ticket</th><th>Ciclo</th><th>R$ por dia</th></tr>
      <tr style="font-weight:700"><td style="text-align:left">Equipe</td><td>${num(v.oportunidades)}</td><td>${pct(v.conversao, 1)}</td><td>${brl(v.ticket)}</td><td>${dia(v.ciclo_dias)}</td><td>${brl(v.por_dia)}</td></tr>` +
      opList.map(n => { const x = ops[n], m = (a, b, inv) => (a != null && b != null && (inv ? a > b : a < b)) ? ' style="color:#CC1F1F;font-weight:700"' : "";
        return `<tr><td style="text-align:left">${E(n)}</td><td${m(x.abertos, v.oportunidades / Math.max(1, opList.length))}>${num(x.abertos)}</td><td${m(x.conversao, v.conversao)}>${pct(x.conversao, 1)}</td><td${m(x.ticket, v.ticket)}>${brl(x.ticket)}</td><td${m(x.tempo_mediano, v.ciclo_dias, true)}>${dia(x.tempo_mediano)}</td><td>${brl(x.velocidade)}</td></tr>`; }).join("") + `</table></div>`);
    // Aging + lead scoring
    const ab = ABERTOS.filter(a => (!operadora || a.operadora === operadora) && (!soAtrasados || a.atrasado)).sort((a, b) => (b.chance || 0) - (a.chance || 0));
    h += sec("5. Oportunidades paradas (follow-up do dia)", `Em vermelho, paradas há mais tempo que o percentil 75 da etapa (${Object.entries(r.p75_etapa || {}).map(([e, d]) => NOME_ETAPA[e] + " " + dia(d)).join(" · ")}). Ordenadas pela chance de compra (lead scoring): comece pelas mais quentes. O nº abre o cartão no Kommo.`,
      `<div class="ft-bar"><button id="ft-atr" class="${soAtrasados ? "on" : ""}">Só as paradas (${num(ABERTOS.filter(a => a.atrasado && (!operadora || a.operadora === operadora)).length)})</button><button id="ft-tod" class="${!soAtrasados ? "on" : ""}">Todas em aberto</button></div>
      <div class="ft-tw" style="max-height:420px;overflow:auto"><table><tr><th>Lead</th><th>Operadora</th><th>Etapa</th><th>Desde</th><th>Dias parado</th><th>Valor da cotação</th><th>Chance de compra</th><th>Origem</th></tr>` +
      ab.slice(0, 300).map(a => `<tr class="${a.atrasado ? "ft-bad" : ""}"><td><a href="${KOMMO}${a.lead_id}" target="_blank" rel="noopener">#${a.lead_id}</a></td><td>${E(a.operadora)}</td><td>${NOME_ETAPA[a.etapa] || E(a.etapa)}</td><td>${fmtD(a.desde)}</td><td><b>${num(a.dias_parado)}</b></td><td>${brl(a.valor_cotacao)}</td><td>${a.chance != null ? (a.chance >= .3 ? "🔥 " : "") + pct(a.chance) : ""}</td><td>${E(a.origem)}</td></tr>`).join("") + `</table></div>`);
    // Coortes + sobrevivência
    h += `<div class="ft-2">` + sec("6. Coortes por mês de entrada", "Compara os clientes pelo mês em que ENTRARAM. \"Em 30 dias\" só conta quem já teve 30 dias (comparação justa).",
      `<div class="ft-tw"><table><tr><th>Mês</th><th>Entraram</th><th>Cotaram</th><th>Agendaram</th><th>Compraram</th><th>Conversão até hoje</th><th>Compraram em 30 dias</th></tr>` +
      (r.coortes || []).map(c => `<tr><td>${c.mes.slice(5, 7)}/${c.mes.slice(0, 4)}</td><td>${num(c.entrou)}</td><td>${num(c.cotou)}</td><td>${num(c.agendou)}</td><td>${num(c.comprou)}</td><td>${pct(c.conversao, 1)}</td><td>${c.conv_30d != null ? pct(c.conv_30d, 1) : "ainda sem 30 dias"}</td></tr>`).join("") + `</table></div>`)
      + sec("7. Quantos compram com o passar dos dias", "De cada <b>100 clientes</b> que entram, quantos já compraram depois de tantos dias. A conta também usa quem entrou há pouco e ainda pode comprar (não trata como perdido), por isso é mais justa que só contar as compras.",
        curvaCompra(r.sobrevivencia.curva || [], r.sobrevivencia.chance || {})) + `</div>`;
    // Controle semanal + modelo
    const s = r.semanal || {};
    h += `<div class="ft-2">` + sec("8. Conversão semana a semana", s.media != null ? `Cada ponto é uma <b>semana</b>: de cada 100 clientes que entraram naquela semana, quantos compraram em até 14 dias. A <b>faixa verde</b> é o normal da equipe (${pct(s.lim_inf, 1)} a ${pct(s.lim_sup, 1)}): subir e descer dentro dela é variação comum. <b>Ponto vermelho</b> = fora da faixa: algo mudou de verdade naquela semana, para melhor ou para pior, e vale investigar.` : "Ainda são poucas semanas para comparar.",
      controleSemanal(s))
      + sec("9. Lead scoring (chance de compra)", r.modelo ? `Modelo treinado com ${num(r.modelo.n_treino)} clientes que já tiveram 30 dias (${pct(r.modelo.base, 1)} compraram). Validação nos 20% mais recentes: AUC ${r.modelo.auc != null ? r.modelo.auc.toFixed(2).replace(".", ",") : ""} (0,5 = chute · 1 = perfeito).` : "Ainda sem dados suficientes para o modelo.",
        r.modelo ? `<div class="ft-tw"><table><tr><th>O que mais pesa</th><th>Efeito</th></tr>${r.modelo.fatores.map(([n, w]) => `<tr><td style="text-align:left">${E(n)}</td><td style="color:${w >= 0 ? "#16a34a" : "#CC1F1F"};font-weight:700">${w >= 0 ? "aumenta" : "diminui"} a chance</td></tr>`).join("")}</table></div>` : "") + `</div>`;
    // Origem
    // Cotaram e agendaram por origem (TI, 30/11/2026); o % embaixo de cada número é sobre os que entraram
    const cel2 = (v, base) => v == null ? `<td></td>` : `<td>${num(v)}<br><small style="color:#64748b">${pct(base ? v / base : null, 1)}</small></td>`;
    h += sec("10. Origem dos clientes", "De onde vieram os clientes (utm do Kommo) e até onde cada origem chega: entraram → cotaram → agendaram → compraram. O % embaixo de cada número é sobre os que entraram.", `<div class="ft-tw"><table><tr><th>Origem</th><th>Entraram</th><th>Cotaram</th><th>Agendaram</th><th>Compraram</th><th>Conversão<br><small>entrou → comprou</small></th><th>Cotou → comprou</th></tr>` +
      Object.entries(r.origens || {}).sort((a, b) => b[1].entrou - a[1].entrou).slice(0, 10).map(([o, x]) => `<tr><td style="text-align:left">${E(o)}</td><td>${num(x.entrou)}</td>${cel2(x.cotou, x.entrou)}${cel2(x.agendou, x.entrou)}<td>${num(x.comprou)}</td><td><b>${pct(x.entrou ? x.comprou / x.entrou : null, 1)}</b></td><td>${x.cotou ? pct(x.comprou / x.cotou, 1) : ""}</td></tr>`).join("") + `</table></div>`);
    // De onde veio cada compra (qualidade dos dados)
    const FONTES = {os: "🧾 Cotação virou O.S. (Movere)", movere: "📄 Nota no Movere pelo telefone", venda_ganha: "✅ Coluna VENDA GANHA do Kommo", "1a_venda": "📝 Campo 1ª Venda do Kommo", sem_fonte: "Sem a informação (antes desta melhoria)"};
    const fc = Object.entries(r.fontes_compra || {}), tf = fc.reduce((a, [, n]) => a + n, 0);
    if (tf) h += sec("11. De onde veio cada compra", "Como o sistema soube que o cliente comprou. Quanto mais vier do Movere (O.S. ou nota), mais confiável o número.",
      `<div class="ft-tw"><table><tr><th>Fonte</th><th>Compras</th><th>%</th></tr>` + fc.sort((a, b) => b[1] - a[1]).map(([k, n]) => `<tr><td style="text-align:left">${E(FONTES[k] || k)}</td><td>${num(n)}</td><td>${pct(n / tf, 1)}</td></tr>`).join("") + `</table></div>`);
    h += mercado();
    h += sec("📋 Leitura estruturada", "Texto automático com os números do período.", `<div class="ft-leitura">${leitura(r, ops)}</div>`);
    box.querySelector(".ft-corpo").innerHTML = h;
    const a1 = document.getElementById("ft-atr"), a2 = document.getElementById("ft-tod");
    if (a1) a1.onclick = () => { soAtrasados = true; desenhar(); };
    if (a2) a2.onclick = () => { soAtrasados = false; desenhar(); };
    box.querySelectorAll("[data-mp]").forEach(b => b.onclick = () => { mPer = b.dataset.mp; desenhar(); });
    const ml = box.querySelector("#ft-mloja"); if (ml) ml.onchange = e => { mLoja = e.target.value; desenhar(); };
    ligarVendas(box);
    ligarCartoes(box);
    box.querySelectorAll("[data-ml]").forEach(a => a.onclick = ev => { ev.preventDefault(); mLoja = a.dataset.ml; desenhar(); ml && ml.scrollIntoView({behavior: "smooth", block: "center"}); });
    box.querySelector(".ft-hora").textContent = r && R._em ? "Atualizado " + R._em : "";
    const so = box.querySelector("#ft-op");
    so.innerHTML = `<option value="">Equipe toda</option>` + opList.map(n => `<option ${n === operadora ? "selected" : ""}>${E(n)}</option>`).join("");
    window.FE_FUNIL = {r, ops, abertos: ABERTOS, periodo};      // para a Fernanda responder perguntas sobre o funil
  }

  async function carregar() {
    const box = document.getElementById("funil-tv");
    box.querySelector(".ft-corpo").innerHTML = `<div class="ft-sec">Carregando o funil…</div>`;
    try {
      const [a, b, m] = await Promise.all([lerTV(`${SB_URL}/rest/v1/funil_resumo?select=periodo,dados,atualizado_em`),
                                       lerTV(`${SB_URL}/rest/v1/funil_abertos?select=*&limit=5000`),
                                       lerTV(`${SB_URL}/rest/v1/mercado_resumo?select=periodo,dados,atualizado_em`).catch(() => null)]);
      M = {}; M_EM = "";
      if (m && m.ok) (await m.json()).forEach(x => { M[x.periodo] = x.dados; M_EM = new Date(x.atualizado_em).toLocaleString("pt-BR", {timeZone: "America/Porto_Velho", weekday: "long", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}); });
      if (!a.ok) throw new Error(a.status === 404 ? "falta rodar o passo 33 no Supabase" : "erro " + a.status);
      const rows = await a.json();
      R = {}; rows.forEach(x => { R[x.periodo] = x.dados; R._em = new Date(x.atualizado_em).toLocaleString("pt-BR", {timeZone: "America/Porto_Velho", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}); });
      ABERTOS = b.ok ? await b.json() : [];
      if (!rows.length) { box.querySelector(".ft-corpo").innerHTML = `<div class="ft-sec">Ainda não há dados do funil (ou o seu login não tem acesso). O robô roda às 6h30, 12h30 e 18h30.</div>`; return; }
      desenhar();
    } catch (e) { box.querySelector(".ft-corpo").innerHTML = `<div class="ft-sec">Não consegui carregar o funil: ${E(e.message)}</div>`; }
  }

  function montar() {
    if (document.getElementById("funil-tv")) return;
    const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
    const box = document.createElement("div"); box.id = "funil-tv"; box.hidden = true;   // abre pelo botão "📈 Estatísticas"
    box.innerHTML = `<h2>📈 Funil do televendas</h2><div class="sub">Kommo (entrada, cotação, agendamento, venda ganha/perdida) + Movere (cotação e nota fiscal pelo telefone) · <span class="ft-hora"></span></div>
      <div class="ft-bar"><span id="ft-periodos"></span><select id="ft-op"><option value="">Equipe toda</option></select></div><div class="ft-corpo"></div>`;
    (document.getElementById("tabela-wrap") || document.body).insertAdjacentElement("afterend", box);
    box.querySelector("#ft-op").onchange = e => { operadora = e.target.value; desenhar(); };
    // Botão "📈 Estatísticas" no topo, ao lado do filtro de data (pedido do TI, 27/11/2026): abre e fecha o painel
    // Fora da página própria o botão é um LINK (TI, 22/12/2026: o window.open não abria nada no navegador do TI; link com
    // target=_blank o navegador nunca bloqueia)
    const PAINEL = new URLSearchParams(location.search).get("painel");
    const bot = document.createElement(PAINEL === "estatisticas" ? "button" : "a");
    bot.className = "ft-botao"; bot.id = "ft-abrir"; bot.textContent = "📈 Estatísticas ↗";
    if (PAINEL === "estatisticas") bot.type = "button"; else { bot.href = location.pathname + "?painel=estatisticas"; bot.target = "_blank"; }
    bot.title = "Funil do televendas: entrou → cotou → agendou → comprou, tempos, ranking, previsão";
    // Fica EMBAIXO do filtro de data (que continua no mesmo lugar) e só aparece para o admin (TI, 27/11/2026)
    const lugar = document.querySelector(".filtro-data-wrap");
    if (lugar) {
      const col = document.createElement("div");
      col.style.cssText = "display:flex;flex-direction:column;align-items:flex-end;gap:8px";
      lugar.parentNode.insertBefore(col, lugar);
      col.appendChild(lugar); col.appendChild(bot);
    } else box.insertAdjacentElement("beforebegin", bot);
    bot.hidden = true;
    const conferirAdmin = () => { const adm = typeof isAdmin === "function" && isAdmin(); bot.hidden = !adm; if (!adm) box.hidden = true; return adm; };
    // o login do FOXNET é conferido alguns segundos depois de abrir a página: confere de novo por 20 s
    let tentativas = 0;
    const t = setInterval(() => { if (conferirAdmin() || ++tentativas > 20) clearInterval(t); }, 1000);
    conferirAdmin();
    let carregado = false;
    // Página própria (TI, 22/12/2026): o botão abre as Estatísticas numa ABA NOVA (televendas.html?painel=estatisticas), com link próprio.
    // Nessa página o painel abre sozinho e o resto do Televendas fica escondido (classe so-painel, ver painel-tv.js).
    const abrirAqui = () => {
      if (!conferirAdmin()) return false;
      const vai = () => { box.hidden = false; bot.classList.add("on"); if (!carregado) { carregado = true; carregar(); } };
      if (!isAutenticado()) exigirAcesso(vai); else vai();
      return true;
    };
    if (PAINEL === "estatisticas") {
      let n = 0; const esp = setInterval(() => { if (abrirAqui() || ++n > 20) clearInterval(esp); }, 1000);
    }
    bot.onclick = () => {
      if (PAINEL !== "estatisticas") return;   // é um link: o navegador abre a aba nova
      const abrir = box.hidden;
      if (!conferirAdmin()) return;
      if (abrir && !isAutenticado()) { exigirAcesso(() => { box.hidden = false; bot.classList.add("on"); bot.textContent = "✕ Fechar estatísticas"; carregado = true; carregar(); box.scrollIntoView({behavior: "smooth"}); }); return; }
      box.hidden = !abrir;
      bot.classList.toggle("on", abrir);
      bot.textContent = abrir ? "✕ Fechar estatísticas" : "📈 Estatísticas";
      if (abrir) { if (!carregado) { carregado = true; carregar(); } box.scrollIntoView({behavior: "smooth"}); }
    };
  }
  // espera o login do FOXNET ser conferido (entrarTV) antes de decidir
  function iniciar() { montar(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
  window.FunilTV = {carregar, desenhar};
})();
