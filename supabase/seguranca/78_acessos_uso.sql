-- 78 · Acessos: último uso e quem está online (TI, 20/12/2026)
-- Enquanto a pessoa está com qualquer sistema aberto na tela, a página avisa o banco a cada 1 minuto (tema-comum.js).
-- Guarda só: quem, a hora e o nome da tela. Nada de cliente. Só o admin lê (página /admin/acessos).
-- Pode rodar duas vezes.

create table if not exists public.acessos_uso (
  id          uuid primary key references auth.users(id) on delete cascade,
  ultimo_uso  timestamptz not null default now(),
  tela        text
);
alter table public.acessos_uso enable row level security;   -- sem regra: ninguém lê direto, só pelas funções abaixo

-- Chamada pelas páginas (a pessoa logada avisa que está usando)
create or replace function public.registrar_uso(p_tela text default null)
returns void
language sql security definer
set search_path = public
as $$
  insert into public.acessos_uso (id, ultimo_uso, tela)
  select auth.uid(), now(), left(nullif(btrim(coalesce(p_tela, '')), ''), 60)
   where auth.uid() is not null
  on conflict (id) do update set ultimo_uso = excluded.ultimo_uso, tela = coalesce(excluded.tela, public.acessos_uso.tela);
$$;
revoke execute on function public.registrar_uso(text) from public, anon;
grant  execute on function public.registrar_uso(text) to authenticated;

-- Só o admin: último uso e tela de cada pessoa (online = último uso há menos de 3 minutos, conta feita na página)
create or replace function public.admin_acessos_uso()
returns table (id uuid, ultimo_uso timestamptz, tela text)
language plpgsql stable security definer
set search_path = public
as $$
begin
  if not public.eh_admin() then
    raise exception 'Só o administrador.' using errcode = '42501';
  end if;
  return query select u.id, u.ultimo_uso, u.tela from public.acessos_uso u;
end;
$$;
revoke execute on function public.admin_acessos_uso() from public, anon;
grant  execute on function public.admin_acessos_uso() to authenticated;

notify pgrst, 'reload schema';

select 'ok: último uso e online prontos' as acessos_uso, (select count(*) from public.acessos_uso) as pessoas_com_uso;
