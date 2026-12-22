-- 92 · Carteira de Clientes 2.0 · Pneus do cliente: MODELOS + começar do zero (TI, 22/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar a página nova.
--
-- 1) Modelos de pneu (a lista que o Caio passa): aparecem embaixo na janela "Pneus do cliente" e o vendedor clica para pôr no cliente.
--    Todo mundo logado lê; só o admin põe ou tira (pelo pneu do cabeçalho da coluna).
-- 2) Os pneus que já estavam nos clientes são apagados UMA vez só (TI: "vão ficar zerados").
--    Cópia guardada em carteira_truck_pneus_apagados_92 (só o admin pelo SQL Editor). Rodar de novo não apaga mais nada.

create table if not exists public.carteira_truck_pneus_modelos (
  medida    text primary key,
  por       uuid,
  por_nome  text,
  criado_em timestamptz not null default now()
);
alter table public.carteira_truck_pneus_modelos enable row level security;
drop policy if exists "carteira_truck_pneus_modelos: le" on public.carteira_truck_pneus_modelos;
create policy "carteira_truck_pneus_modelos: le" on public.carteira_truck_pneus_modelos for select to authenticated using (true);

-- Importar modelos (lista de medidas). Só o admin. Devolve quantos modelos novos.
create or replace function public.carteira_truck_modelos_importar(p_medidas jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa os modelos'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_pneus_modelos (medida, por, por_nome)
  select distinct x.med, auth.uid(), quem
  from (select replace(upper(regexp_replace(coalesce(m #>> '{}', ''), '\s+', '', 'g')), ',', '.') med
        from jsonb_array_elements(coalesce(p_medidas, '[]'::jsonb)) m) x
  where length(x.med) between 3 and 30
  on conflict (medida) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_modelos_importar(jsonb) from public, anon;
grant execute on function public.carteira_truck_modelos_importar(jsonb) to authenticated;

-- Tirar um modelo. Só o admin. Os pneus já postos nos clientes continuam.
create or replace function public.carteira_truck_modelo_tirar(p_medida text)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  if not public.eh_admin() then raise exception 'só o admin tira um modelo'; end if;
  delete from public.carteira_truck_pneus_modelos where medida = p_medida;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_modelo_tirar(text) from public, anon;
grant execute on function public.carteira_truck_modelo_tirar(text) to authenticated;

-- Começar do zero: apaga os pneus dos clientes UMA vez (guarda cópia antes)
do $$
begin
  if to_regclass('public.carteira_truck_pneus_apagados_92') is null then
    create table public.carteira_truck_pneus_apagados_92 as select * from public.carteira_truck_pneus;
    alter table public.carteira_truck_pneus_apagados_92 enable row level security;
    delete from public.carteira_truck_pneus;
  end if;
end $$;

notify pgrst, 'reload schema';
select 'ok' as carteira_truck_modelos,
       (select count(*) from public.carteira_truck_pneus) as pneus_nos_clientes,
       (select count(*) from public.carteira_truck_pneus_apagados_92) as copia_dos_apagados,
       (select count(*) from public.carteira_truck_pneus_modelos) as modelos;
