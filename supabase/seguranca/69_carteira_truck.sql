-- 69 · Carteira Ativa Truck (TI, 17/12/2026)
-- Clientes que têm um dos vendedores do Truck como "Vendedor 1" no cadastro do Movere (rotina 43; na API = vendedorResponsavel).
-- O robô carteira_truck.py copia o cadastro (com a chave de serviço) e distribui a carteira de segunda a sexta (carteira ÷ dias úteis do mês).
-- Quem vê:  admin e a gerente do Truck ('gerente_truck' em perfis.funcoes, a Bel) → tudo
--           vendedor do Truck (perfis.cod_movere = código dele no Movere)           → só os clientes dele
-- Quem muda: só pela função carteira_truck_marcar (status, agendamento, anotação), que grava no histórico.
-- Pode rodar duas vezes.

alter table public.perfis add column if not exists cod_movere text;

create table if not exists public.carteira_truck_vendedores (
  cod          text primary key,
  nome         text not null,
  apelido      text,
  loja         text,
  ativo        boolean not null default true,
  atualizado_em timestamptz not null default now()
);

insert into public.carteira_truck_vendedores (cod, nome, apelido) values
  ('311580', 'JERILEE DEIZIELLE DA SILVA ROCHA', 'Jerilee'),
  ('201350', 'WAGNER DE BRITO', 'Wagner'),
  ('326482', 'VITOR GABRYEL OLIVEIRA DOS SANTOS', 'Vitor'),
  ('326489', 'WALLISON MARIANO DE SA', 'Wallison'),
  ('27185',  'FRANCIMAR PEREIRA DA SILVA', 'Francimar'),
  ('314885', 'IGOR FERREIRA DO NASCIMENTO', 'Igor'),
  ('331988', 'REGINALDO BATISTA DA SILVA', 'Reginaldo'),
  ('247142', 'RONALDO GOMES DE BRITO JUNIOR', 'Ronaldo'),
  ('259861', 'ARLESSON GOMES LIMA', 'Arlesson'),
  ('187187', 'NATCHELY SHAIENE DE ANDRADE MENDONÇA', 'Natchely'),
  ('268859', 'EDI CREUZA NASCIMENTO DOS REIS', 'Edi'),
  ('331986', 'WAGNER VINICIUS HERCULANO GARCIA', 'Wagner V'),
  ('326992', 'MARILIA NASCIMENTO DA COSTA', 'Marilia'),
  ('327707', 'BRUCELENO GUIMARAES LEMOS', 'Bruceleno'),
  ('317189', 'LUCIANA DE SOUZA CARDOSO', 'Luciana'),
  ('209208', 'GERSON AFONSO SILVEIRA DA ROCHA', 'Gerson'),
  ('321149', 'ALLAM AUGUSTO SOUZA CORTEZ', 'Allam')
on conflict (cod) do nothing;

create table if not exists public.carteira_truck (
  cod_cliente      bigint primary key,
  nome             text,
  fantasia         text,
  celular          text,
  telefone         text,
  cidade           text,
  uf               text,
  limite           numeric,
  limite_disp      numeric,
  situacao_credito text,
  vendedor_cod     text,
  potencial        text,
  ult_compra       date,
  ult_compra_valor numeric,
  cont             integer,
  orc_aberto       numeric,
  orc_numero       text,
  orc_dia          date,
  status           text not null default 'pendente',
  agendado_para    date,
  anotacao         text,
  dist_dia         date,
  ult_mov          timestamptz,
  na_carteira      boolean not null default true,
  criado_em        timestamptz not null default now(),
  atualizado_em    timestamptz not null default now()
);
create index if not exists carteira_truck_vendedor_idx on public.carteira_truck (vendedor_cod);
create index if not exists carteira_truck_dist_idx on public.carteira_truck (dist_dia);

create table if not exists public.carteira_truck_hist (
  id          bigserial primary key,
  cod_cliente bigint not null,
  em          timestamptz not null default now(),
  por         uuid,
  por_nome    text,
  tipo        text not null,
  status      text,
  texto       text,
  dados       jsonb
);
create index if not exists carteira_truck_hist_cli_idx on public.carteira_truck_hist (cod_cliente, em);
create index if not exists carteira_truck_hist_em_idx on public.carteira_truck_hist (em);

-- Controle do robô (página do cadastro em que parou, última distribuição). Sem regra de acesso: só a chave de serviço.
create table if not exists public.carteira_truck_estado (
  chave        text primary key,
  valor        jsonb,
  atualizado_em timestamptz not null default now()
);

-- Quem vê tudo do Truck: admin e a gerente do Truck (a Bel).
create or replace function public.ve_carteira_truck_tudo()
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.perfis where id = auth.uid() and ativo
                 and ('admin' = any(funcoes) or 'gerente_truck' = any(funcoes)));
$$;
-- Código do Movere de quem está logado (vendedor do Truck).
create or replace function public.meu_cod_truck()
returns text language sql stable security definer set search_path = public as $$
  select nullif(btrim(cod_movere), '') from public.perfis where id = auth.uid() and ativo;
$$;
revoke execute on function public.ve_carteira_truck_tudo() from public, anon;
revoke execute on function public.meu_cod_truck() from public, anon;
grant execute on function public.ve_carteira_truck_tudo() to authenticated;
grant execute on function public.meu_cod_truck() to authenticated;

alter table public.carteira_truck enable row level security;
alter table public.carteira_truck_hist enable row level security;
alter table public.carteira_truck_vendedores enable row level security;
alter table public.carteira_truck_estado enable row level security;

drop policy if exists "carteira_truck: le" on public.carteira_truck;
create policy "carteira_truck: le" on public.carteira_truck for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or vendedor_cod = (select public.meu_cod_truck()));

drop policy if exists "carteira_truck_hist: le" on public.carteira_truck_hist;
create policy "carteira_truck_hist: le" on public.carteira_truck_hist for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or exists (select 1 from public.carteira_truck c where c.cod_cliente = carteira_truck_hist.cod_cliente
                    and c.vendedor_cod = (select public.meu_cod_truck())));

drop policy if exists "carteira_truck_vendedores: le" on public.carteira_truck_vendedores;
create policy "carteira_truck_vendedores: le" on public.carteira_truck_vendedores for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or (select public.meu_cod_truck()) is not null);
drop policy if exists "carteira_truck_vendedores: admin muda" on public.carteira_truck_vendedores;
create policy "carteira_truck_vendedores: admin muda" on public.carteira_truck_vendedores for all to authenticated
  using (public.eh_admin()) with check (public.eh_admin());

-- Mudar status / agendar / anotar. Só o vendedor dono do cliente, a gerente do Truck e o admin.
-- p_status null = só a anotação. Agendou exige a data.
create or replace function public.carteira_truck_marcar(p_cod bigint, p_status text, p_agendado date default null, p_anotacao text default null)
returns public.carteira_truck
language plpgsql security definer set search_path = public as $$
declare
  c public.carteira_truck;
  quem text;
  txt text := nullif(btrim(coalesce(p_anotacao, '')), '');
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if p_status is not null and p_status not in ('pendente','orcamento','sem_interesse','aguardando_wa','retornar','sem_contato','agendou','comprou') then
    raise exception 'status inválido';
  end if;
  if p_status = 'agendou' and p_agendado is null then raise exception 'escolha a data do agendamento'; end if;
  if p_status is null and txt is null then raise exception 'nada para salvar'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set
    status        = coalesce(p_status, status),
    agendado_para = case when p_status is null then agendado_para when p_status = 'agendou' then p_agendado else null end,
    anotacao      = coalesce(txt, anotacao),
    ult_mov       = now(),
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, case when p_status is null then 'anotacao' else 'status' end, p_status, txt,
          case when p_status = 'agendou' then jsonb_build_object('agendado_para', p_agendado) end);
  return c;
end $$;
revoke execute on function public.carteira_truck_marcar(bigint, text, date, text) from public, anon;
grant execute on function public.carteira_truck_marcar(bigint, text, date, text) to authenticated;

notify pgrst, 'reload schema';

select (select count(*) from public.carteira_truck_vendedores) as vendedores,
       (select count(*) from public.carteira_truck) as clientes;
