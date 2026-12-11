/* ════════════════════════════════════════════════════════════════════════
   FERNANDA · Cotação rápida (/cotacao)  · carregada pelo fernanda-ajuda.js só nessa tela

   Pedido do TI (11/12/2026): a Fernanda monta a cotação pelos prints.
   1. Print do cliente (ex.: cartão do Kommo): nome em cima e o telefone (do DDD em diante,
      sem o +55) → preenche a janela "Nova cotação".
   2. Print do produto (ex.: mensagem da IA no Kommo "235/60R16 LISO MISTO H/T DESTINATION LE2
      100V - FIRESTONE → de R$ 1.200,00 por R$ 1.062,00"): acha o pneu na busca de itens, coloca
      na cotação e ajusta o %Desc. para o preço bater com o do print. Cada print = um item
      (manda 3 prints, entram 3 itens).
   Forma de pagamento e parcelas continuam com a pessoa.
   Tudo no navegador: a imagem é lida aqui (Tesseract) e não sai do computador.
   Usa a "ponte" window.FE_COT do cotacao.html.
   ════════════════════════════════════════════════════════════════════════ */
(function () {
  "use strict";
  const N = s => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
  const U = s => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toUpperCase();
  const bot = t => window.feBot(t);
  const chips = l => window.feRenderChips(l);
  const C = () => window.FE_COT;
  const dec = v => Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const brl = v => "R$ " + dec(v);
  const r2 = v => Math.round(v * 100) / 100;
  const pct = v => String(Math.round(v * 10000) / 10000).replace(".", ",") + "%";
  const espera = ms => new Promise(r => setTimeout(r, ms));
  const fone = d => d.length === 11 ? `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}` : `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  const titulo = s => String(s).toLowerCase().replace(/(^|\s)(\S)/g, (m, a, b) => a + b.toUpperCase());

  // ══════════════════ Leitura da imagem (Tesseract, no navegador) ══════════════════
  function carregarScript(src) {
    return new Promise((ok, erro) => {
      if (window.Tesseract) return ok();
      const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = () => erro(new Error("não consegui carregar o leitor de imagem")); document.head.appendChild(s);
    });
  }
  // Amplia (o print do Kommo é pequeno), deixa em cinza e inverte se for tela escura (o Kommo é escuro).
  // binarizar = 2ª tentativa: preto e branco puro (limiar de Otsu).
  async function prepararImagem(arquivo, binarizar) {
    const url = URL.createObjectURL(arquivo);
    try {
      const img = new Image(); img.src = url; await img.decode();
      const k = Math.max(1, Math.min(3, 2400 / img.width));
      const c = document.createElement("canvas"); c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
      const g = c.getContext("2d"); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
      g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
      const d = g.getImageData(0, 0, c.width, c.height), a = d.data, hist = new Array(256).fill(0);
      let soma = 0;
      for (let i = 0; i < a.length; i += 4) { const y = (0.299 * a[i] + 0.587 * a[i + 1] + 0.114 * a[i + 2]) | 0; a[i] = a[i + 1] = a[i + 2] = y; soma += y; }
      if (soma / (a.length / 4) < 128) for (let i = 0; i < a.length; i += 4) a[i] = a[i + 1] = a[i + 2] = 255 - a[i];
      if (binarizar) {
        for (let i = 0; i < a.length; i += 4) hist[a[i]]++;
        let tot = a.length / 4, s = 0, sB = 0, wB = 0, melhor = 0, lim = 160;
        for (let i = 0; i < 256; i++) s += i * hist[i];
        for (let i = 0; i < 256; i++) { wB += hist[i]; if (!wB) continue; const wF = tot - wB; if (!wF) break; sB += i * hist[i];
          const mB = sB / wB, mF = (s - sB) / wF, v = wB * wF * (mB - mF) ** 2; if (v > melhor) { melhor = v; lim = i; } }
        for (let i = 0; i < a.length; i += 4) { const v = a[i] <= lim ? 0 : 255; a[i] = a[i + 1] = a[i + 2] = v; }
      }
      g.putImageData(d, 0, 0);
      return await new Promise(r => c.toBlob(r, "image/png"));
    } finally { URL.revokeObjectURL(url); }
  }
  async function linhasDaImagem(arquivo, binarizar) {
    await carregarScript("https://cdn.jsdelivr.net/npm/tesseract.js@5.1.1/dist/tesseract.min.js");
    const pronta = await prepararImagem(arquivo, binarizar);
    const r = await window.Tesseract.recognize(pronta || arquivo, "por");
    const linhas = (r.data.lines || [])
      .map(l => ({ t: String(l.text || "").replace(/\s+/g, " ").trim(), conf: l.confidence || 0, y: l.bbox.y0, bbox: l.bbox }))
      .filter(l => l.t && l.conf >= 20)
      .sort((a, b) => a.y - b.y);
    linhas.imagem = pronta;
    return linhas;
  }
  // TI, 11/12/2026 (print do Kommo: "+55 69 92074-363" lido como 97074): o número sublinhado e pequeno engana a leitura.
  // Lê de novo SÓ o pedaço do telefone, ampliado e só com números, e fica com essa leitura quando ela der um telefone válido.
  async function telefoneDeNovo(linhas, alvo) {
    try {
      const l = linhas.find(x => telefonesDoTexto(x.t).includes(alvo));
      if (!l || !linhas.imagem) return null;
      const url = URL.createObjectURL(linhas.imagem);
      let blob;
      try {
        const img = new Image(); img.src = url; await img.decode();
        const b = l.bbox, m = 10, x0 = Math.max(0, b.x0 - m), y0 = Math.max(0, b.y0 - m), w = Math.min(img.width, b.x1 + m) - x0, h = Math.min(img.height, b.y1 + m) - y0;
        const k = Math.max(1, Math.min(4, 120 / h));
        const c = document.createElement("canvas"); c.width = Math.round(w * k); c.height = Math.round(h * k);
        const g = c.getContext("2d"); g.imageSmoothingQuality = "high"; g.drawImage(img, x0, y0, w, h, 0, 0, c.width, c.height);
        blob = await new Promise(r => c.toBlob(r, "image/png"));
      } finally { URL.revokeObjectURL(url); }
      const wk = await window.Tesseract.createWorker("eng");
      try {
        await wk.setParameters({ tessedit_char_whitelist: "0123456789+-() ", tessedit_pageseg_mode: "7" });
        const r = await wk.recognize(blob);
        const t = telefonesDoTexto(String(r.data.text || ""));
        return t[0] || null;
      } finally { await wk.terminate(); }
    } catch (e) { return null; }
  }

  // ══════════════════ Cliente: nome e telefone ══════════════════
  // Telefone do DDD em diante (TI: "+55 61 98100-723" → 6198100723). Sem o +55; 10 ou 11 números.
  function telefonesDoTexto(t) {
    const achados = [];
    const s = String(t || "").replace(/[Oo](?=\d)|(?<=\d)[Oo]/g, "0");
    const re = /\+*\s*\(?\d[\d\s().\-]{8,22}\d/g;
    let m;
    while ((m = re.exec(s))) {
      const antes = s.slice(Math.max(0, m.index - 1), m.index);
      if (antes === "#") continue;                                   // nº do cartão do Kommo (#15714236)
      let d = m[0].replace(/\D/g, "");
      if (/^55\d{10,11}$/.test(d)) d = d.slice(2);
      if (/^0\d{10,11}$/.test(d)) d = d.slice(1);                    // 0 da operadora
      if (!/^[1-9][1-9]\d{8,9}$/.test(d)) continue;
      if (d.length === 11 && d[2] !== "9") continue;                 // celular com 11 números começa com 9
      achados.push(d);
    }
    return achados;
  }
  const PALAVRAS_TELA = new Set(("usuario responsavel venda vendas lojas loja data visita anotacao curta ligacao realizada efetuada selecione " +
    "empresa mais adicionar contato contatos principal funil fez cotacao andamento whatsapp business tel telefone comercial celular " +
    "remarketing estatisticas midia trackeamento agente disparos perdido organizacao recebeu mensagem produto produtos configuracoes " +
    "proximo agendamento nao sim hoje ontem online visto ultimo digitando clique dados rio branco porto velho manaus vilhena cacoal " +
    "ariquemes parintins xapuri matriz fox pneus pneu lead leads ia cliente nome email e-mail endereco cidade cpf cnpj cep entregue " +
    "negociacao agendou ganha perdida etapa responsavel tarefa tarefas nota notas chat chats conversa ro ac am follow-up follow up ji-parana ji parana jiparana cauto pvh vlh rs").split(" "));
  function nomeLimpo(t) {
    const s = String(t || "").replace(/^[^A-Za-zÀ-ú]+|[^A-Za-zÀ-ú]+$/g, "").replace(/\s+/g, " ").trim();
    if (!s || /\d|@/.test(s)) return null;
    const p = s.split(" ");
    if (p.length < 2 || p.length > 6) return null;
    if (!p.every(w => /^[A-Za-zÀ-ú'´`.-]+$/.test(w))) return null;
    if (p.filter(w => w.length >= 2).length < 2 || p.some(w => w.length > 20)) return null;
    if (!/^[A-ZÀ-Ú]/.test(p[0]) || !/^[A-ZÀ-Ú]/.test(p[p.length - 1])) return null;   // nome começa com maiúscula
    if (p.some(w => PALAVRAS_TELA.has(N(w).replace(/[^a-z-]/g, "")))) return null;
    return s;
  }
  // Loja do cartão do Kommo (campo "Lojas" e a etiqueta em cima: "Ji-Paraná - RO", "Porto Velho - RO", "Cauto Pvh - RO"…)
  const LOJAS_TXT = [[/c\.?\s*auto\s*(pvh|porto\s*velho)|centro\s*automotivo\s*(pvh|porto)/, "C.AUTO PVH"], [/c\.?\s*auto\s*vlh|vilhena/, "C.AUTO VLH"],
    [/ji\s*-?\s*parana|jipa/, "JI-PARANA"], [/cacoal/, "CACOAL"], [/ariquemes/, "ARIQUEMES"], [/rio\s*branco|xapuri/, "XAPURI"],
    [/manaus|parintins/, "PARINTINS"], [/matriz|porto\s*velho/, "MATRIZ"]];
  function lojaDoTexto(t) {
    const s = N(t), conta = {};
    LOJAS_TXT.forEach(([rx, l]) => { const m = s.match(new RegExp(rx.source, "g")); if (m) conta[l] = (conta[l] || 0) + m.length; });
    if (conta["C.AUTO PVH"]) delete conta["MATRIZ"];   // "Cauto Porto Velho" não é a Matriz
    const ks = Object.keys(conta).sort((a, b) => conta[b] - conta[a]);
    return ks[0] || null;
  }
  const umaPalavra = linhas => linhas.slice(0, 2).map(l => String(l.t || "").replace(/^[^A-Za-zÀ-ú]+|[^A-Za-zÀ-ú]+$/g, "").trim())
    .find(w => /^[A-ZÀ-Ú][A-Za-zÀ-ú]{2,20}$/.test(w) && (N(w) === "cliente" || !PALAVRAS_TELA.has(N(w)))) || null;
  function lerCliente(linhas) {
    const tels = [];
    linhas.forEach((l, i) => telefonesDoTexto(l.t).forEach(d => tels.push({ d, i, forte: /tel|fone|cel|whats|zap|\+\s*55/i.test(l.t) })));
    const tel = (tels.find(x => x.forte) || tels[0] || null);
    const nomes = linhas.map((l, i) => ({ nome: nomeLimpo(l.t), i })).filter(x => x.nome);
    let nome = null;
    // 1º: o nome que aparece 2 vezes (no Kommo: em cima e no contato)
    const conta = {};
    nomes.forEach(x => { const k = N(x.nome); conta[k] = (conta[k] || 0) + 1; });
    const repetido = nomes.find(x => conta[N(x.nome)] >= 2);
    if (repetido) nome = repetido.nome;
    // 2º: o de cima (no Kommo o nome do cliente é a 1ª linha)
    else if (nomes.length && nomes[0].i <= 2) nome = nomes[0].nome;
    // 3º (TI, 11/12/2026): no Kommo o cartão pode se chamar só "Cliente" (uma palavra na 1ª linha)
    else if (umaPalavra(linhas)) nome = umaPalavra(linhas);
    // 4º: o mais perto acima do telefone
    else if (tel) { const ac = nomes.filter(x => x.i <= tel.i); nome = ac.length ? ac[ac.length - 1].nome : (nomes[0] || {}).nome || null; }
    else if (nomes.length) nome = nomes[0].nome;
    return { nome, telefone: tel ? tel.d : null, loja: lojaDoTexto(linhas.map(l => l.t).join("\n")) };
  }

  // ══════════════════ Produto: medida, descrição e preço ══════════════════
  const MARCAS = ["PIRELLI", "MICHELIN", "BRIDGESTONE", "FIRESTONE", "GOODYEAR", "CONTINENTAL", "DUNLOP", "SUMITOMO", "DAYTON", "XBRI",
    "KUMHO", "HANKOOK", "YOKOHAMA", "TOYO", "BFGOODRICH", "GENERAL", "WESTLAKE", "LINGLONG", "ROADSTONE", "NEXEN", "FALKEN", "MAXXIS",
    "DELINTE", "DPLUS", "ACHILLES", "GOODRIDE", "KELLY", "SPEEDMAX", "RINALDI", "FORMULA", "COOPER", "MIRAGE", "AEOLUS", "TRIANGLE",
    "SAILUN", "GITI", "GT RADIAL", "APLUS", "ZEETEX", "TORNEL", "BARUM", "UNIROYAL", "KAPSEN", "HABILEAD", "THREE-A", "COMPASAL", "TOYO"];
  // 235/60R16 · 235/60 R16 · 235/60 ZR16 · 235/60-16 · 235/60 aro 16 · 235 60 16 · 2356016 · 31X10.50R15 · LT265/70R16
  const RX_MED = /(?<![\d])(\d{3})\s*[\/\\]\s*(\d{2})\s*(?:Z?R|R\s*-|-|\s+ARO\s*|\s*ARO\s*)\s*(\d{2}(?:[.,]5)?)(?![\d])|(?<![\d,.])(\d{3})[ .](\d{2})[ .](\d{2})(?![\d,.])|(?<![\d])(\d{3})(\d{2})(\d{2})(?![\d])|(?<![\d])(\d{2})\s*X\s*(\d{1,2}[.,]\d{2})\s*Z?R\s*(\d{2})(?![\d])/g;
  const medidaOk = (l, p, a) => +l >= 135 && +l <= 335 && +p >= 25 && +p <= 85 && +a >= 12 && +a <= 24;
  function medidasDoTexto(t) {
    const s = U(t).replace(/[O](?=\d)|(?<=\d)[O]/g, "0").replace(/(?<=\d)[Il|](?=\d)/g, "1");
    const out = [];
    let m; RX_MED.lastIndex = 0;
    while ((m = RX_MED.exec(s))) {
      let med = null;
      if (m[1] && medidaOk(m[1], m[2], m[3])) med = `${m[1]}/${m[2]}R${m[3].replace(",", ".")}`;
      else if (m[4] && medidaOk(m[4], m[5], m[6])) med = `${m[4]}/${m[5]}R${m[6]}`;
      else if (m[7] && medidaOk(m[7], m[8], m[9])) med = `${m[7]}/${m[8]}R${m[9]}`;
      else if (m[10]) med = `${m[10]}X${m[11].replace(",", ".")}R${m[12]}`;
      if (med) out.push({ med, ini: m.index, fim: m.index + m[0].length });
    }
    return out;
  }
  const RX_VALOR = /(\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,6},\d{2})(?!\d)/g;
  const valorBR = s => parseFloat(String(s).replace(/\./g, "").replace(",", "."));
  // Um item por medida achada no print. Preço = o que vem depois de "por" (a oferta); senão o último R$ do trecho.
  function lerProdutos(texto) {
    const s = U(texto).replace(/\s+/g, " ");
    const meds = medidasDoTexto(s);
    return meds.map((m, k) => {
      const trecho = s.slice(m.ini, k + 1 < meds.length ? meds[k + 1].ini : s.length);
      const resto = trecho.slice(m.fim - m.ini);
      // descrição: até a seta, o "DE R$" ou o primeiro R$
      let desc = resto.split(/\s(?:→|->|—|–)\s|\bDE\s*[-~]?\s*R\$|R\$|\bPOR\b/)[0].replace(/[*~"“”]/g, " ").replace(/\s+/g, " ").trim();
      let marca = MARCAS.find(b => new RegExp("(^|[^A-Z])" + b.replace(/[-\s]/g, "[-\\s]?") + "([^A-Z]|$)").test(desc)) || "";
      const pal = desc.replace(/\s-\s/g, " ").split(" ").map(w => w.replace(/^[^A-Z0-9\/]+|[^A-Z0-9\/]+$/g, "")).filter(w => w.length >= 2 && !/^(PNEU|PNEUS|ALTERNATIVO|OPCAO|OPÇÃO)$/.test(w));
      let preco = null, de = null;
      const por = trecho.match(/\bPOR\b[\s\S]{0,40}?(\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,6},\d{2})(?!\d)/);
      const deM = trecho.match(/\bDE\b[\s\S]{0,12}?(\d{1,3}(?:\.\d{3})+,\d{2}|\d{1,6},\d{2})(?!\d)/);
      if (por) preco = valorBR(por[1]);
      else { const vs = [...trecho.matchAll(RX_VALOR)].map(x => valorBR(x[1])).filter(v => v >= 30); if (vs.length) preco = vs[vs.length - 1]; }
      if (deM) de = valorBR(deM[1]);
      const qtdM = trecho.match(/\b([1-9])\s*(?:PNEUS|UNIDADES|UNID|UN)\b/);
      return { medida: m.med, desc, marca, palavras: pal, preco, de, qtd: qtdM ? +qtdM[1] : 1 };
    });
  }

  // Desconto que faz o preço da tabela virar o preço do print: até 4 casas (o %Desc. aceita), o total do item bate no centavo.
  function descontoPara(preco, alvo) {
    if (!(preco > 0) || !(alvo > 0) || alvo >= preco) return 0;
    const bate = d => r2(preco * (1 - d / 100)) === r2(alvo);
    const base = (1 - alvo / preco) * 100;
    for (const casas of [0, 1, 2, 3, 4]) {
      const f = 10 ** casas, c = Math.round(base * f) / f;
      for (const d of [c, c - 1 / f, c + 1 / f]) if (d >= 0 && bate(d)) return Math.round(d * f) / f;
    }
    return Math.round(base * 10000) / 10000;
  }

  // Nota de cada produto achado na busca: quantas palavras do print aparecem nele (marca vale mais).
  function nota(p, prod) {
    const alvo = U(p.desc + " " + p.marca + " " + p.fab);
    let n = 0;
    prod.palavras.forEach(w => {
      if (w === prod.medida || /^\d{3}\/\d{2}R/.test(w)) return;
      const w2 = w.replace(/[^A-Z0-9\/]/g, "");
      if (w2.length < 2) return;
      if (alvo.includes(w2) || (w2.length >= 4 && alvo.includes(w2.slice(0, -1)))) n += 1;   // "100VY" (leitura) ainda acha "100V"
    });
    if (prod.marca && U(p.marca + " " + p.desc).includes(prod.marca)) n += 2;
    // O preço do print é a tabela com 10% (TI, 11/12/2026): o produto cuja tabela − 10% dá o preço do print é quase certo
    if (prod.preco && p.preco > 0) {
      if (Math.abs(r2(p.preco * 0.9) - prod.preco) <= 0.05) n += 3;
      else if (Math.abs(p.preco * 0.9 - prod.preco) / prod.preco <= 0.03) n += 1;
    }
    return n;
  }

  // ══════════════════ Conversa ══════════════════
  let fila = Promise.resolve(), escolhas = {}, medidaGuardada = null, desligada = false, ultimaOferta = "";
  const painelAberto = () => { const p = document.getElementById("fePanel"); return p && p.classList.contains("on"); };
  function falar(txt, ch) { bot(txt); if (ch) chips(ch); }

  let calarBoasVindas = false;
  function oferecer(tipo, forcar) {
    if (!C() || desligada) return;
    const chave = tipo + ":" + (C().cotNumero() || "");
    if (!forcar && chave === ultimaOferta) return;
    ultimaOferta = chave;
    const primeira = !window.feStartedAjuda;
    if (!painelAberto()) window.feOpen();
    if (!primeira) falarDaTela(tipo);   // na 1ª vez a boas-vindas (feOpen) já fala o que fazer na tela
  }
  function falarDaTela(tipo) {
    const nm = window.feNomeLogado ? window.feNomeLogado() : "";
    tipo = tipo || C().estado();
    if (tipo === "cliente")
      falar((nm ? nm + ", v" : "V") + "ou criar a cotação para você! 🧾\nMe mande o PRINT de onde aparece o nome e o telefone do cliente (o cartão do Kommo, por exemplo): é só colar aqui com Ctrl+V ou mandar pelo 📎. Eu leio e preencho.",
        ["Como funciona?", "Não precisa"]);
    else if (tipo === "itens" || tipo === "cotacao")
      falar("Agora me mande o PRINT do produto (a mensagem com o pneu e o preço). Eu acho o pneu e coloco na cotação já com 10% de desconto, conferindo se o preço bate com o do print.\nMandou 3 prints? Entram 3 itens. 😉 A forma de pagamento e as parcelas ficam com você.",
        ["Como funciona?"]);
    else
      falar("Quer que eu crie a cotação para você? 🧾 Me mande o PRINT com o nome e o telefone do cliente (Ctrl+V aqui) que eu abro a Nova cotação e preencho.",
        ["Criar cotação", "Como funciona?"]);
  }

  // ── Print do cliente ──
  async function preencherCliente(c, origem) {
    if (!c.nome && !c.telefone) return false;
    C().preencherCliente(c.nome || "", c.telefone || "", c.loja || "");
    const fixa = C().lojaFixa ? C().lojaFixa() : "";
    const txLoja = !c.loja ? "" : !fixa ? " e a loja " + C().nomeLoja(c.loja) : fixa !== c.loja ? `\n⚠️ O print é da loja ${C().nomeLoja(c.loja)}, mas a cotação fica na sua loja (${C().nomeLoja(fixa)}).` : "";
    const falta = !c.nome ? "o nome" : !c.telefone ? "o telefone (com o DDD)" : "";
    falar(`Preenchi${c.nome ? " o nome " + titulo(c.nome) : ""}${c.nome && c.telefone ? (txLoja && !fixa ? "," : " e") : ""}${c.telefone ? " o telefone " + fone(c.telefone) : ""}${txLoja && !fixa ? txLoja : ""}${origem === "print" ? " (li do print)" : ""}. ✍️${txLoja && fixa ? txLoja : ""}\n` +
      (falta ? `Não consegui ler ${falta}: escreve na janela ou me manda aqui, tá?` : "Confere na janela e clique em Continuar (ou me diga \"continuar\")."),
      falta ? null : ["Continuar"]);
    return true;
  }

  // ── Print do produto ──
  async function itemDoProduto(prod) {
    const F = C();
    // 1) a medida + a marca; 2) só a medida; 3) Exibir Todos (sem estoque também)
    const tentativas = [];
    if (prod.marca) tentativas.push([prod.medida + " " + prod.marca, false]);
    tentativas.push([prod.medida, false], [prod.medida, true]);
    let lista = [], usado = null;
    for (const [q, todos] of tentativas) {
      lista = (await F.buscar(q, todos)).filter(p => p.preco != null);
      if (lista.length) { usado = q; break; }
    }
    const vista = prod.preco ? ` por ${brl(prod.preco)}` : "";
    if (!lista.length) {
      falar(`Procurei o ${prod.medida}${prod.marca ? " " + prod.marca : ""} e não achei na tabela desta loja. 😕 Confira a medida na busca (janela de itens).`);
      return;
    }
    const comNota = lista.map(p => ({ p, n: nota(p, prod) })).sort((a, b) => b.n - a.n);
    const melhor = comNota[0], segundo = comNota[1];
    const palavrasUteis = prod.palavras.filter(w => !/^\d{3}\/\d{2}R/.test(w)).length;
    const certeza = comNota.length === 1 ? (melhor.n >= 1 || !palavrasUteis) :
      melhor.n > (segundo ? segundo.n : -1) && melhor.n >= Math.min(3, Math.max(1, Math.ceil(palavrasUteis * 0.4)));
    if (certeza) { await adicionar(melhor.p, prod); return; }
    // Dúvida: mostra as opções (a busca já está aberta na tela)
    const opcoes = comNota.slice(0, 4);
    Object.keys(escolhas).filter(k => /^\d+$/.test(k)).forEach(k => delete escolhas[k]);
    opcoes.forEach(o => { escolhas[o.p.cod] = { p: o.p, prod }; });
    falar(`Achei ${lista.length} opção(ões) para o ${prod.medida}${vista} e não tenho certeza de qual é a do print (${prod.desc || "sem descrição"}). Qual delas?` +
      "\n(Ou clique em Adicionar na janela, e me diga o desconto.)",
      opcoes.map(o => `➕ ${o.p.cod} · ${o.p.desc.slice(0, 48)}`));
  }
  // TI, 11/12/2026: "quando adicionar, já deixa 10% de desconto" e "o valor tem que bater" com o do print.
  // 10% quando bate (ou quando o print não tem preço); se a tabela − 10% não der o preço do print, o desconto que bate.
  const DESC_PADRAO = 10;
  function descontoDoItem(preco, alvo) {
    if (!alvo || r2(preco * (1 - DESC_PADRAO / 100)) === r2(alvo)) return { d: DESC_PADRAO, bate: !!alvo, outro: false };
    if (alvo >= preco) return { d: 0, bate: Math.abs(alvo - preco) < 0.005, outro: true };
    return { d: descontoPara(preco, alvo), bate: true, outro: true };
  }
  async function adicionar(p, prod, forcar10) {
    const F = C();
    const r = forcar10 ? { d: DESC_PADRAO, bate: false, outro: false } : descontoDoItem(p.preco, prod.preco);
    const d = r.d, qtd = prod.qtd || 1;
    F.adicionar(p.cod, qtd, d);
    const fim = r2(p.preco * (1 - d / 100)), com10 = r2(p.preco * 0.9);
    const est = F.estoque(p.cod);
    let txt = `✅ Coloquei na cotação: ${p.cod} · ${p.desc}${p.marca ? " (" + p.marca + ")" : ""}, ${qtd} un.\nTabela ${brl(p.preco)} · desconto ${pct(d)} → ${brl(fim)} cada`;
    const ch = ["Mandar outro print", "O que falta?"];
    if (!prod.preco) txt += ". Não li o preço no print: deixei os 10%.";
    else if (r.bate && !r.outro) txt += `, igual ao print. 🎯`;
    else if (forcar10) txt += `. Deixei os 10% (o print dizia ${brl(prod.preco)}).`;
    else if (prod.preco > p.preco + 0.005) txt += `. ⚠️ O print diz ${brl(prod.preco)}, MAIS do que a tabela desta loja: deixei a tabela sem desconto, confira.`;
    else {
      txt += `, igual ao print (${brl(prod.preco)}). 🎯\n⚠️ Com 10% ficaria ${brl(com10)}: a tabela desta loja não é a do print, por isso o desconto ficou ${pct(d)}.`;
      escolhas["10:" + p.cod] = { p, prod };
    }
    Object.keys(escolhas).filter(k => k.startsWith("10:")).reverse().forEach(k => ch.unshift(`Deixar 10% no ${k.slice(3)}`));
    if (d > 25) txt += `\n⚠️ Desconto alto (${pct(d)}): confira se é esse pneu mesmo.`;
    if (est.loja <= 0) txt += est.outras.length ? `\n📦 Sem estoque na sua loja; tem em: ${est.outras.join(", ")}.` : "\n📦 Sem estoque nas lojas.";
    if (qtd === 1) txt += "\nQuantidade 1: se forem mais pneus, mude na grade (o desconto continua).";
    falar(txt, ch);
  }

  // ── Uma imagem ──
  async function tratarImagem(arquivo) {
    const F = C();
    if (!F || !F.pronto()) { bot("Espere a tela terminar de carregar e mande de novo, por favor. 🙏"); return; }
    if (F.semLoja()) { bot("Antes, escolha a loja da cotação (em cima, \"Escolha a loja…\"): o preço e o estoque são de cada loja."); return; }
    bot("Lendo o print… 🔎 (a imagem fica só no seu computador)");
    let linhas;
    try { linhas = await linhasDaImagem(arquivo, false); }
    catch (e) { bot("Não consegui ler essa imagem (" + e.message + "). Pode escrever aqui o nome e o telefone, ou a medida do pneu. 🙏"); return; }
    let texto = linhas.map(l => l.t).join("\n");
    let produtos = lerProdutos(texto), cli = lerCliente(linhas);
    if (!produtos.length && !cli.telefone) {           // 2ª leitura em preto e branco
      try {
        const l2 = await linhasDaImagem(arquivo, true), t2 = l2.map(l => l.t).join("\n");
        const p2 = lerProdutos(t2), c2 = lerCliente(l2);
        if (p2.length || c2.telefone) { linhas = l2; texto = t2; produtos = p2; cli = c2; }
      } catch (e) {}
    }
    if (cli.telefone) { const t2 = await telefoneDeNovo(linhas, cli.telefone); if (t2 && t2 !== cli.telefone) cli.telefone = t2; }
    const est = F.estado();
    // Sem cotação aberta (ou com a janela do cliente aberta): é o print do cliente
    const ehCliente = (est === "inicio" || est === "cliente") ? (cli.telefone || cli.nome) : (cli.telefone && !produtos.length);
    if (ehCliente) {
      if (est === "cotacao" || est === "itens") {
        bot("Esse print parece de um CLIENTE (achei nome/telefone e nenhuma medida de pneu). Quer começar uma cotação nova para ele?");
        escolhas.cliente = cli; chips(["Nova cotação com esse cliente", "Não, era produto"]);
        return;
      }
      if (produtos.length) medidaGuardada = produtos;   // no print do cliente também tinha o pneu: busco depois do Continuar
      await preencherCliente(cli, "print");
      if (produtos.length) bot(`Vi também o pneu ${produtos.map(p => p.medida).join(", ")} nesse print: depois do Continuar eu já coloco na cotação.`);
      return;
    }
    if (produtos.length) {
      if (!F.temCot()) {
        medidaGuardada = produtos;
        bot(`Li o pneu ${produtos.map(p => p.medida).join(", ")}. 👍 Mas primeiro preciso do cliente: me mande o print com o nome e o telefone (ou escreva aqui).`);
        F.novaJanela();
        return;
      }
      for (const prod of produtos) await itemDoProduto(prod);
      return;
    }
    bot(est === "inicio" || est === "cliente"
      ? "Não achei nome e telefone nesse print. 🤔 Mande um print onde apareçam os dois (sem cortar) ou escreva aqui: \"Maria Souza 69 99999-9999\"."
      : "Não achei a medida do pneu nesse print. 🤔 Mande o print da mensagem com a medida (ex.: 235/60R16) ou escreva a medida aqui.");
  }

  function receberArquivo(arquivo) {
    window.feMe("📎 " + (arquivo.name || "print"));
    if (!/^image\//.test(arquivo.type)) { bot("Aqui na cotação eu leio PRINT (imagem): do cliente (nome e telefone) ou do produto (o pneu e o preço). 😉"); return; }
    fila = fila.then(() => tratarImagem(arquivo)).catch(e => bot("Deu um erro ao ler o print (" + e.message + ")."));
  }

  // ── Texto digitado ──
  function resposta(q) {
    const F = C(); if (!F) return false;
    const n = N(q);
    if (/^nao precisa|^nao quero|^agora nao|^deixa que eu faco/.test(n)) { desligada = true; bot("Tudo bem! 😊 Se mudar de ideia, é só me mandar o print aqui."); return true; }
    if (/^(como funciona|como voce (preenche|faz|cria)|ajuda)/.test(n)) {
      desligada = false;
      bot("É assim: 🧾\n1. Print do CLIENTE (nome em cima e o telefone): eu preencho a Nova cotação. Você confere e clica em Continuar.\n2. Print de cada PRODUTO (a mensagem com o pneu e o preço): eu acho o pneu na tabela da loja, coloco na cotação com 10% de desconto e confiro se o preço ficou igual ao do print (se a tabela da loja for outra, ajusto o desconto para bater e te aviso). 3 prints = 3 itens.\n3. Você escolhe a forma de pagamento e as parcelas e clica em Gerar cotação rápida.\nPara mandar: Ctrl+V aqui (ou na tela) ou o 📎. A imagem não sai do seu computador.");
      return true;
    }
    if (/^(criar|nova|fazer|abrir|quero|sim|pode)( (a|uma))?( cotacao| orcamento)?( nova)?$/.test(n) || /^criar cotacao/.test(n)) {
      desligada = false; F.novaJanela(); return true;   // a janela abre e a Fernanda pede o print (evento fe-cot)
    }
    if (/^continuar$|^continua$|^pode continuar|^esta certo|^ta certo|^certo$/.test(n)) {
      if (F.estado() !== "cliente") { bot("Não tem janela de cliente aberta agora. 😉"); return true; }
      if (!F.continuar()) bot("A janela ainda pede algo (veja a mensagem em vermelho nela). 🙏");
      return true;
    }
    if (/^nova cotacao com esse cliente$/.test(n) && escolhas.cliente) {
      const c = escolhas.cliente; delete escolhas.cliente;
      F.novaJanela(true); preencherCliente(c, "print"); return true;
    }
    if (/^nao, era produto$/.test(n)) { bot("Ok! Então mande o print com a medida do pneu aparecendo (ex.: 235/60R16), por favor."); return true; }
    if (/^mandar outro print$/.test(n)) { bot("Pode mandar! Cole aqui (Ctrl+V) ou use o 📎. 📸"); return true; }
    if (/^o que falta\??$/.test(n)) {
      const est = F.estado();
      bot(!F.temCot() ? "Falta o cliente: me mande o print com o nome e o telefone." :
        !F.qtdItens() ? "Falta colocar os produtos: me mande o print de cada pneu." :
        "Os itens estão na cotação. ✅ Agora escolha a forma de pagamento e as parcelas e clique em \"✔ Gerar cotação rápida\" para o PDF.");
      return true;
    }
    const d10 = q.match(/^deixar 10% no (\d+)/i);
    if (d10 && escolhas["10:" + d10[1]]) { const e = escolhas["10:" + d10[1]]; delete escolhas["10:" + d10[1]]; F.mudarDesconto(e.p.cod, DESC_PADRAO); bot(`Pronto: ${e.p.cod} com 10% → ${brl(r2(e.p.preco * 0.9))} cada. ✅`); return true; }
    const esc = q.match(/^➕\s*(\d+)/);
    if (esc && escolhas[esc[1]]) { const e = escolhas[esc[1]]; Object.keys(escolhas).filter(k => /^\d+$/.test(k)).forEach(k => delete escolhas[k]); fila = fila.then(() => adicionar(e.p, e.prod)); return true; }
    // Medida digitada ("235/60r16 firestone por 1062") → busca e coloca
    const prods = lerProdutos(q);
    if (prods.length && (F.estado() !== "cliente")) {
      if (!F.temCot()) { medidaGuardada = prods; bot("Primeiro o cliente: me mande o print com o nome e o telefone (ou escreva aqui)."); F.novaJanela(); return true; }
      fila = fila.then(async () => { for (const p of prods) await itemDoProduto(p); });
      return true;
    }
    // Nome e telefone digitados ("Maria Souza 69 99999-9999")
    const tels = telefonesDoTexto(q);
    if (tels.length && (F.estado() === "cliente" || F.estado() === "inicio")) {
      const nome = q.replace(/[+\d()\-.\s]{8,}/g, " ").replace(/\b(nome|telefone|tel|fone|cliente|whats(app)?)\b:?/gi, " ").replace(/\s+/g, " ").trim();
      if (F.estado() === "inicio") F.novaJanela();
      preencherCliente({ nome: nome.length >= 2 ? nome : null, telefone: tels[0] }, "texto");
      return true;
    }
    return false;
  }

  // Avisos da tela (cotacao.html): janela do cliente aberta, janela de itens aberta depois do Continuar
  document.addEventListener("fe-cot", e => {
    const t = e.detail && e.detail.tipo;
    if (t === "itens" && medidaGuardada) {
      const prods = medidaGuardada; medidaGuardada = null;
      if (!painelAberto()) { calarBoasVindas = !window.feStartedAjuda; window.feOpen(); }
      fila = fila.then(async () => { await espera(150); for (const p of prods) await itemDoProduto(p); });
      return;
    }
    if (t === "cliente" || t === "itens") oferecer(t);
  });

  // Colar o print em qualquer lugar da tela (fora de um campo de texto): vai para a Fernanda
  document.addEventListener("paste", e => {
    if (e.target && e.target.closest && e.target.closest("#fePanel")) return;   // o painel já trata
    const imgs = [...((e.clipboardData && e.clipboardData.items) || [])].filter(i => i.kind === "file" && /^image\//.test(i.type));
    if (!imgs.length) return;
    e.preventDefault();
    if (!painelAberto()) { desligada = false; calarBoasVindas = !window.feStartedAjuda; window.feOpen(); }
    imgs.forEach(i => { const f = i.getAsFile(); if (f) receberArquivo(new File([f], "print-colado.png", { type: f.type })); });
  });

  window.feCot = { receberArquivo, resposta, boasVindas: () => { if (calarBoasVindas) { calarBoasVindas = false; return; } falarDaTela(); }, oferecer };
  window.FE_COT_TESTE = { lerCliente, telefonesDoTexto, nomeLimpo, lerProdutos, medidasDoTexto, descontoPara, nota };
  // Abriu a tela já com a janela do cliente (vindo de Preços, ?nova=1)
  setTimeout(() => { if (C() && C().estado() === "cliente") oferecer("cliente"); }, 1500);
})();
