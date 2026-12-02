// ligacoes-voip · Edge Function do Supabase (roda em São Paulo) · TI Fox Pneus, 02/12/2026
// O painel de telefonia da Brasil Digital (brasildigital.newave.cloud) não responde fora do Brasil, então o robô do
// GitHub (EUA) não alcança. Esta função roda no Supabase em São Paulo: entra no painel com o usuário e a senha
// (segredos NEWAVE_USUARIO e NEWAVE_SENHA, cadastrados no Supabase), pega as ligações RECEBIDAS de um dia e devolve.
// Só responde ao robô (chave de serviço do Supabase). Nunca grava nada.
//   GET /functions/v1/ligacoes-voip?dia=2026-12-01        (cabeçalho x-region: sa-east-1)

const BASE = "https://brasildigital.newave.cloud/api/v1";
const EMPRESA = Deno.env.get("NEWAVE_EMPRESA") ?? "3";
const DIAS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MESES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function papel(req: Request): string | null {
  const a = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  try {
    const p = JSON.parse(atob(a.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return p.role ?? null;
  } catch {
    return null;
  }
}

// O painel manda a data como o navegador escreve: "Wed Dec 02 2026 00:00:00 GMT-0300 (Horário Padrão de Brasília)"
function dataPainel(dia: string, hora: string): string {
  const [a, m, d] = dia.split("-").map(Number);
  const dt = new Date(Date.UTC(a, m - 1, d));
  return `${DIAS[dt.getUTCDay()]} ${MESES[m - 1]} ${String(d).padStart(2, "0")} ${a} ${hora} GMT-0300 (Horário Padrão de Brasília)`;
}

function acharToken(j: unknown): string | null {
  if (!j || typeof j !== "object") return null;
  const o = j as Record<string, unknown>;
  for (const k of ["token", "accessToken", "access_token", "jwt", "authToken"]) {
    if (typeof o[k] === "string" && (o[k] as string).length > 20) return o[k] as string;
  }
  for (const v of Object.values(o)) {
    const t = acharToken(v);
    if (t) return t;
  }
  return null;
}

async function entrar(): Promise<{ token: string; rota: string }> {
  const u = (Deno.env.get("NEWAVE_USUARIO") ?? "").trim();
  const s = (Deno.env.get("NEWAVE_SENHA") ?? "").trim();
  if (!u || !s) throw new Error("faltam os segredos NEWAVE_USUARIO e NEWAVE_SENHA no Supabase");
  const fixa = Deno.env.get("NEWAVE_ROTA_LOGIN");
  const rotas = fixa ? [fixa] : ["/login", "/auth/login", "/auth/signin", "/auth", "/session", "/sessions", "/users/login", "/user/login", "/authenticate"];
  const corpos = [{ username: u, password: s }, { email: u, password: s }, { login: u, password: s }, { user: u, password: s }];
  const tentou: string[] = [];
  for (const rota of rotas) {
    for (const corpo of corpos) {
      const r = await fetch(BASE + rota, {
        method: "POST",
        headers: { "content-type": "application/json", accept: "application/json, text/plain, */*" },
        body: JSON.stringify(corpo),
      });
      tentou.push(`${rota} ${Object.keys(corpo)[0]}: ${r.status}`);
      if (r.status === 404) break;                       // rota não existe: tenta a próxima
      if (!r.ok) continue;
      const t = acharToken(await r.json().catch(() => null));
      if (t) return { token: t, rota: `${rota} (${Object.keys(corpo)[0]})` };
    }
  }
  throw new Error("não consegui entrar no painel: " + tentou.join(" · "));
}

Deno.serve(async (req) => {
  const json = (o: unknown, status = 200) =>
    new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json" } });
  const enviada = (req.headers.get("authorization") ?? "").replace(/^Bearer\s+/i, "");
  const servico = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
  if (!(papel(req) === "service_role" || (servico && enviada === servico))) return json({ erro: "só o robô pode chamar" }, 403);
  const p = new URL(req.url).searchParams;
  const dia = p.get("dia") ?? "";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(dia)) return json({ erro: "dia=AAAA-MM-DD" }, 400);
  // O robô pode escolher o caminho e o jeito do pedido (para achar o certo sem colar o código de novo).
  // Só caminhos de relatório de chamadas (cdrs / reports / calls), sempre só leitura.
  const caminho = p.get("caminho") ?? Deno.env.get("NEWAVE_CAMINHO") ?? `/cdrs/${EMPRESA}/incoming`;
  const metodo = (p.get("metodo") ?? Deno.env.get("NEWAVE_METODO") ?? "GET").toUpperCase();
  const forma = p.get("forma") ?? "query";          // query | corpo | iso
  if (!/^\/(cdrs|reports?|calls?|relatorios?)(\/|$)/i.test(caminho) || !["GET", "POST"].includes(metodo)) {
    return json({ erro: "caminho ou método não permitido" }, 400);
  }
  try {
    const { token, rota } = await entrar();
    let ini = dataPainel(dia, "00:00:00"), fim = dataPainel(dia, "23:59:59");
    if (forma === "iso") { ini = `${dia}T00:00:00-03:00`; fim = `${dia}T23:59:59-03:00`; }
    const qs = `startsin=${encodeURIComponent(ini)}&endsin=${encodeURIComponent(fim)}`;
    const url = `${BASE}${caminho}` + (forma === "corpo" ? "" : `?${qs}`);
    const r = await fetch(url, {
      method: metodo,
      headers: { authorization: `Bearer ${token}`, accept: "application/json, text/plain, */*",
                 ...(metodo === "POST" ? { "content-type": "application/json" } : {}) },
      ...(metodo === "POST" ? { body: JSON.stringify(forma === "corpo" ? { startsin: ini, endsin: fim } : {}) } : {}),
    });
    if (!r.ok) {
      const t = (await r.text()).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim().slice(0, 160);
      return json({ erro: `relatório respondeu ${r.status}: ${t}`, rota_login: rota, caminho, metodo, forma }, 502);
    }
    const j = await r.json();
    const lista = Array.isArray(j) ? j : (j.data ?? j.rows ?? j.items ?? j.cdrs ?? j.records ?? j.result ?? []);
    return json({ dia, rota_login: rota, caminho, metodo, forma, total: lista.length,
                  chaves_resposta: Array.isArray(j) ? "lista" : Object.keys(j), ligacoes: lista });
  } catch (e) {
    return json({ erro: String((e as Error).message ?? e).slice(0, 600) }, 502);
  }
});
