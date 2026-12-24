-- 101 · Carteira de Clientes 2.0 · cliente que saiu da carteira só para o supervisor (TI, 24/12/2026)
-- Quando o robô tira um cliente da carteira (sumiu da API e da rotina 718 do vendedor), ele NÃO é apagado: fica com na_carteira = false
-- e o histórico continua guardado. Agora o antigo dono não lê mais esse cliente nem o histórico dele; o supervisor do Truck e o admin
-- continuam lendo (acham pela busca da carteira). Se um dia ele for para outro vendedor do Truck, o robô põe na_carteira = true com o
-- vendedor novo e só esse vendedor (e o supervisor/admin) vê o cliente, com todo o histórico.
-- Só troca as regras de leitura do vendedor (acrescenta "e o cliente está na carteira"). Pode rodar duas vezes.

drop policy if exists "carteira_truck: le" on public.carteira_truck;
create policy "carteira_truck: le" on public.carteira_truck for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or (vendedor_cod = (select public.meu_cod_truck()) and na_carteira));

drop policy if exists "carteira_truck_hist: le" on public.carteira_truck_hist;
create policy "carteira_truck_hist: le" on public.carteira_truck_hist for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_hist.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck()) and c.na_carteira));

drop policy if exists "carteira_truck_compras: le" on public.carteira_truck_compras;
create policy "carteira_truck_compras: le" on public.carteira_truck_compras for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_compras.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck()) and c.na_carteira));

drop policy if exists "carteira_truck_orcamentos: le" on public.carteira_truck_orcamentos;
create policy "carteira_truck_orcamentos: le" on public.carteira_truck_orcamentos for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_orcamentos.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck()) and c.na_carteira));

drop policy if exists "carteira_truck_pneus: le" on public.carteira_truck_pneus;
create policy "carteira_truck_pneus: le" on public.carteira_truck_pneus for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_pneus.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck()) and c.na_carteira));

select 'ok' as sql_101, (select count(*) from public.carteira_truck where not na_carteira and cod_cliente > 0) as clientes_fora_da_carteira;
