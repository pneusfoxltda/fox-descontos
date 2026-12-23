-- 93 · Carteira de Clientes 2.0 · Pneus do cliente COM o espaço (TI, 23/12/2026: "295 RODO" virava "295RODO")
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar a página nova.
-- 1) As medidas guardam o espaço (vários espaços viram um só; maiúsculas; vírgula vira ponto).
-- 2) O que já foi gravado sem o espaço ("295RODO", "1100MISTO") ganha o espaço ("295 RODO", "1100 MISTO") nos clientes e nos modelos.

create or replace function public.truck_norm_medida(t text)
returns text language sql immutable as $$
  select btrim(regexp_replace(replace(upper(coalesce(t, '')), ',', '.'), '\s+', ' ', 'g'));
$$;

create or replace function public.carteira_truck_pneu(p_cod bigint, p_medida text, p_tirar boolean default false)
returns integer language plpgsql security definer set search_path = public as $$
declare c public.carteira_truck; quem text; med text := public.truck_norm_medida(p_medida); n integer;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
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

create or replace function public.carteira_truck_pneus_importar(p_linhas jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa a planilha'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_pneus (cod_cliente, medida, fonte, por, por_nome)
  select distinct x.cod, x.med, 'planilha', auth.uid(), quem
  from (select (l->>'cod')::bigint cod, public.truck_norm_medida(l->>'medida') med
        from jsonb_array_elements(coalesce(p_linhas, '[]'::jsonb)) l where coalesce(l->>'cod', '') ~ '^\d+$') x
  join public.carteira_truck c on c.cod_cliente = x.cod
  where length(x.med) between 3 and 30
  on conflict (cod_cliente, medida) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_pneus_importar(jsonb) from public, anon;
grant execute on function public.carteira_truck_pneus_importar(jsonb) to authenticated;

create or replace function public.carteira_truck_modelos_importar(p_medidas jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa os modelos'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_pneus_modelos (medida, por, por_nome)
  select distinct x.med, auth.uid(), quem
  from (select public.truck_norm_medida(m #>> '{}') med
        from jsonb_array_elements(coalesce(p_medidas, '[]'::jsonb)) m) x
  where length(x.med) between 3 and 30
  on conflict (medida) do nothing;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_modelos_importar(jsonb) from public, anon;
grant execute on function public.carteira_truck_modelos_importar(jsonb) to authenticated;

-- Corrigir o que já foi gravado sem o espaço: número + palavra ("295RODO" → "295 RODO")
delete from public.carteira_truck_pneus p
 where p.medida ~ '^[0-9]+[A-Z]{3,}$'
   and exists (select 1 from public.carteira_truck_pneus q where q.cod_cliente = p.cod_cliente
               and q.medida = regexp_replace(p.medida, '^([0-9]+)([A-Z]{3,})$', '\1 \2'));
update public.carteira_truck_pneus set medida = regexp_replace(medida, '^([0-9]+)([A-Z]{3,})$', '\1 \2')
 where medida ~ '^[0-9]+[A-Z]{3,}$';
delete from public.carteira_truck_pneus_modelos m
 where m.medida ~ '^[0-9]+[A-Z]{3,}$'
   and exists (select 1 from public.carteira_truck_pneus_modelos q where q.medida = regexp_replace(m.medida, '^([0-9]+)([A-Z]{3,})$', '\1 \2'));
update public.carteira_truck_pneus_modelos set medida = regexp_replace(medida, '^([0-9]+)([A-Z]{3,})$', '\1 \2')
 where medida ~ '^[0-9]+[A-Z]{3,}$';

notify pgrst, 'reload schema';
select 'ok' as pneus_com_espaco,
       (select count(*) from public.carteira_truck_pneus) as pneus_nos_clientes,
       (select count(*) from public.carteira_truck_pneus where medida ~ '^[0-9]+[A-Z]{3,}$') as ainda_sem_espaco,
       (select count(*) from public.carteira_truck_pneus_modelos) as modelos;
