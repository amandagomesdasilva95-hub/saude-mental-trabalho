-- Afastamentos por mil empregados com carteira, nos últimos 12 meses, por estado e sexo
create or replace table tb_gold_taxas as
with casos as (
    select nm_uf, tp_sexo, sum(qt_saude_mental)::int as qt_saude_mental
    from tb_gold_meses
    where dt_mes > (select max(dt_mes) - interval 12 month from tb_gold_meses)
    group by all
)
select
    c.nm_uf,
    e.nm_uf                                         as nm_uf_exibicao,
    c.tp_sexo,
    e.qt_empregado,
    e.vl_salario_med_brl,
    c.qt_saude_mental,
    1000 * c.qt_saude_mental / e.qt_empregado       as tx_afastamento_por_mil
from casos c
join tb_silver_empregos e on e.tp_sexo = c.tp_sexo and upper(strip_accents(e.nm_uf)) = c.nm_uf;
