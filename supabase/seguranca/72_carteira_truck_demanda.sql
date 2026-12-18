-- 72 · Carteira Ativa Truck: demanda do dia, orçamentos 3 dias, pneu do cliente (🛞), venda perdida com motivo,
--      faturamento dos 3 meses e orçamentos de 30 dias por cliente (TI, 18/12/2026).
-- Rodar DEPOIS do 69, 70 e 71. Idempotente (pode rodar duas vezes).

-- ===================== Venda perdida com motivo =====================
alter table public.carteira_truck add column if not exists motivo_perda text;

-- Nova versão do carteira_truck_marcar: status "perdido" exige o motivo. O histórico só recebe linhas novas (ninguém edita o que já foi escrito).
drop function if exists public.carteira_truck_marcar(bigint, text, date, text);
create or replace function public.carteira_truck_marcar(p_cod bigint, p_status text, p_agendado date default null,
                                                        p_anotacao text default null, p_motivo text default null)
returns public.carteira_truck
language plpgsql security definer set search_path = public as $$
declare
  c public.carteira_truck;
  quem text;
  txt text := nullif(btrim(coalesce(p_anotacao, '')), '');
  mot text := nullif(btrim(coalesce(p_motivo, '')), '');
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if p_status is not null and p_status not in ('pendente','orcamento','sem_interesse','aguardando_wa','retornar','sem_contato','agendou','comprou','perdido') then
    raise exception 'status inválido';
  end if;
  if p_status = 'agendou' and p_agendado is null then raise exception 'escolha a data do agendamento'; end if;
  if p_status = 'perdido' and mot is null then raise exception 'escolha o motivo da perda'; end if;
  if p_status = 'perdido' and mot = 'Outro motivo' and txt is null then raise exception 'escreva qual foi o motivo'; end if;
  if p_status is null and txt is null then raise exception 'nada para salvar'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set
    status        = coalesce(p_status, status),
    agendado_para = case when p_status is null then agendado_para when p_status = 'agendou' then p_agendado else null end,
    motivo_perda  = case when p_status is null then motivo_perda when p_status = 'perdido' then left(mot, 120) else null end,
    anotacao      = coalesce(txt, anotacao),
    ult_mov       = now(),
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, case when p_status is null then 'anotacao' else 'status' end, p_status, left(txt, 2000),
          case when p_status = 'agendou' then jsonb_build_object('agendado_para', p_agendado)
               when p_status = 'perdido' then jsonb_build_object('motivo', left(mot, 120)) end);
  return c;
end $$;
revoke execute on function public.carteira_truck_marcar(bigint, text, date, text, text) from public, anon;
grant execute on function public.carteira_truck_marcar(bigint, text, date, text, text) to authenticated;

-- ===================== 🛞 Pneu do cliente (medidas de prioridade) =====================
-- Cadastrado pelo vendedor na tela ou pela planilha do Caio (o admin cola no 🛞 Medidas). fonte: vendedor | planilha
create table if not exists public.carteira_truck_pneus (
  cod_cliente bigint not null,
  medida      text not null,
  fonte       text not null default 'vendedor',
  por         uuid,
  por_nome    text,
  criado_em   timestamptz not null default now(),
  primary key (cod_cliente, medida)
);
create index if not exists carteira_truck_pneus_med_idx on public.carteira_truck_pneus (medida);
alter table public.carteira_truck_pneus enable row level security;
drop policy if exists "carteira_truck_pneus: le" on public.carteira_truck_pneus;
create policy "carteira_truck_pneus: le" on public.carteira_truck_pneus for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_pneus.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck())));

-- Pôr ou tirar uma medida de um cliente. Só o vendedor do cliente, a gerente do Truck e o admin. Fica no histórico.
create or replace function public.carteira_truck_pneu(p_cod bigint, p_medida text, p_tirar boolean default false)
returns integer language plpgsql security definer set search_path = public as $$
declare c public.carteira_truck; quem text; med text := upper(regexp_replace(coalesce(p_medida, ''), '\s+', '', 'g')); n integer;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
  med := replace(med, ',', '.');
  if length(med) < 3 or length(med) > 30 then raise exception 'medida inválida'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  if p_tirar then
    delete from public.carteira_truck_pneus where cod_cliente = p_cod and medida = med;
    get diagnostics n = row_count;
    if n = 0 then return 0; end if;
  else
    if (select count(*) from public.carteira_truck_pneus where cod_cliente = p_cod) >= 10 then raise exception 'no máximo 10 medidas por cliente'; end if;
    insert into public.carteira_truck_pneus (cod_cliente, medida, fonte, por, por_nome) values (p_cod, med, 'vendedor', auth.uid(), quem)
    on conflict (cod_cliente, medida) do nothing;
    get diagnostics n = row_count;
    if n = 0 then return 0; end if;
  end if;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto, dados)
  values (p_cod, auth.uid(), quem, 'pneu', case when p_tirar then '🛞 Tirou o pneu ' else '🛞 Pneu do cliente: ' end || med,
          jsonb_build_object('medida', med, 'tirou', p_tirar));
  return 1;
end $$;
revoke execute on function public.carteira_truck_pneu(bigint, text, boolean) from public, anon;
grant execute on function public.carteira_truck_pneu(bigint, text, boolean) to authenticated;

-- Planilha do Caio: [{"cod": 123, "medida": "295/80R22.5"}, ...]. Só o admin. Cliente fora da carteira é ignorado.
create or replace function public.carteira_truck_pneus_importar(p_linhas jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa a planilha'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_pneus (cod_cliente, medida, fonte, por, por_nome)
  select distinct x.cod, x.med, 'planilha', auth.uid(), quem
  from (select (l->>'cod')::bigint cod, replace(upper(regexp_replace(coalesce(l->>'medida', ''), '\s+', '', 'g')), ',', '.') med
        from jsonb_array_elements(coalesce(p_linhas, '[]'::jsonb)) l where coalesce(l->>'cod', '') ~ '^\d+$') x
  join public.carteira_truck c on c.cod_cliente = x.cod
  where length(x.med) between 3 and 30
  on conflict (cod_cliente, medida) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_pneus_importar(jsonb) from public, anon;
grant execute on function public.carteira_truck_pneus_importar(jsonb) to authenticated;

-- ===================== Faturamento dos 3 meses e orçamentos de 30 dias, por cliente =====================
-- A regra de acesso das tabelas vale aqui dentro (security invoker): o vendedor só recebe os clientes dele.
-- fat_m0 = mês atual, fat_m1 = mês passado, fat_m2 = retrasado. orc30 = soma de TODOS os orçamentos dos últimos 30 dias.
create or replace function public.carteira_truck_resumo(p_hoje date)
returns table (cod_cliente bigint, fat_m0 numeric, fat_m1 numeric, fat_m2 numeric, orc30_valor numeric, orc30_qtd bigint)
language sql stable set search_path = public as $$
  with m as (select date_trunc('month', p_hoje)::date m0),
  f as (
    select co.cod_cliente,
           sum(co.valor) filter (where co.dia >= m.m0) f0,
           sum(co.valor) filter (where co.dia >= (m.m0 - interval '1 month')::date and co.dia < m.m0) f1,
           sum(co.valor) filter (where co.dia >= (m.m0 - interval '2 month')::date and co.dia < (m.m0 - interval '1 month')::date) f2
    from public.carteira_truck_compras co, m
    where co.dia >= (m.m0 - interval '2 month')::date and co.dia <= p_hoje
    group by co.cod_cliente),
  o as (
    select ob.cod_cliente, sum(ob.valor) v, count(*) q
    from public.carteira_truck_orcamentos ob
    where ob.dia > p_hoje - 30 and ob.dia <= p_hoje
    group by ob.cod_cliente)
  select coalesce(f.cod_cliente, o.cod_cliente), f.f0, f.f1, f.f2, o.v, o.q
  from f full join o on o.cod_cliente = f.cod_cliente
  order by 1;
$$;
revoke execute on function public.carteira_truck_resumo(date) from public, anon;
grant execute on function public.carteira_truck_resumo(date) to authenticated;

notify pgrst, 'reload schema';
select 'ok' as carteira_truck_demanda,
       (select count(*) from public.carteira_truck_pneus) as pneus_cadastrados;
