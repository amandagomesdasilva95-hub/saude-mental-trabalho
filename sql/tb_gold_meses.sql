-- Evolução mensal por estado e sexo
create or replace table tb_gold_meses as
select
    dt_mes, nm_uf, tp_sexo,
    sum(qt_afastamento)::int                                                         as qt_afastamento,
    coalesce(sum(qt_afastamento) filter (nm_motivo = 'Sem diagnóstico'), 0)::int     as qt_sem_diagnostico,
    coalesce(sum(qt_afastamento) filter (st_saude_mental), 0)::int                   as qt_saude_mental,
    coalesce(sum(qt_afastamento) filter (st_saude_mental and st_acidente_trabalho), 0)::int as qt_saude_mental_trabalho,
    coalesce(sum(qt_afastamento_com_prazo) filter (st_saude_mental), 0)::int         as qt_saude_mental_com_prazo,
    coalesce(sum(qt_dia_afastado) filter (st_saude_mental), 0)::int                  as qt_dia_saude_mental
from tb_silver_afastamentos
group by all;
