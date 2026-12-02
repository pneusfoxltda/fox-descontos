/* status-rodada.js · Situação da atualização nas telas de Resultados (TI, 02/12/2026; SQL 41, tabela robo_status)
   Uso: <div id="status-rodada" data-sistema="varejo"></div> + <script src="/status-rodada.js" defer></script>
   Mostra: 🔄 Atualizando agora · ✅ Atualizado às 15h52 · aguardando a das 16h45 · 🔴 Atualização das 17h45 com erro.
   Horário dos robôs: seg a sex 7h45 a 17h45 e sábado 7h45 a 11h45, de hora em hora (prontos ≈ :52).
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

  // Próxima rodada (começo aos :45): seg–sex 7h45…17h45, sábado 7h45…11h45; domingo não roda
  function proxima(agora) {
    for (let k = 0; k < 8 * 24; k++) {
      const t = new Date(agora.getTime() + k * 3600e3), p = pvh(t);
      const dow = p.getUTCDay(), h = p.getUTCHours();
      const ultima = dow >= 1 && dow <= 5 ? 17 : dow === 6 ? 11 : -1;
      if (h < 7 || h > ultima) continue;
      const alvo = new Date(Date.UTC(p.getUTCFullYear(), p.getUTCMonth(), p.getUTCDate(), h, 45) + 4 * 3600e3);
      if (alvo > agora) return alvo;
    }
    return null;
  }
  const textoProxima = agora => {
    const p = proxima(agora);
    if (!p) return "";
    const hoje = mesmoDia(p, agora), amanha = mesmoDia(p, new Date(agora.getTime() + 864e5));
    return `aguardando a das ${hhmm(p.toISOString())}` + (hoje ? "" : amanha ? " de amanhã" : ` de ${diaMes(p.toISOString())}`);
  };

  function montar(el, x) {
    const agora = new Date();
    let cls = "ok", txt = "";
    if (!x) { el.innerHTML = ""; return; }
    const okTxt = x.ultimo_ok ? `${mesmoDia(new Date(x.ultimo_ok), agora) ? "" : diaMes(x.ultimo_ok) + " às "}${hhmm(x.ultimo_ok)}` : "";
    if (x.situacao === "rodando" && x.inicio && (agora - new Date(x.inicio)) / 6e4 <= TRAVOU_MIN) {
      cls = "rod"; txt = `🔄 <b>Atualizando agora</b> · começou às ${hhmm(x.inicio)}` + (okTxt ? ` · números de ${okTxt}` : "");
    } else if (x.situacao === "erro" || x.situacao === "rodando") {
      cls = "err";
      txt = `🔴 <b>Atualização das ${hhmm(x.inicio || x.fim)} com erro</b>` + (okTxt ? ` · números de ${okTxt}` : "") + ` · ${textoProxima(agora)}`;
    } else {
      txt = `✅ <b>Atualizado ${okTxt ? (okTxt.includes("/") ? "em " : "às ") + okTxt : ""}</b> · ${textoProxima(agora)}`;
    }
    el.innerHTML = `<span class="sr-pill sr-${cls}" title="Situação do robô que atualiza estes números">${txt}</span>`;
  }

  async function ler(el) {
    try {
      const r = await fetch(`${URL}/rest/v1/robo_status?select=*&sistema=eq.${encodeURIComponent(el.dataset.sistema)}`,
        {headers: {apikey: KEY, Authorization: "Bearer " + KEY}, cache: "no-store"});
      if (!r.ok) { el.innerHTML = ""; return; }      // sem o SQL 41: não mostra nada
      montar(el, (await r.json())[0]);
    } catch (e) { /* sem internet: fica o último */ }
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
    els.forEach(el => { ler(el); setInterval(() => ler(el), 60e3); });
  }
  window.FoxStatus = {iniciar, montar, proxima};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
