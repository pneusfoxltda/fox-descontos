-- 45 · Interruptor "📞 Cotações do televendas vão para as Ligações: Sim / Não" (TI, 03/12/2026)
-- Desde 01/12/2026 as cotações do televendas (as que têm o Operador Telemarketing preenchido no Movere)
-- NÃO entram nas Ligações. Com este interruptor o admin muda isso no /admin, sem mexer no código:
--   · Não (padrão): fica como hoje, só cotações das lojas e ligações não atendidas.
--   · Sim: na próxima rodada do robô voltam a entrar as cotações do televendas a partir de ONTEM
--     (divididas entre os vendedores da loja, como antes de 01/12). As que já saíram não voltam.
-- Só o admin lê e muda; o robô lê com a chave de serviço. Pode rodar duas vezes.

create table if not exists public.ligacoes_config (
  chave      text primary key,
  ligado     boolean not null default false,
  desde      date,                 -- a partir de que dia de cotação vale (quando ligado)
  mudado_em  timestamptz not null default now(),
  mudado_por uuid
);
alter table public.ligacoes_config enable row level security;
drop policy if exists ligacoes_config_admin on public.ligacoes_config;
create policy ligacoes_config_admin on public.ligacoes_config for select to authenticated using (public.eh_admin());
revoke all on public.ligacoes_config from anon;

insert into public.ligacoes_config (chave, ligado) values ('televendas_nas_ligacoes', false)
on conflict (chave) do nothing;

create or replace function public.admin_televendas_ligacoes(p_sim boolean)
returns text
language plpgsql security definer
set search_path = public
as $$
begin
  if not public.eh_admin() then
    raise exception 'Só o administrador.' using errcode = '42501';
  end if;
  insert into public.ligacoes_config (chave, ligado, desde, mudado_em, mudado_por)
  values ('televendas_nas_ligacoes', coalesce(p_sim, false),
          case when p_sim then (now() at time zone 'America/Porto_Velho')::date - 1 end, now(), auth.uid())
  on conflict (chave) do update
     set ligado = excluded.ligado,
         -- ligar de novo quando já estava ligado não muda o "desde"
         desde = case when excluded.ligado and ligacoes_config.ligado then ligacoes_config.desde else excluded.desde end,
         mudado_em = now(), mudado_por = auth.uid();
  return 'ok';
end;
$$;
revoke execute on function public.admin_televendas_ligacoes(boolean) from public, anon;
grant  execute on function public.admin_televendas_ligacoes(boolean) to authenticated;

notify pgrst, 'reload schema';

select chave, case when ligado then 'Sim' else 'Não' end as televendas_nas_ligacoes, desde from public.ligacoes_config;
