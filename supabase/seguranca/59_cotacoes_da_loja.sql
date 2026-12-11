-- 59 · Cotação rápida: a cotação é da LOJA (TI, 11/12/2026).
-- "Todas da loja dela, independente de quem abriu": o vendedor acha (busca) e abre qualquer cotação da loja dele,
-- e pode continuar (mudar itens, desconto, pagamento). O admin e o gerente de todas as lojas (Jonathan) veem todas.
-- Quem CRIOU continua guardado (vendedor_id e vendedor_nome não mudam); a última pessoa que mexeu fica em atualizado_por.
-- Apagar: só quem criou (ou o admin / gerente de todas). Criar: como antes (a pessoa logada e ativa).
-- Precisa do SQL 58. Pode rodar mais de uma vez.

alter table public.cotacoes_rapidas add column if not exists atualizado_por uuid;

create index if not exists cotacoes_rapidas_loja_idx on public.cotacoes_rapidas (loja, atualizado_em desc);

drop policy if exists "cotacoes_rapidas: ler as minhas"     on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: mudar as minhas"   on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: apagar as minhas"  on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: ler da loja"       on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: mudar da loja"     on public.cotacoes_rapidas;
drop policy if exists "cotacoes_rapidas: apagar"            on public.cotacoes_rapidas;

create policy "cotacoes_rapidas: ler da loja" on public.cotacoes_rapidas
  for select to authenticated
  using (vendedor_id = (select auth.uid())
         or (select public.ve_todas_ligacoes())
         or (loja is not null and loja = (select public.minha_loja())));

create policy "cotacoes_rapidas: mudar da loja" on public.cotacoes_rapidas
  for update to authenticated
  using (vendedor_id = (select auth.uid())
         or (select public.ve_todas_ligacoes())
         or (loja is not null and loja = (select public.minha_loja())))
  with check (vendedor_id = (select auth.uid())
              or (select public.ve_todas_ligacoes())
              or (loja is not null and loja = (select public.minha_loja())));

create policy "cotacoes_rapidas: apagar" on public.cotacoes_rapidas
  for delete to authenticated
  using (vendedor_id = (select auth.uid()) or (select public.ve_todas_ligacoes()));

-- O número, quem criou e a data de criação não mudam; a data e quem mexeu por último são do banco.
create or replace function public.cotacoes_rapidas_antes_de_mudar()
returns trigger language plpgsql set search_path = public as $$
begin
  new.numero := old.numero;
  new.vendedor_id := old.vendedor_id;
  new.vendedor_nome := old.vendedor_nome;
  new.criado_em := old.criado_em;
  new.atualizado_em := now();
  new.atualizado_por := auth.uid();
  return new;
end $$;
