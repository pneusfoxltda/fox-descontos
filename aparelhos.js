/*
 * 📱 Aparelhos autorizados (TI, 31/12/2026; SQL 117_aparelhos_autorizados.sql), usado pelo middleware.js.
 *
 * Fora das internets liberadas, o site abre só no navegador autorizado: o admin gera um código no 🔐 Acessos (1 uso, 30 minutos), a
 * pessoa digita na tela de bloqueio e o navegador ganha uma chave (cookie que as páginas não leem). A chave é conferida no banco.
 *
 * Cada endereço (.vercel.app) tem o seu cookie. Para um código só valer em todos, o FOXNET (CENTRAL) faz a ponte: sem a chave, o
 * endereço manda o navegador até a CENTRAL, que, se tiver a chave, devolve com um passe (1 uso, 2 minutos) trocado por uma chave nova.
 *
 *   /aparelho          tela do código (GET) e autorização (POST)
 *   /aparelho/ok       "Aparelho autorizado"
 *   /aparelho/ponte    só na CENTRAL: dá o passe para outro endereço nosso
 *   /aparelho/passe    troca o passe pela chave deste endereço
 */
const BANCO = 'https://dxwkiaxpygibzmwzvcuz.supabase.co/rest/v1/rpc/';
// Chave pública (anon), a mesma das páginas: as funções do SQL 117 só respondem com o código ou a chave certa.
const ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImR4d2tpYXhweWdpYnptd3p2Y3V6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzczMTE3NzcsImV4cCI6MjA5Mjg4Nzc3N30.mVbUlLaRCI5OMf539Ehjt-XpfAY-wjr7_WCzPsgVvp0';

export const CENTRAL = 'foxnet-intranet.vercel.app';
export const ENDERECOS = [CENTRAL, 'fox-descontos.vercel.app', 'fox-resultados.vercel.app', 'carteira-fox-truck.vercel.app', 'carteira-fox-atacado.vercel.app'];
const COOKIE = '__Host-fox_aparelho';
const COOKIE_LINK = '__Host-fox_link';   // na CENTRAL: o 1º link que a pessoa tentou abrir (1 hora)
const MARCA = '_ap';              // "acabei de voltar da CENTRAL": se o navegador recusa cookies, não fica indo e voltando
const GUARDA_MS = 60e3;           // confere no banco no máximo 1 vez por minuto (bloquear vale em ~1 minuto)
const RESERVA_MS = 10 * 60e3;     // banco fora do ar: vale a última conferência certa por 10 minutos

export const CSS_APARELHO = `.cod{font:700 24px ui-monospace,monospace;letter-spacing:5px;text-align:center;text-transform:uppercase;width:100%;box-sizing:border-box;border:1px solid #B794F4;border-radius:12px;padding:13px;color:#5B21B6;background:#fff}
.cod::placeholder{color:#cfc9e3}
.bt{display:block;box-sizing:border-box;width:100%;margin-top:10px;border:0;border-radius:12px;padding:14px;font:700 15px Inter,system-ui,sans-serif;background:#5B21B6;color:#fff;cursor:pointer;text-decoration:none}
.sep{border-top:1px solid #E7E3F3;margin:22px 0 18px}h2{font-size:16px;margin:0 0 6px}p.m{font-size:14px;margin-bottom:12px}p.er{font-size:14px;font-weight:700;color:#B91C1C;margin-bottom:12px}`;

export const ehDoAparelho = (caminho) => caminho === '/aparelho' || caminho.startsWith('/aparelho/');

export function formularioCodigo(volta, erro, esc) {
  return `<div class="sep"></div><h2>📱 Recebeu um código do TI?</h2><p class="m">Digite o código para autorizar este aparelho.</p>
${erro ? `<p class="er" role="alert">${esc(erro)}</p>` : ''}<form method="post" action="/aparelho"><input type="hidden" name="volta" value="${esc(volta)}">
<input class="cod" name="codigo" aria-label="Código" placeholder="XXXX-XXXX" maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" required>
<button class="bt">Autorizar este aparelho</button></form>
<script>{const v=document.querySelector('[name=volta]');if(location.hash&&!v.value.includes('#'))v.value+=location.hash}</script>`;   // o # do link não chega ao site
}

async function rpc(nome, args) {
  const r = await fetch(BANCO + nome, {
    method: 'POST', headers: { apikey: ANON, authorization: 'Bearer ' + ANON, 'content-type': 'application/json' },
    body: JSON.stringify(args), signal: AbortSignal.timeout(6000),
  });
  if (!r.ok) throw new Error('banco ' + r.status);
  return r.json();
}

export function lerChave(request) {
  const m = new RegExp('(?:^|;\\s*)' + COOKIE + '=([0-9a-f]{64})(?:;|$)').exec(request.headers.get('cookie') || '');
  return m ? m[1] : '';
}
const gravar = (chave) => `${COOKIE}=${chave}; Path=/; Max-Age=34560000; Secure; HttpOnly; SameSite=Lax`;
// A pessoa abre um link bloqueado (ex.: fox-resultados/atacado) e digita o código pelo link da mensagem (CENTRAL/aparelho): depois de
// autorizada ela volta para o link que tentou abrir primeiro (TI, 31/12/2026). Só vale para os nossos endereços.
const guardarLink = (link) => `${COOKIE_LINK}=${link.length < 1500 ? encodeURIComponent(link) : ''}; Path=/; Max-Age=3600; Secure; HttpOnly; SameSite=Lax`;
export function lerLink(request) {
  const m = new RegExp('(?:^|;\\s*)' + COOKIE_LINK + '=([^;]+)').exec(request.headers.get('cookie') || '');
  try {
    const u = new URL(decodeURIComponent(m[1]));
    return u.protocol === 'https:' && ENDERECOS.includes(u.host) && !ehDoAparelho(u.pathname) ? u : null;
  } catch { return null; }
}
function ir(destino, chave) {
  const headers = new Headers({ location: String(destino), 'cache-control': 'no-store', 'referrer-policy': 'no-referrer' });
  if (chave) headers.append('set-cookie', gravar(chave));
  return new Response(null, { status: 303, headers });
}
// Só volta para dentro do mesmo endereço (nunca para outro site)
export function voltaSegura(volta, origem) {
  try {
    const u = new URL(volta || '/', origem);
    return u.origin === origem && !ehDoAparelho(u.pathname) ? u : new URL('/', origem);
  } catch { return new URL('/', origem); }
}
export function nomeNavegador(ua) {
  const s = String(ua || '');
  const so = /iPhone/.test(s) ? 'iPhone' : /iPad/.test(s) ? 'iPad' : /Android/.test(s) ? 'Android' : /Windows/.test(s) ? 'Windows' : /Mac OS/.test(s) ? 'Mac' : /Linux/.test(s) ? 'Linux' : 'outro';
  const nav = /Edg/.test(s) ? 'Edge' : /OPR|Opera/.test(s) ? 'Opera' : /SamsungBrowser/.test(s) ? 'Samsung Internet' : /Firefox|FxiOS/.test(s) ? 'Firefox' : /Chrome|CriOS/.test(s) ? 'Chrome' : /Safari/.test(s) ? 'Safari' : 'Navegador';
  return nav + ' · ' + so;
}

// ── Conferência da chave (guardada 1 minuto) ──
const guardadas = new Map(), pedindo = new Map();
export const esquecer = () => { guardadas.clear(); pedindo.clear(); };
async function valida(chave, renovar) {
  const g = guardadas.get(chave), agora = Date.now();
  if (g && agora - g.em < GUARDA_MS) return { ok: true };
  if (pedindo.has(chave)) return pedindo.get(chave);
  const p = (async () => {
    try {
      const r = await rpc('aparelho_conferir', { p_chave: chave, p_renovar: renovar });
      if (guardadas.size > 500) guardadas.clear();
      if (r && r.ok) { guardadas.set(chave, { em: Date.now() }); return r; }
      guardadas.delete(chave);
      return { ok: false };
    } catch {
      return g && agora - g.em < RESERVA_MS ? { ok: true } : { ok: false, fora: true };
    } finally { pedindo.delete(chave); }
  })();
  pedindo.set(chave, p);
  return p;
}

const abrindoPagina = (request) => request.method === 'GET' &&
  (request.headers.get('sec-fetch-dest') || 'document') === 'document' && /text\/html/.test(request.headers.get('accept') || '');

// Fora das internets liberadas: null = pode passar; senão, a resposta (tela de bloqueio ou a ida até a CENTRAL)
export async function conferirAparelho(request, url, telas) {
  const chave = lerChave(request), pag = abrindoPagina(request), voltou = url.searchParams.has(MARCA);
  if (chave) {
    const r = await valida(chave, pag);
    if (r.ok) {
      if (!pag || !(voltou || r.renovar)) return null;
      const limpa = new URL(url); limpa.searchParams.delete(MARCA);
      return ir(limpa, chave);
    }
    if (r.fora) return telas.pagina('Não consegui conferir este aparelho', 'O sistema não respondeu agora. Espere 1 minuto e atualize a página.', null, 503);
  }
  if (pag && !voltou && url.hostname !== CENTRAL && ENDERECOS.includes(url.hostname)) {
    const p = new URL(`https://${CENTRAL}/aparelho/ponte`);
    p.searchParams.set('para', url.hostname); p.searchParams.set('volta', url.pathname + url.search);
    return ir(p);
  }
  const tela = telas.bloqueio('');
  if (pag && url.hostname === CENTRAL) tela.headers.append('set-cookie', guardarLink(url.href));
  return tela;
}

export async function rotaAparelho(request, url, ip, telas) {
  const caminho = url.pathname.replace(/\/+$/, ''), q = url.searchParams;
  try {
    if (caminho === '/aparelho' && request.method === 'POST') {
      const origem = request.headers.get('origin');
      if (origem && origem !== url.origin && origem !== 'null') return telas.bloqueio('');
      const f = new URLSearchParams(await request.text());
      url.searchParams.set('volta', f.get('volta') || '/');
      const r = await rpc('aparelho_autorizar', { p_codigo: String(f.get('codigo') || '').slice(0, 20), p_navegador: nomeNavegador(request.headers.get('user-agent')), p_ip: ip });
      if (!r.ok) return telas.bloqueio(r.erro === 'travado' ? 'Muitos códigos errados. Espere 15 minutos e tente de novo.' : 'Código errado ou vencido. Confira ou peça um novo ao TI.');
      const ok = new URL('/aparelho/ok', url.origin); ok.searchParams.set('volta', f.get('volta') || '/');
      if (url.hostname === CENTRAL || !ENDERECOS.includes(url.hostname)) return ir(ok, r.chave);
      // autorizou fora da CENTRAL: passa por ela uma vez, para os outros endereços também abrirem
      const passe = await rpc('aparelho_passe_novo', { p_chave: r.chave }).catch(() => ({}));
      if (!passe.passe) return ir(ok, r.chave);
      const c = new URL(`https://${CENTRAL}/aparelho/passe`);
      c.searchParams.set('p', passe.passe); c.searchParams.set('para', url.hostname); c.searchParams.set('volta', f.get('volta') || '/');
      return ir(c, r.chave);
    }
    if (caminho === '/aparelho/ponte' && url.hostname === CENTRAL && ENDERECOS.includes(q.get('para'))) {
      const alvo = `https://${q.get('para')}`, chave = lerChave(request);
      const r = chave ? await rpc('aparelho_passe_novo', { p_chave: chave }).catch(() => ({})) : {};
      const d = new URL(r.passe ? '/aparelho/passe' : '/aparelho', alvo);
      if (r.passe) d.searchParams.set('p', r.passe);
      d.searchParams.set('volta', q.get('volta') || '/');
      const resp = ir(d);
      if (!r.passe) resp.headers.append('set-cookie', guardarLink(voltaSegura(q.get('volta'), alvo).href));
      return resp;
    }
    if (caminho === '/aparelho/passe') {
      const r = await rpc('aparelho_passe_usar', { p_passe: String(q.get('p') || '').slice(0, 80) });
      const para = q.get('para');
      if (url.hostname === CENTRAL && ENDERECOS.includes(para)) {      // veio de quem acabou de digitar o código: volta para lá
        const d = new URL('/aparelho/ok', `https://${para}`); d.searchParams.set('volta', q.get('volta') || '/');
        return ir(d, r.chave);
      }
      if (!r.ok) return telas.bloqueio('');
      const d = voltaSegura(q.get('volta'), url.origin); d.searchParams.set(MARCA, '1');
      return ir(d, r.chave);
    }
    if (caminho === '/aparelho/ok') {
      const chave = lerChave(request);
      const r = chave ? await rpc('aparelho_conferir', { p_chave: chave }) : {};
      if (!r.ok) return telas.bloqueio(chave ? '' : 'Este navegador não guardou a autorização. Saia da janela anônima, libere os cookies e peça um novo código ao TI.');
      let d = voltaSegura(q.get('volta'), url.origin);
      if (url.hostname === CENTRAL && d.pathname + d.search + d.hash === '/') d = lerLink(request) || d;
      return telas.pagina('✅ Aparelho autorizado', 'Este navegador agora abre os sistemas da Fox Pneus em qualquer internet.', null, 200,
        `<div class="ip" style="font-family:inherit;font-size:17px;word-break:break-word">${telas.esc(r.nome)}</div><p class="m" style="margin:16px 0 0">O login e a senha continuam iguais. Use sempre este mesmo navegador.</p><a class="bt" href="${telas.esc(d.href)}">Abrir o sistema</a>`);
    }
    return telas.bloqueio('');
  } catch {
    return telas.bloqueio('Não consegui conferir agora. Espere 1 minuto e tente de novo.');
  }
}
