-- ════════════════════════════════════════════════════════════════════════
-- 91 · Tirar da carteira pelo STATUS do cliente (TI, 22/12/2026)
-- O vendedor escolhe "Tirar da carteira" no status e escreve o motivo; o pedido vai para a Bel (gerente do Truck).
-- A Bel confirma (vai tirar no Movere) ou recusa (o cliente volta ao status que tinha). O cliente só sai da carteira
-- quando o Movere confirmar. Se 2 dias depois da confirmação o cliente continua com o vendedor no Movere, a Bel vê o aviso
-- e escolhe: Continuar (avisa de novo em mais 2 dias) ou Desistir (o cliente fica na carteira). Tudo no histórico.
-- Rodar DEPOIS do 85 e do 88. Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

alter table public.carteira_truck_retiradas add column if not exists prazo_desde timestamptz;   -- começo da contagem dos 2 dias
alter table public.carteira_truck_retiradas drop constraint if exists carteira_truck_retiradas_situacao_check;
alter table public.carteira_truck_retiradas add constraint carteira_truck_retiradas_situacao_check
  check (situacao in ('aguardando', 'concluido', 'recusado', 'desistido'));

-- Bel: depois do aviso dos 2 dias, continuar (ainda vai tirar no Movere) ou desistir (o cliente fica na carteira)
create or replace function public.carteira_truck_retirar_decidir(p_id bigint, p_continuar boolean)
returns public.carteira_truck_retiradas language plpgsql security definer set search_path = public as $$
declare r public.carteira_truck_retiradas; quem text;
begin
  if not public.ve_carteira_truck_tudo() then raise exception 'só a gerente do Truck decide'; end if;
  select * into r from public.carteira_truck_retiradas where id = p_id for update;
  if not found then raise exception 'pedido não encontrado'; end if;
  if r.situacao <> 'concluido' or coalesce(r.movere, '') = 'ok' then raise exception 'este pedido não está esperando o Movere'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  if p_continuar then
    update public.carteira_truck_retiradas set movere = null, movere_em = null, prazo_desde = now() where id = p_id returning * into r;
    insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
    values (r.cod_cliente, auth.uid(), quem, 'retirada', 'Tirar da carteira: a gerente vai continuar (o cliente ainda está com o vendedor no Movere)');
  else
    update public.carteira_truck_retiradas set situacao = 'desistido', resp_por = auth.uid(), resp_por_nome = quem, visto_vendedor = false
     where id = p_id returning * into r;
    insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
    values (r.cod_cliente, auth.uid(), quem, 'retirada', 'Tirar da carteira: a gerente desistiu; o cliente continua na carteira');
  end if;
  return r;
end $$;
revoke execute on function public.carteira_truck_retirar_decidir(bigint, boolean) from public, anon;
grant execute on function public.carteira_truck_retirar_decidir(bigint, boolean) to authenticated;

notify pgrst, 'reload schema';

select 'ok' as truck_retirar_91,
       (select count(*) from public.carteira_truck_retiradas where situacao = 'aguardando') as pedidos_esperando,
       (select count(*) from public.carteira_truck_retiradas where situacao = 'concluido' and coalesce(movere, '') <> 'ok') as esperando_o_movere;
