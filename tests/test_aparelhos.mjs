// 📱 Aparelhos autorizados: a trava (middleware.js + aparelhos.js) com um banco de mentira. Rodar: node tests/test_aparelhos.mjs
import assert from 'node:assert/strict';
import middleware from '../middleware.js';
import { esquecer, voltaSegura, nomeNavegador, lerLink } from '../aparelhos.js';

process.env.FOXNET_IPS_LIBERADOS = '10.0.0.1';
let chamadas = [], fora = false, valendo = new Set(), passes = new Map(), n = 0;
const nova = () => { const k = (++n).toString(16).padStart(64, '0'); valendo.add(k); return k; };
globalThis.fetch = async (url, o) => {
  const f = url.split('/').pop(), a = JSON.parse(o.body); chamadas.push(f);
  if (fora) throw new Error('fora');
  const r = {
    aparelho_autorizar: () => a.p_codigo === '7KQM-4XRT' ? { ok: true, chave: nova() } : { ok: false, erro: 'codigo' },
    aparelho_conferir: () => ({ ok: valendo.has(a.p_chave), nome: 'Teste <b>' }),
    aparelho_passe_novo: () => { if (!valendo.has(a.p_chave)) return { ok: false }; const p = 'p' + ++n; passes.set(p, 1); return { ok: true, passe: p }; },
    aparelho_passe_usar: () => passes.delete(a.p_passe) ? { ok: true, chave: nova() } : { ok: false },
  }[f]();
  return new Response(JSON.stringify(r));
};
const pedir = (url, { ip = '99.9.9.9', chave, dest = 'document', post, origin } = {}) => middleware(new Request(url, {
  method: post ? 'POST' : 'GET', body: post && new URLSearchParams(post),
  headers: { 'x-real-ip': ip, accept: dest === 'document' ? 'text/html' : '*/*', 'sec-fetch-dest': dest, ...(chave ? { cookie: 'x=1; __Host-fox_aparelho=' + chave } : {}), ...(origin ? { origin } : {}) } }));
const loc = (r) => r.headers.get('location'), passou = (r) => r.headers.has('x-middleware-next') || r.headers.has('x-middleware-rewrite');
const D = 'https://fox-descontos.vercel.app', R = 'https://fox-resultados.vercel.app', C = 'https://foxnet-intranet.vercel.app';

// Loja (IP liberado): passa sem perguntar nada ao banco, mesmo com o banco fora
fora = true;
for (const u of [D + '/', R + '/varejo', C + '/', D + '/consulta.html']) assert.ok(passou(await pedir(u, { ip: '10.0.0.1' })), u);
assert.equal(chamadas.length, 0); fora = false;
// Lista vazia = nada bloqueado (como sempre)
process.env.FOXNET_IPS_LIBERADOS = ''; assert.ok(passou(await pedir(D + '/'))); process.env.FOXNET_IPS_LIBERADOS = '10.0.0.1';
// Fora, sem chave: arquivo = 403; página na CENTRAL = tela com o código; página em outro endereço = vai à CENTRAL
assert.equal((await pedir(D + '/tema-comum.js', { dest: 'script' })).status, 403);
let r = await pedir(C + '/'); assert.equal(r.status, 403); assert.match(await r.text(), /Recebeu um código do TI/);
r = await pedir(R + '/varejo?x=1'); assert.equal(r.status, 303); assert.equal(loc(r), C + '/aparelho/ponte?para=fox-resultados.vercel.app&volta=%2Fvarejo%3Fx%3D1');
r = await pedir(loc(r)); assert.equal(loc(r), R + '/aparelho?volta=%2Fvarejo%3Fx%3D1');
r = await pedir(loc(r)); assert.equal(r.status, 403); assert.match(await r.text(), /value="\/varejo\?x=1"/);
// Código errado; de outro site; certo (na CENTRAL)
r = await pedir(C + '/aparelho', { post: { codigo: 'ERRADO', volta: '/' } }); assert.match(await r.text(), /Código errado ou vencido/);
chamadas = []; r = await pedir(C + '/aparelho', { post: { codigo: '7KQM-4XRT' }, origin: 'https://mal.example' }); assert.equal(chamadas.length, 0); assert.ok(!r.headers.get('set-cookie'));
r = await pedir(C + '/aparelho', { post: { codigo: '7KQM-4XRT', volta: '/' }, origin: C });
const ck = r.headers.get('set-cookie'); assert.match(ck, /Secure; HttpOnly; SameSite=Lax/); const chaveC = ck.match(/=([0-9a-f]{64});/)[1];
r = await pedir(loc(r), { chave: chaveC }); const h = await r.text(); assert.match(h, /Aparelho autorizado/); assert.ok(h.includes('Teste &lt;b&gt;'));
assert.ok(passou(await pedir(C + '/', { chave: chaveC })));
// Outro endereço abre pela ponte, sem código de novo; o passe não vale 2 vezes
r = await pedir(loc(await pedir(R + '/varejo')), { chave: chaveC }); const comPasse = loc(r); assert.match(comPasse, /^https:\/\/fox-resultados\.vercel\.app\/aparelho\/passe\?p=/);
r = await pedir(comPasse); const chaveR = r.headers.get('set-cookie').match(/=([0-9a-f]{64});/)[1]; assert.equal(loc(r), R + '/varejo?_ap=1');
assert.equal(loc(await pedir(loc(r), { chave: chaveR })), R + '/varejo');
assert.ok(passou(await pedir(R + '/varejo', { chave: chaveR })));
assert.equal((await pedir(comPasse)).status, 403);
assert.equal((await pedir(R + '/varejo?_ap=1')).status, 403, 'sem cookies não fica indo e voltando');
// Ponte só para os nossos endereços; volta nunca sai do site
assert.equal((await pedir(C + '/aparelho/ponte?para=mal.example&volta=/', { chave: chaveC })).status, 403);
for (const v of ['//mal.example', 'https://mal.example/x', '/\\mal.example', 'javascript:alert(1)', '/aparelho/ok']) assert.equal(voltaSegura(v, D).href, D + '/', v);
// Bloqueado: vale depois do minuto guardado
valendo.delete(chaveR); assert.ok(passou(await pedir(R + '/varejo', { chave: chaveR }))); esquecer(); assert.equal((await pedir(R + '/varejo', { chave: chaveR })).status, 303);
// Banco fora: aparelho novo na memória vê "não consegui conferir"; não abre
fora = true; esquecer(); assert.equal((await pedir(C + '/', { chave: chaveC })).status, 503); fora = false;
// Chave inventada ou torta não entra
assert.equal((await pedir(C + '/', { chave: 'f'.repeat(64) })).status, 403); assert.equal((await pedir(C + '/', { chave: 'abc' })).status, 403);
// Volta para o 1º link: abriu o /atacado bloqueado e digitou o código pelo link da mensagem (CENTRAL/aparelho)
r = await pedir(C + '/aparelho/ponte?para=fox-resultados.vercel.app&volta=%2Fatacado');
const link = r.headers.get('set-cookie').split(';')[0], comLink = (c) => ({ headers: new Headers({ cookie: c }) });
assert.equal(lerLink(comLink(link)).href, R + '/atacado');
const okCom = async (volta, c) => /class="bt" href="([^"]*)"/.exec(await (await middleware(new Request(C + '/aparelho/ok?volta=' + volta, { headers: { 'x-real-ip': '99.9.9.9', cookie: `${c}; __Host-fox_aparelho=${chaveC}` } }))).text())[1];
assert.equal(await okCom('%2F', link), R + '/atacado');
assert.equal(await okCom('%2Fadmin%2Facessos', link), C + '/admin/acessos', 'digitou na própria tela de bloqueio: vale ela');
assert.equal(await okCom('%2F%23%2Fsetor', link), C + '/#/setor', 'link com #');
for (const l of ['https://fox-descontos.vercel.app/ligacoes.html', 'https://fox-descontos.vercel.app/descontos', 'https://carteira-fox-truck.vercel.app/', 'https://carteira-fox-atacado.vercel.app/',
  R + '/', R + '/televendas', R + '/truck', R + '/mercado?loja=1&mes=2', C + '/admin/monitor']) {
  const u = new URL(l), h = await pedir(u.hostname === new URL(C).hostname ? l : `${C}/aparelho/ponte?para=${u.hostname}&volta=${encodeURIComponent(u.pathname + u.search)}`);
  assert.equal(lerLink(comLink(h.headers.get('set-cookie').split(';')[0])).href, l);
}
for (const mau of ['https://mal.example/x', 'http://fox-resultados.vercel.app/', 'javascript:alert(1)', C + '/aparelho/ponte']) assert.equal(await okCom('%2F', '__Host-fox_link=' + encodeURIComponent(mau)), C + '/', mau);
assert.match((await pedir(C + '/admin/acessos')).headers.get('set-cookie'), /fox_link=https%3A%2F%2Ffoxnet-intranet/);
assert.equal(nomeNavegador('Mozilla/5.0 (Windows NT 10.0) AppleWebKit Chrome/140 Safari Edg/140'), 'Edge · Windows');
assert.equal((await pedir(D + '/meu-ip')).status, 200);
console.log('ok: aparelhos autorizados');
