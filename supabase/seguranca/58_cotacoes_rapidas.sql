-- 58 · Cotação rápida guardada no banco (TI, 11/12/2026).
-- Cada cotação ganha um NÚMERO único (numero) e fica guardada para buscar depois pelo nome, telefone ou número.
-- Cada vendedor vê, muda e apaga SÓ as suas cotações ("aparece os orçamentos dela somente para ela").
-- Nada vai para o Movere: é só a cotação da intranet (cliente, telefone, itens, desconto, forma de pagamento).
-- Pode rodar mais de uma vez.

create table if not exists public.cotacoes_rapidas (
  numero        bigserial primary key,
  vendedor_id   uuid not null default auth.uid(),
  vendedor_nome text,
  loja          text,
  cliente       text not null,
  telefone      text,
  dados         jsonb not null default '{}'::jsonb,   -- itens, forma de pagamento, parcelas
  total         numeric(12,2),
  criado_em     timestamptz not null default now(),
  atualizado_em timestamptz not null default now()
);

create index if not exists cotacoes_rapidas_vendedor_idx on public.cotacoes_rapidas (vendedor_id, atualizado_em desc);

alter table public.cotacoes_rapidas enable row level security;

drop policy if exists "cotacoes_rapidas: ler as minhas"   on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: criar as minhas" on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: mudar as minhas" on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: apagar as minhas" on public.cotacoes_rapidas;

create policy "cotacoes_rapidas: ler as minhas" on public.cotacoes_rapidas
  for select to authenticated using (vendedor_id = (select auth.uid()));
create policy "cotacoes_rapidas: criar as minhas" on public.cotacoes_rapidas
  for insert to authenticated with check (vendedor_id = (select auth.uid()) and (select public.perfil_ativo()));
create policy "cotacoes_rapidas: mudar as minhas" on public.cotacoes_rapidas
  for update to authenticated using (vendedor_id = (select auth.uid()))
  with check (vendedor_id = (select auth.uid()));
create policy "cotacoes_rapidas: apagar as minhas" on public.cotacoes_rapidas
  for delete to authenticated using (vendedor_id = (select auth.uid()));

revoke all on public.cotacoes_rapidas from anon;
grant select, insert, update, delete on public.cotacoes_rapidas to authenticated;
grant usage, select on sequence public.cotacoes_rapidas_numero_seq to authenticated;

-- O número e a data de criação não mudam; a data da última mudança é do banco.
create or replace function public.cotacoes_rapidas_antes_de_mudar()
returns trigger language plpgsql set search_path = public as $$
begin
  new.numero := old.numero;
  new.vendedor_id := old.vendedor_id;
  new.criado_em := old.criado_em;
  new.atualizado_em := now();
  return new;
end $$;
drop trigger if exists cotacoes_rapidas_antes_de_mudar on public.cotacoes_rapidas;
create trigger cotacoes_rapidas_antes_de_mudar before update on public.cotacoes_rapidas
  for each row execute function public.cotacoes_rapidas_antes_de_mudar();
