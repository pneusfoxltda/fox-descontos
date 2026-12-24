-- 99 · Carteira de Clientes 2.0 · aviso "API × rotina 718" (TI, 24/12/2026)
-- No fim de cada volta do cadastro, o robô confere na rotina 718 do vendedor os clientes que a API do Movere não mostrou
-- mais com um vendedor do Truck no Vendedor 1:
--   · não está na 718 → sai da carteira (o histórico fica)
--   · ainda está na 718 → NÃO sai e vira um aviso nesta tabela, que aparece no topo da carteira só para os supervisores
--     do Truck e o admin (ve_carteira_truck_tudo). "✔ OK" dispensa o aviso; quando a API e a 718 baterem, o robô apaga.
-- Quem grava: só o robô (chave de serviço). Pode rodar duas vezes.

create table if not exists public.carteira_truck_alerta_718 (
  cod_cliente  bigint primary key,
  vendedor_cod text,
  cliente_nome text,
  visto_em     timestamptz not null default now(),
  ok_em        timestamptz,
  ok_por_nome  text
);

alter table public.carteira_truck_alerta_718 enable row level security;

drop policy if exists "carteira_truck_alerta_718: le" on public.carteira_truck_alerta_718;
create policy "carteira_truck_alerta_718: le" on public.carteira_truck_alerta_718 for select to authenticated
  using ((select public.ve_carteira_truck_tudo()));

revoke all on public.carteira_truck_alerta_718 from anon;
grant select on public.carteira_truck_alerta_718 to authenticated;

-- ✔ OK: só supervisores do Truck e admin
create or replace function public.carteira_truck_alerta_718_ok(p_cod bigint)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.ve_carteira_truck_tudo() then raise exception 'só os supervisores do Truck e o admin dispensam este aviso'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck_alerta_718 set ok_em = now(), ok_por_nome = quem where cod_cliente = p_cod and ok_em is null;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_alerta_718_ok(bigint) from public, anon;
grant execute on function public.carteira_truck_alerta_718_ok(bigint) to authenticated;

select 'ok' as sql_99, (select count(*) from public.carteira_truck_alerta_718) as avisos;
