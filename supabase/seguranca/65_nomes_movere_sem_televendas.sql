-- 65 · /admin "Vendedores do Movere que o sistema não reconheceu" sem o televendas (TI Fox Pneus, 14/12/2026)
-- Em 09 e 10/12 o BI não atualizou e o plano B (API do Movere) trouxe as cotações do TELEVENDAS junto com as das lojas: a Fernanda
-- (a IA do televendas) e as operadoras apareceram na lista como "vendedores não reconhecidos". Cotação do televendas não é da loja:
-- só vai para as Ligações pelo botão "Sim" lá em cima. O robô já foi corrigido; aqui:
--   1) tira esses nomes da lista (só os que não estão ligados a ninguém);
--   2) "🚫 Não vai para os vendedores" passa a salvar por uma função (só o admin), sem depender da permissão da tabela.
-- Pode rodar mais de uma vez.

create or replace function public._norm_nome(t text) returns text language sql immutable as $$
  select upper(regexp_replace(translate(coalesce(t, ''), 'ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇáàâãäéèêëíìîïóòôõöúùûüç',
                                                         'AAAAAEEEEIIIIOOOOOUUUUCaaaaaeeeeiiiiooooouuuuc'), '\s+', ' ', 'g'))
$$;

-- 1) Fernanda (IA) e as operadoras do televendas: todas as palavras do nome da operadora estão no nome do Movere
delete from public.ligacoes_nomes_movere n
 where n.perfil_id is null
   and (btrim(public._norm_nome(n.nome)) = 'FERNANDA'
        or exists (select 1 from (values ('GRAZIELE GARCIA'), ('KESSYA MARQUES'), ('SABRINA ROCHA'), ('ANA CLARA')) as o(nome)
                    where (select bool_and(position(' ' || p || ' ' in ' ' || public._norm_nome(n.nome) || ' ') > 0)
                             from unnest(string_to_array(o.nome, ' ')) p)));

-- 2) "Não vai para os vendedores" / "Desfazer" pela função (o /admin usa esta)
create or replace function public.admin_nome_nao_vai(p_loja text, p_nome text, p_valor boolean)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  if not public.eh_admin() then raise exception 'só o admin'; end if;
  update public.ligacoes_nomes_movere set ignorar = coalesce(p_valor, false) where loja = p_loja and nome = p_nome;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.admin_nome_nao_vai(text, text, boolean) from public, anon;
grant execute on function public.admin_nome_nao_vai(text, text, boolean) to authenticated;

notify pgrst, 'reload schema';

select count(*) as nomes_na_lista,
       count(*) filter (where perfil_id is null and not ignorar) as sem_dono_no_aviso,
       count(*) filter (where ignorar) as marcados_nao_vai
from public.ligacoes_nomes_movere;
