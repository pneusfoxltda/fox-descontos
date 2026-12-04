-- 47 · Quem muda o cliente nas Ligações (TI, 04/12/2026)
--   · Vendedor: só os clientes dele (como antes).
--   · Gerente da LOJA: NÃO muda mais status, anotação, nome nem nº do orçamento dos clientes dos vendedores.
--     Continua vendo tudo da loja, o Dashboard e o histórico, trocando o responsável e colocando de férias.
--   · Gerente de TODAS as lojas (Jonathan) e admin: mudam tudo em todas as lojas (status, anotação, nome,
--     nº do orçamento, responsável, férias).
-- As 4 funções do cliente (marcar_ligacao, anotar_ligacao, renomear_cliente, informar_orcamento) são ajustadas
-- como estão no banco: só a linha da permissão muda. Pode rodar duas vezes.

-- 1) Quem mexe no cliente: admin, gerente de todas as lojas ou o responsável
create or replace function public.mexe_no_cliente(p_resp uuid)
returns boolean
language sql stable security definer
set search_path = public
as $$
  select public.ve_todas_ligacoes() or coalesce(p_resp = auth.uid(), false);
$$;
revoke execute on function public.mexe_no_cliente(uuid) from public, anon;
grant  execute on function public.mexe_no_cliente(uuid) to authenticated;

-- 2) Trocar responsável, férias e dividir: gerente da loja, gerente de todas as lojas e admin
create or replace function public.gerencia_loja(p_loja text)
returns boolean
language sql stable security definer
set search_path = public
as $$
  select public.ve_todas_ligacoes() or exists (
    select 1 from public.perfis
     where id = auth.uid() and ativo and loja = p_loja
       and (papel_ligacoes = 'gerente' or dash_ligacoes));
$$;

-- 3) As 4 funções do cliente passam a usar mexe_no_cliente
do $$
declare
  f text;
  def text;
  novo text;
begin
  foreach f in array array['marcar_ligacao', 'anotar_ligacao', 'renomear_cliente', 'informar_orcamento'] loop
    for def in select pg_get_functiondef(p.oid) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
                where n.nspname = 'public' and p.proname = f loop
      novo := replace(def, 'public.gerencia_loja(v_loja) or COALESCE((v_resp = auth.uid()), false)', 'public.mexe_no_cliente(v_resp)');
      novo := replace(novo, 'public.gerencia_loja(v_loja) or coalesce(v_resp = auth.uid(), false)', 'public.mexe_no_cliente(v_resp)');
      if novo <> def then
        execute novo;
        raise notice 'ajustada: %', f;
      end if;
    end loop;
  end loop;
end $$;

notify pgrst, 'reload schema';

-- Conferência: as 4 devem aparecer com "usa_regra_nova = true"
select p.proname as funcao, position('mexe_no_cliente' in pg_get_functiondef(p.oid)) > 0 as usa_regra_nova
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public' and p.proname in ('marcar_ligacao', 'anotar_ligacao', 'renomear_cliente', 'informar_orcamento')
 order by 1;
