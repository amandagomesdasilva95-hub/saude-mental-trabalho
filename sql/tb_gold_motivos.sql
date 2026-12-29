-- Motivos de saúde mental nos últimos 12 meses
create or replace table tb_gold_motivos as
select
    nm_uf, tp_sexo, nm_motivo,
    sum(qt_afastamento)::int                                        as qt_afastamento,
    sum(qt_afastamento) filter (st_acidente_trabalho)::int          as qt_afastamento_trabalho,
    sum(qt_afastamento_com_prazo)::int                              as qt_afastamento_com_prazo,
    sum(qt_dia_afastado)::int                                       as qt_dia_afastado
from tb_silver_afastamentos
where st_saude_mental and dt_mes > (select max(dt_mes) - interval 12 month from tb_silver_afastamentos)
group by all;
