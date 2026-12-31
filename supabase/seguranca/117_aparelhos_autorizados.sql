-- ════════════════════════════════════════════════════════════════════════
-- 117 · 📱 Aparelhos autorizados (TI, 31/12/2026)
-- Celular ou notebook que pode abrir os sistemas FORA das internets liberadas (a trava por IP das lojas não muda).
-- O admin gera um código no 🔐 Acessos (vale 1 vez, vence em 30 minutos), a pessoa digita no aparelho e aquele navegador fica
-- autorizado até o admin bloquear ou o prazo vencer. O login e a senha dos sistemas continuam iguais.
-- Guarda só a impressão (hash) do código e da autorização, nunca eles mesmos. Ninguém lê as tabelas direto: só pelas funções.
-- Rodar ANTES de publicar. Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

create table if not exists public.aparelhos (
  id            uuid primary key default gen_random_uuid(),
  nome          text not null,
  dono          text not null default '',
  dias          int,                       -- prazo escolhido (vazio = sem prazo)
  codigo_hash   text unique,
  codigo_vence  timestamptz,
  navegador     text,
  autorizado_em timestamptz,
  vale_ate      timestamptz,
  ultimo_uso    timestamptz,
  bloqueado_em  timestamptz,
  criado_em     timestamptz not null default now(),
  criado_por    uuid
);
-- Uma autorização por endereço (foxnet-intranet, fox-descontos, fox-resultados…) do mesmo aparelho
create table if not exists public.aparelhos_chaves (
  chave_hash   text primary key,
  aparelho_id  uuid not null references public.aparelhos(id) on delete cascade,
  criada_em    timestamptz not null default now(),
  renovada_em  timestamptz not null default now()
);
create index if not exists aparelhos_chaves_aparelho_idx on public.aparelhos_chaves (aparelho_id);
-- Passagem de um endereço para o outro: 1 uso, 2 minutos
create table if not exists public.aparelhos_passes (
  passe_hash   text primary key,
  aparelho_id  uuid not null references public.aparelhos(id) on delete cascade,
  vence        timestamptz not null
);
-- Códigos errados por internet (trava de tentativas)
create table if not exists public.aparelhos_erros (
  ip      text not null,
  quando  timestamptz not null default now()
);
create index if not exists aparelhos_erros_idx on public.aparelhos_erros (ip, quando);

alter table public.aparelhos        enable row level security;   -- sem regra de propósito: só pelas funções abaixo
alter table public.aparelhos_chaves enable row level security;
alter table public.aparelhos_passes enable row level security;
alter table public.aparelhos_erros  enable row level security;
revoke all on public.aparelhos, public.aparelhos_chaves, public.aparelhos_passes, public.aparelhos_erros from anon, authenticated;

-- ── Peças internas ──
create or replace function public.aparelho_hash(p text) returns text
language sql immutable set search_path = public
as $$ select encode(sha256(convert_to(coalesce(p, ''), 'UTF8')), 'hex') $$;

create or replace function public.aparelho_sorteio() returns text   -- 64 letras sorteadas
language sql volatile set search_path = public
as $$ select public.aparelho_hash(gen_random_uuid()::text || gen_random_uuid()::text) $$;

create or replace function public.aparelho_valendo(a public.aparelhos) returns boolean
language sql stable set search_path = public
as $$ select a.autorizado_em is not null and a.bloqueado_em is null and (a.vale_ate is null or a.vale_ate > now()) $$;

create or replace function public.aparelho_codigo_novo(p_id uuid) returns text
language plpgsql volatile set search_path = public
as $$
declare
  letras constant text := '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';   -- sem 0/O e 1/I
  b bytea := decode(public.aparelho_sorteio(), 'hex');
  c text := '';
begin
  for i in 0..7 loop c := c || substr(letras, (get_byte(b, i) & 31) + 1, 1); end loop;
  update public.aparelhos set codigo_hash = public.aparelho_hash(c), codigo_vence = now() + interval '30 minutes' where id = p_id;
  return substr(c, 1, 4) || '-' || substr(c, 5, 4);
end $$;

create or replace function public.aparelho_chave_nova(p_id uuid) returns text
language plpgsql volatile set search_path = public
as $$
declare k text := public.aparelho_sorteio();
begin
  insert into public.aparelhos_chaves (chave_hash, aparelho_id) values (public.aparelho_hash(k), p_id);
  return k;
end $$;

revoke execute on function public.aparelho_hash(text), public.aparelho_sorteio(), public.aparelho_valendo(public.aparelhos),
  public.aparelho_codigo_novo(uuid), public.aparelho_chave_nova(uuid) from public, anon, authenticated;

-- ── Só o admin (página 🔐 Acessos) ──
create or replace function public.admin_aparelhos()
returns table (id uuid, nome text, dono text, dias int, navegador text, situacao text, codigo_vence timestamptz,
               autorizado_em timestamptz, vale_ate timestamptz, ultimo_uso timestamptz, criado_em timestamptz)
language plpgsql stable security definer set search_path = public
as $$
begin
  if not public.eh_admin() then raise exception 'Só o administrador.' using errcode = '42501'; end if;
  return query
  select a.id, a.nome, a.dono, a.dias, a.navegador,
         case when a.codigo_hash is not null and a.codigo_vence > now() then 'esperando'
              when a.bloqueado_em is not null then 'bloqueado'
              when a.autorizado_em is null then 'codigo_vencido'
              when a.vale_ate is not null and a.vale_ate <= now() then 'vencido'
              else 'autorizado' end,
         a.codigo_vence, a.autorizado_em, a.vale_ate, a.ultimo_uso, a.criado_em
    from public.aparelhos a order by a.criado_em desc;
end $$;

create or replace function public.admin_aparelho_novo(p_nome text, p_dono text, p_dias int default null)
returns text
language plpgsql security definer set search_path = public
as $$
declare v uuid;
begin
  if not public.eh_admin() then raise exception 'Só o administrador.' using errcode = '42501'; end if;
  if btrim(coalesce(p_nome, '')) = '' then raise exception 'Escreva o nome do aparelho.'; end if;
  if btrim(coalesce(p_dono, '')) = '' then raise exception 'Escreva de quem é o aparelho.'; end if;
  if p_dias is not null and p_dias not between 1 and 3650 then raise exception 'Prazo inválido.'; end if;
  insert into public.aparelhos (nome, dono, dias, criado_por)
  values (left(btrim(p_nome), 60), left(btrim(p_dono), 80), p_dias, auth.uid()) returning id into v;
  return public.aparelho_codigo_novo(v);
end $$;

-- Código novo para o mesmo aparelho (trocou de navegador, limpou os dados, código venceu ou foi bloqueado)
create or replace function public.admin_aparelho_codigo(p_id uuid)
returns text
language plpgsql security definer set search_path = public
as $$
begin
  if not public.eh_admin() then raise exception 'Só o administrador.' using errcode = '42501'; end if;
  if not exists (select 1 from public.aparelhos where id = p_id) then raise exception 'Aparelho não encontrado.'; end if;
  return public.aparelho_codigo_novo(p_id);
end $$;

-- Bloquear (ou cancelar o código): quem nunca foi autorizado sai da lista
create or replace function public.admin_aparelho_bloquear(p_id uuid)
returns void
language plpgsql security definer set search_path = public
as $$
begin
  if not public.eh_admin() then raise exception 'Só o administrador.' using errcode = '42501'; end if;
  delete from public.aparelhos where id = p_id and autorizado_em is null;
  update public.aparelhos set bloqueado_em = coalesce(bloqueado_em, now()), codigo_hash = null, codigo_vence = null where id = p_id;
  delete from public.aparelhos_chaves where aparelho_id = p_id;
  delete from public.aparelhos_passes where aparelho_id = p_id;
end $$;

-- ── Chamadas pela trava do site (middleware.js), sem login: cada uma só funciona com o código ou a chave certa ──
create or replace function public.aparelho_autorizar(p_codigo text, p_navegador text default null, p_ip text default null)
returns jsonb
language plpgsql security definer set search_path = public
as $$
declare
  c text := upper(regexp_replace(coalesce(p_codigo, ''), '[^0-9A-Za-z]', '', 'g'));
  quem text := left(coalesce(p_ip, ''), 60);
  v uuid;
begin
  delete from public.aparelhos_erros where quando < now() - interval '1 day';
  if (select count(*) from public.aparelhos_erros where ip = quem and quando > now() - interval '15 minutes') >= 5 then
    return jsonb_build_object('ok', false, 'erro', 'travado');
  end if;
  update public.aparelhos
     set codigo_hash = null, codigo_vence = null, bloqueado_em = null, autorizado_em = now(), ultimo_uso = now(),
         vale_ate = case when dias is null then null else now() + make_interval(days => dias) end,
         navegador = left(p_navegador, 60)
   where length(c) = 8 and codigo_hash = public.aparelho_hash(c) and codigo_vence > now()
  returning id into v;
  if v is null then
    insert into public.aparelhos_erros (ip) values (quem);
    return jsonb_build_object('ok', false, 'erro', 'codigo');
  end if;
  delete from public.aparelhos_chaves where aparelho_id = v;   -- código novo: o navegador antigo deste aparelho deixa de valer
  delete from public.aparelhos_passes where aparelho_id = v;
  return jsonb_build_object('ok', true, 'chave', public.aparelho_chave_nova(v));
end $$;

create or replace function public.aparelho_conferir(p_chave text, p_renovar boolean default false)
returns jsonb
language plpgsql security definer set search_path = public
as $$
declare a public.aparelhos; r boolean := false;
begin
  select x.* into a from public.aparelhos_chaves k join public.aparelhos x on x.id = k.aparelho_id
   where k.chave_hash = public.aparelho_hash(p_chave);
  if a.id is null or not public.aparelho_valendo(a) then return jsonb_build_object('ok', false); end if;
  update public.aparelhos set ultimo_uso = now() where id = a.id and (ultimo_uso is null or ultimo_uso < now() - interval '5 minutes');
  if p_renovar then   -- o navegador apaga a autorização em ~13 meses: renovada a cada 30 dias de uso
    update public.aparelhos_chaves set renovada_em = now()
     where chave_hash = public.aparelho_hash(p_chave) and renovada_em < now() - interval '30 days';
    r := found;
  end if;
  return jsonb_build_object('ok', true, 'nome', a.nome, 'renovar', r);
end $$;

create or replace function public.aparelho_passe_novo(p_chave text)
returns jsonb
language plpgsql security definer set search_path = public
as $$
declare a public.aparelhos; s text;
begin
  delete from public.aparelhos_passes where vence < now();
  select x.* into a from public.aparelhos_chaves k join public.aparelhos x on x.id = k.aparelho_id
   where k.chave_hash = public.aparelho_hash(p_chave);
  if a.id is null or not public.aparelho_valendo(a) then return jsonb_build_object('ok', false); end if;
  s := public.aparelho_sorteio();
  insert into public.aparelhos_passes (passe_hash, aparelho_id, vence) values (public.aparelho_hash(s), a.id, now() + interval '2 minutes');
  return jsonb_build_object('ok', true, 'passe', s);
end $$;

create or replace function public.aparelho_passe_usar(p_passe text)
returns jsonb
language plpgsql security definer set search_path = public
as $$
declare v uuid; a public.aparelhos;
begin
  delete from public.aparelhos_passes where passe_hash = public.aparelho_hash(p_passe) and vence > now() returning aparelho_id into v;
  select * into a from public.aparelhos where id = v;
  if a.id is null or not public.aparelho_valendo(a) then return jsonb_build_object('ok', false); end if;
  return jsonb_build_object('ok', true, 'chave', public.aparelho_chave_nova(v));
end $$;

revoke execute on function public.admin_aparelhos(), public.admin_aparelho_novo(text, text, int), public.admin_aparelho_codigo(uuid),
  public.admin_aparelho_bloquear(uuid) from public, anon;
grant execute on function public.admin_aparelhos(), public.admin_aparelho_novo(text, text, int), public.admin_aparelho_codigo(uuid),
  public.admin_aparelho_bloquear(uuid) to authenticated;
revoke execute on function public.aparelho_autorizar(text, text, text), public.aparelho_conferir(text, boolean),
  public.aparelho_passe_novo(text), public.aparelho_passe_usar(text) from public;
grant execute on function public.aparelho_autorizar(text, text, text), public.aparelho_conferir(text, boolean),
  public.aparelho_passe_novo(text), public.aparelho_passe_usar(text) to anon, authenticated;

notify pgrst, 'reload schema';

select 'ok: aparelhos autorizados prontos' as aparelhos_autorizados, (select count(*) from public.aparelhos) as aparelhos;
