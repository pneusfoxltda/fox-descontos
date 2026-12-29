/* status-rodada.js · Situação da atualização nas telas de Resultados (TI, 02/12/2026; SQL 41, tabela robo_status)
   Uso: <div id="status-rodada" data-sistema="varejo"></div> + <script src="/status-rodada.js" defer></script>
   Mostra: 🔄 Atualizando agora · ✅ Vendas até 04/12 · atualizado em 04/12/2026, 17:49 · aguardando a das 7h de amanhã ·
   🔴 Erro na atualização das 18h. Com data-meta="id" a linha da página entra na pílula (sem ele: "Atualizado às 15h57").
   Horário (TI, 04/12/2026): começa 5 min antes e fica pronta em ponto: seg a sex 7h, 8h … 18h e a última 18h15
   (começa 18h10); sábado 7h … 12h e a última 12h15. A tela mostra a hora em que fica PRONTA.
   Só lê horários (nada de venda nem cliente). Confere de novo a cada 1 minuto. */
(function () {
  const URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co";
  const KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImR4d2tpYXhweWdpYnptd3p2Y3V6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzczMTE3NzcsImV4cCI6MjA5Mjg4Nzc3N30.mVbUlLaRCI5OMf539Ehjt-XpfAY-wjr7_WCzPsgVvp0";
  const TZ = "America/Porto_Velho";
  const TRAVOU_MIN = 45;       // "atualizando" há mais que isso = a rodada travou

  // Hora e dia da semana em Porto Velho (UTC−4, sem horário de verão)
  const pvh = d => new Date(d.getTime() - 4 * 3600e3);
  const hhmm = iso => { const d = pvh(new Date(iso)); return d.getUTCHours() + "h" + String(d.getUTCMinutes()).padStart(2, "0"); };
  const diaMes = iso => { const d = pvh(new Date(iso)); return String(d.getUTCDate()).padStart(2, "0") + "/" + String(d.getUTCMonth() + 1).padStart(2, "0"); };
  const mesmoDia = (a, b) => { const x = pvh(a), y = pvh(b); return x.toISOString().slice(0, 10) === y.toISOString().slice(0, 10); };

  // Horas em que os números ficam prontos (Porto Velho): seg–sex 7h … 18h + 18h15 · sáb 7h … 12h + 12h15 · domingo nada
  // Horário (TI, 09/12/2026): seg a sex 7h … 18h, 18h30 (reforço) e 19h (a última) · sáb 7h … 12h, 12h30 e 13h ·
  // + 16h30 e 17h30 (seg a sex) · domingo só o Varejo às 7h (rodada completa)
  function prontas(dow, sistema) {
    const vj = sistema === "varejo";
    if (dow === 0) return vj ? [[7, 0]] : [];
    const fim = dow >= 1 && dow <= 5 ? 18 : dow === 6 ? 12 : -1;
    if (fim < 0) return [];
    const r = [];
    for (let h = 7; h <= fim; h++) r.push([h, 0]);
    r.push([fim, 30], [fim + 1, 0]);
    if (fim === 18) r.push([16, 30], [17, 30]);       // seg a sex: 16h30 e 17h30 para todos (TI, 09/12/2026: tudo junto)
    if (fim === 18) r.push([18, 15], [18, 20], [18, 45]);   // seg a sex (TI, 29/12/2026): 17h55 → 18h15 · 18h10 → 18h20 · 18h20 → 18h30 · 18h30 → 18h45
    return r.sort((a, b) => a[0] * 60 + a[1] - (b[0] * 60 + b[1]));
  }
  // Próxima rodada ainda não feita: a hora pronta S depois de agora cuja rodada ainda não terminou. Uma rodada conta para S se
  // terminou até 15 min antes de S (8h45 → 9h, 7h55 → 8h, 6h40 → 7h) ou, na última (18h15/12h15), até 10 min antes (18h10).
  function proxima(agora, ok, sistema) {
    for (let k = 0; k < 8; k++) {
      const p = pvh(new Date(agora.getTime() + k * 864e5));
      for (const [h, m] of prontas(p.getUTCDay(), sistema)) {
        const alvo = new Date(Date.UTC(p.getUTCFullYear(), p.getUTCMonth(), p.getUTCDate(), h, m) + 4 * 3600e3);
        // a das 18h15 começa às 17h55 e termina ≈ 17h58: conta se terminou a partir das 17h55 (a das 17h45 termina ≈ 17h48 e não conta)
        const feita = ok && ok >= new Date(alvo.getTime() - (h === 18 && m === 15 ? 20 : m && m !== 45 ? 10 : 15) * 6e4);
        if (alvo > agora && !feita) return alvo;
      }
    }
    return null;
  }
  // A rodada que começou em "iso" fica pronta: aos :30 ou depois → a hora seguinte (18h55 → 19h); :20 a :29 → a das :30
  const rotulo = iso => {
    const d = pvh(new Date(iso)), h = d.getUTCHours(), m = d.getUTCMinutes();
    // aos :30 ou depois → a hora seguinte · :20 a :29 → a das :30 (16h25 → 16h30, só o Varejo) · antes → a das :15 (18h10 → 18h15)
    if (h === 17 && m >= 50) return "18h15";                             // 17h55 → a das 18h15 (TI, 29/12/2026)
    if (h === 18 && m >= 5 && m < 15) return "18h20";                    // 18h10 → a das 18h20
    if (h === 18 && m >= 30 && m < 45) return "18h45";                   // 18h30 → a das 18h45
    return m >= 30 ? (h + 1) + "h" : m >= 20 ? h + "h30" : h + "h";     // 18h55 → 19h · 18h25 → 18h30 · fechamento 19h02 → 19h
  };
  const hora = iso => { const t = hhmm(iso); return t.endsWith("h00") ? t.slice(0, -2) : t; };
  // "ok": a rodada que acabou de ficar pronta já conta (atualizado 17h57 → aguarda a das 18h15, não a das 18h)
  const textoProxima = (agora, ok, sistema) => {
    const p = proxima(agora, ok, sistema);
    if (!p) return "";
    const hoje = mesmoDia(p, agora), amanha = mesmoDia(p, new Date(agora.getTime() + 864e5));
    return `aguardando a das ${hora(p.toISOString())}` + (hoje ? "" : amanha ? " de amanhã" : ` de ${diaMes(p.toISOString())}`);
  };

  // A linha da página ("Vendas até 04/12 · atualizado em 04/12/2026, 17:49 · fonte: Movere") vai DENTRO da pílula (TI, 04/12/2026:
  // "tem que ser real"): o elemento com id = data-meta fica escondido e o texto dele aparece na pílula verde/azul/vermelha.
  const esc = t => String(t).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  function metaDe(el) {
    const m = el.dataset.meta && document.getElementById(el.dataset.meta);
    if (!m) return "";
    const t = (m.textContent || "").trim();
    if (!t || /^carregando/i.test(t)) return "";
    m.style.display = "none";
    return esc(t);
  }

  function montar(el, x) {
    const agora = new Date();
    let cls = "ok", txt = "";
    el._x = x;
    const meta = metaDe(el);
    if (!x) {
      if (meta) { const m = document.getElementById(el.dataset.meta); if (m) m.style.display = ""; }
      el.innerHTML = ""; return;
    }
    const okTxt = x.ultimo_ok ? `${mesmoDia(new Date(x.ultimo_ok), agora) ? "" : diaMes(x.ultimo_ok) + " às "}${hhmm(x.ultimo_ok)}` : "";
    const numeros = meta || (okTxt ? `números de ${okTxt}` : "");
    if (x.situacao === "rodando" && x.inicio && (agora - new Date(x.inicio)) / 6e4 <= TRAVOU_MIN) {
      cls = "rod"; txt = `🔄 <b>Atualizando agora</b> (começou às ${hhmm(x.inicio)})` + (numeros ? ` · ${numeros}` : "");
    } else if (x.situacao === "erro" || x.situacao === "rodando") {
      cls = "err";
      txt = `🔴 <b>Erro na atualização das ${x.inicio ? rotulo(x.inicio) : hhmm(x.fim)}</b>` + (numeros ? ` · ${numeros}` : "") + ` · ${textoProxima(agora, x.inicio ? new Date(x.inicio) : null, el.dataset.sistema)}`;
    } else {
      txt = (meta ? `✅ <b>${meta}</b>` : `✅ <b>Atualizado ${okTxt ? (okTxt.includes("/") ? "em " : "às ") + okTxt : ""}</b>`)
        + ` · ${textoProxima(agora, x.ultimo_ok ? new Date(x.ultimo_ok) : null, el.dataset.sistema)}`;
    }
    el.innerHTML = `<span class="sr-pill sr-${cls}" title="Situação do robô que atualiza estes números">${txt}</span>`;
  }

  async function ler(el) {
    try {
      const r = await fetch(`${URL}/rest/v1/robo_status?select=*&sistema=eq.${encodeURIComponent(el.dataset.sistema)}`,
        {headers: {apikey: KEY, Authorization: "Bearer " + KEY}, cache: "no-store"});
      if (!r.ok) { el.innerHTML = ""; return; }      // sem o SQL 41: não mostra nada (a linha da página continua)
      montar(el, (await r.json())[0]);
    } catch (e) { /* sem internet: fica o último */ }
  }
  // A página reescreve a linha (troca de mês, nova busca): a pílula acompanha na hora
  function vigiar(el) {
    const m = el.dataset.meta && document.getElementById(el.dataset.meta);
    if (!m || !window.MutationObserver) return;
    new MutationObserver(() => { if (el._x !== undefined) montar(el, el._x); }).observe(m, {childList: true, characterData: true, subtree: true});
  }

  function css() {
    if (document.getElementById("sr-css")) return;
    const s = document.createElement("style"); s.id = "sr-css";
    s.textContent = `.sr-pill{display:inline-flex;align-items:center;gap:4px;flex-wrap:wrap;font-size:12.5px;line-height:1.35;padding:6px 12px;border-radius:999px;border:1px solid;margin-top:6px}
      .sr-ok{background:var(--fx-okbg,#E8F7EE);color:var(--fx-oktx,#166534);border-color:#86efac}
      .sr-rod{background:var(--fx-inbg,#EAF2FD);color:var(--fx-intx,#1E40AF);border-color:#93c5fd}
      .sr-err{background:var(--fx-erbg,#FDECEC);color:var(--fx-ertx,#991B1B);border-color:#fca5a5}`;
    document.head.appendChild(s);
  }

  function iniciar() {
    const els = document.querySelectorAll("[data-sistema].status-rodada, #status-rodada[data-sistema]");
    if (!els.length) return;
    css();
    els.forEach(el => { vigiar(el); ler(el); setInterval(() => ler(el), 60e3); });
  }
  window.FoxStatus = {iniciar, montar, proxima, rotulo};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
