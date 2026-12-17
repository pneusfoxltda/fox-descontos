-- 70 · Carteira Ativa Truck, etapa 2: compras, orçamentos, medidas (🛞) e retorno do agendamento.
-- Rodar DEPOIS do 69. Idempotente (pode rodar duas vezes).

-- ===================== Etapa 2: compras, orçamentos, medidas, retorno do agendamento =====================
-- Compras dos clientes da carteira (notas de VENDA do Movere, qualquer loja). itens = [{c: código, d: descrição, m: medida, q: qtd, t: total}]
create table if not exists public.carteira_truck_compras (
  loja        text not null,
  nota        text not null,
  loja_nome   text,
  cod_cliente bigint not null,
  dia         date not null,
  valor       numeric,
  itens       jsonb,
  primary key (loja, nota)
);
alter table public.carteira_truck_compras add column if not exists loja_nome text;
create index if not exists carteira_truck_compras_dia_idx on public.carteira_truck_compras (dia);
create index if not exists carteira_truck_compras_cli_idx on public.carteira_truck_compras (cod_cliente, dia);

-- Orçamentos (cotações) dos clientes da carteira, de qualquer loja. situacao: aberto (não virou O.S.) | fechado
-- itens = [{c, d, b: marca, q, u: preço unit. de tabela, p: preço unit. com desconto, t: total}]; pagamento = condição e parcelas
create table if not exists public.carteira_truck_orcamentos (
  numero      text primary key,
  cod_cliente bigint not null,
  loja        text,
  loja_nome   text,
  dia         date,
  criado_em   timestamptz,
  valor       numeric,
  situacao    text not null default 'aberto',
  vendedor    text,
  pagamento   jsonb,
  itens       jsonb,
  atualizado_em timestamptz not null default now()
);
create index if not exists carteira_truck_orc_cli_idx on public.carteira_truck_orcamentos (cod_cliente, dia);
create index if not exists carteira_truck_orc_dia_idx on public.carteira_truck_orcamentos (dia);

alter table public.carteira_truck_compras enable row level security;
alter table public.carteira_truck_orcamentos enable row level security;
drop policy if exists "carteira_truck_compras: le" on public.carteira_truck_compras;
create policy "carteira_truck_compras: le" on public.carteira_truck_compras for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_compras.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck())));
drop policy if exists "carteira_truck_orcamentos: le" on public.carteira_truck_orcamentos;
create policy "carteira_truck_orcamentos: le" on public.carteira_truck_orcamentos for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_orcamentos.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck())));

-- 🛞 Medidas compradas nos últimos 12 meses pelos clientes que a pessoa vê (a regra de acesso vale aqui dentro)
create or replace function public.carteira_truck_medidas()
returns table (medida text, clientes bigint, pneus numeric)
language sql stable set search_path = public as $$
  select i->>'m', count(distinct co.cod_cliente), sum(coalesce((i->>'q')::numeric, 0))
  from public.carteira_truck_compras co, jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
  where co.dia >= current_date - 365 and coalesce(i->>'m', '') <> ''
  group by 1 order by 3 desc;
$$;
-- 🛞 Quem comprou a medida nos últimos 12 meses: pneus, nº de compras, última compra da medida
create or replace function public.carteira_truck_por_medida(p_medida text)
returns table (cod_cliente bigint, pneus numeric, compras bigint, ult date)
language sql stable set search_path = public as $$
  select co.cod_cliente, sum(coalesce((i->>'q')::numeric, 0)), count(distinct co.nota), max(co.dia)
  from public.carteira_truck_compras co, jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
  where co.dia >= current_date - 365 and i->>'m' = p_medida
  group by 1 order by 2 desc;
$$;
revoke execute on function public.carteira_truck_medidas() from public, anon;
revoke execute on function public.carteira_truck_por_medida(text) from public, anon;
grant execute on function public.carteira_truck_medidas() to authenticated;
grant execute on function public.carteira_truck_por_medida(text) to authenticated;

-- Retorno do agendamento (o vendedor responde o que aconteceu; a anotação é obrigatória)
create or replace function public.carteira_truck_retorno(p_cod bigint, p_resultado text, p_texto text, p_nova date default null)
returns public.carteira_truck
language plpgsql security definer set search_path = public as $$
declare
  c public.carteira_truck;
  quem text;
  txt text := nullif(btrim(coalesce(p_texto, '')), '');
  novo text;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then raise exception 'sem permissão para este cliente'; end if;
  if txt is null then raise exception 'escreva o que aconteceu'; end if;
  novo := case p_resultado when 'comprou' then 'comprou' when 'outro_local' then 'sem_interesse' when 'nao_compareceu' then 'retornar'
                           when 'mudou_data' then 'agendou' when 'negociando' then 'orcamento' end;
  if novo is null then raise exception 'resultado inválido'; end if;
  if p_resultado = 'mudou_data' and (p_nova is null or p_nova < current_date) then raise exception 'escolha a nova data'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, 'retorno', novo, txt,
          jsonb_build_object('resultado', p_resultado, 'agendado_era', c.agendado_para, 'nova_data', p_nova));
  update public.carteira_truck set status = novo, agendado_para = case when novo = 'agendou' then p_nova end,
         anotacao = txt, ult_mov = now(), atualizado_em = now()
   where cod_cliente = p_cod returning * into c;
  return c;
end $$;
revoke execute on function public.carteira_truck_retorno(bigint, text, text, date) from public, anon;
grant execute on function public.carteira_truck_retorno(bigint, text, text, date) to authenticated;

-- Robô: recalcula última compra, Cont. (meses sem compra), orçamento não fechado e "Comprou" (só a chave de serviço)
create or replace function public.carteira_truck_recalcular(p_hoje date, p_12_meses boolean)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  update public.carteira_truck c set
    ult_compra = x.dia, ult_compra_valor = x.valor,
    cont = ((extract(year from p_hoje)::int - extract(year from x.dia)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.dia)::int)
  from (select distinct on (cod_cliente) cod_cliente, dia, valor from public.carteira_truck_compras
        order by cod_cliente, dia desc, valor desc) x
  where x.cod_cliente = c.cod_cliente;
  get diagnostics n = row_count;
  if p_12_meses then   -- já li 12 meses de notas: quem não comprou nada fica com 12 (12 meses ou mais)
    update public.carteira_truck set cont = 12 where ult_compra is null and coalesce(cont, -1) <> 12;
  end if;
  -- Orçamento não fechado = o último orçamento aberto do cliente (qualquer loja)
  update public.carteira_truck c set orc_aberto = o.valor, orc_numero = o.numero, orc_dia = o.dia
  from (select distinct on (cod_cliente) cod_cliente, numero, valor, dia from public.carteira_truck_orcamentos
        where situacao = 'aberto' order by cod_cliente, dia desc, numero desc) o
  where o.cod_cliente = c.cod_cliente and c.orc_numero is distinct from o.numero;
  update public.carteira_truck c set orc_aberto = null, orc_numero = null, orc_dia = null
  where c.orc_numero is not null and not exists (select 1 from public.carteira_truck_orcamentos o
        where o.cod_cliente = c.cod_cliente and o.situacao = 'aberto');
  -- Orçamento feito neste mês conta como movimentação (não entra na roleta do mês)
  update public.carteira_truck c set ult_mov = o.em
  from (select cod_cliente, max(coalesce(criado_em, dia::timestamptz)) em from public.carteira_truck_orcamentos
        where dia >= date_trunc('month', p_hoje)::date group by 1) o
  where o.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < o.em);
  -- Compra feita neste mês também conta como movimentação
  update public.carteira_truck c set ult_mov = x.em
  from (select cod_cliente, max(dia)::timestamptz + interval '12 hours' em from public.carteira_truck_compras
        where dia >= date_trunc('month', p_hoje)::date group by 1) x
  where x.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < x.em);
  -- Comprou depois de entrar na lista (ou de agendar): status Comprou
  update public.carteira_truck c set status = 'comprou', agendado_para = null
  where c.status <> 'comprou' and c.dist_dia is not null and c.ult_compra >= c.dist_dia;
  return n;
end $$;
revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

notify pgrst, 'reload schema';

select (select count(*) from public.carteira_truck_compras) as compras,
       (select count(*) from public.carteira_truck_orcamentos) as orcamentos;
