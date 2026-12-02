-- 43 · Acessos e senhas sem depender do e-mail do Supabase (TI, 02/12/2026)
-- O e-mail gratuito do Supabase não chega para a equipe, então o "esqueci a senha" por e-mail não funcionava.
-- Agora o ADMIN define a senha de uma pessoa direto no /admin (ou no App de descontos):
--   · admin_definir_senha(id, senha, trocar): grava a senha nova; com trocar = true a pessoa é obrigada a criar
--     a própria senha no próximo acesso (em qualquer tela de login). Desconecta a pessoa dos outros aparelhos.
--   · admin_acessos(): lista de todos os acessos com o último login (só o admin).
--   · acessos_log: quem mudou a senha de quem e quando (NUNCA a senha). Só o admin lê.
-- Quem já tem senha própria continua entrando com ela (nada muda para essas pessoas).
-- Pode rodar duas vezes.

create extension if not exists pgcrypto with schema extensions;

create table if not exists public.acessos_log (
  id        bigserial primary key,
  quando    timestamptz not null default now(),
  quem      uuid,                 -- admin que fez
  para      uuid,                 -- pessoa
  acao      text not null         -- 'senha_definida' | 'senha_definida_provisoria'
);
alter table public.acessos_log enable row level security;
drop policy if exists acessos_log_admin on public.acessos_log;
create policy acessos_log_admin on public.acessos_log for select to authenticated using (public.eh_admin());
revoke all on public.acessos_log from anon;

create or replace function public.admin_definir_senha(p_id uuid, p_senha text, p_trocar boolean default true)
returns text
language plpgsql security definer
set search_path = public, extensions, auth
as $$
begin
  if not public.eh_admin() then
    raise exception 'Só o administrador pode definir senha.' using errcode = '42501';
  end if;
  if p_senha is null or length(p_senha) < 8 then
    raise exception 'A senha precisa ter pelo menos 8 caracteres.' using errcode = '22023';
  end if;
  if not exists (select 1 from auth.users where id = p_id) then
    raise exception 'Pessoa não encontrada.' using errcode = 'P0002';
  end if;
  update auth.users
     set encrypted_password = extensions.crypt(p_senha, extensions.gen_salt('bf')),
         email_confirmed_at = coalesce(email_confirmed_at, now()),
         updated_at = now()
   where id = p_id;
  -- tira a pessoa dos outros aparelhos (ela entra de novo com a senha nova)
  delete from auth.refresh_tokens where user_id::text = p_id::text;
  begin
    delete from auth.sessions where user_id = p_id;
  exception when undefined_table then null;
  end;
  update public.perfis set trocar_senha = coalesce(p_trocar, true) where id = p_id;
  insert into public.acessos_log (quem, para, acao)
  values (auth.uid(), p_id, case when coalesce(p_trocar, true) then 'senha_definida_provisoria' else 'senha_definida' end);
  return 'ok';
end;
$$;
revoke execute on function public.admin_definir_senha(uuid, text, boolean) from public, anon;
grant  execute on function public.admin_definir_senha(uuid, text, boolean) to authenticated;

create or replace function public.admin_acessos()
returns table (id uuid, nome text, email text, funcoes text[], papel_ligacoes text, loja text, ativo boolean,
               trocar_senha boolean, ultimo_acesso timestamptz, criado_em timestamptz, senha_mudada_em timestamptz)
language plpgsql stable security definer
set search_path = public, auth
as $$
begin
  if not public.eh_admin() then
    raise exception 'Só o administrador.' using errcode = '42501';
  end if;
  return query
    select p.id, p.nome, p.email, p.funcoes,
           (to_jsonb(p) ->> 'papel_ligacoes')::text, p.loja, p.ativo,
           coalesce((to_jsonb(p) ->> 'trocar_senha')::boolean, false),
           u.last_sign_in_at, coalesce(u.created_at, p.criado_em),
           (select max(l.quando) from public.acessos_log l where l.para = p.id)
      from public.perfis p
      left join auth.users u on u.id = p.id
     order by p.nome;
end;
$$;
revoke execute on function public.admin_acessos() from public, anon;
grant  execute on function public.admin_acessos() to authenticated;

notify pgrst, 'reload schema';

-- Conferência: quantos acessos, quantos ativos, quantos aguardando criar a senha
select count(*) as acessos, count(*) filter (where ativo) as ativos, count(*) filter (where trocar_senha) as aguardando_senha_nova
  from public.perfis;
