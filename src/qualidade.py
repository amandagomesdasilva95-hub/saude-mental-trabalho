"""Testes nos dados. Cada consulta conta problemas: o esperado é sempre zero."""

TESTES = {
    "mês faltando entre o primeiro e o último": """
        select date_diff('month', min(dt_mes), max(dt_mes)) + 1 - count(distinct dt_mes) from tb_silver_afastamentos""",
    "afastamento perdido na soma da silver": """
        select coalesce(sum(abs(c.qt_afastamento_empregado - s.qt)), 0) from tb_controle_meses c
        left join (select dt_mes, sum(qt_afastamento) as qt from tb_silver_afastamentos group by 1) s using (dt_mes)""",
    "mês com volume fora do comum (menos de 40% ou mais de 250% da média)": """
        select count(*) from (select dt_mes, sum(qt_afastamento) as qt from tb_silver_afastamentos group by 1)
        where qt not between 0.4 * (select sum(qt_afastamento) / count(distinct dt_mes) from tb_silver_afastamentos)
                         and 2.5 * (select sum(qt_afastamento) / count(distinct dt_mes) from tb_silver_afastamentos)""",
    "mês com mais de 20% sem diagnóstico": """
        select count(*) from (select dt_mes from tb_gold_meses group by 1 having sum(qt_sem_diagnostico) > 0.2 * sum(qt_afastamento))""",
    "mês com saúde mental fora de 5% a 30%": """
        select count(*) from (select dt_mes from tb_gold_meses group by 1 having sum(qt_saude_mental) / sum(qt_afastamento) not between 0.05 and 0.30)""",
    "mês sem os 27 estados": "select count(*) from (select dt_mes from tb_silver_afastamentos group by 1 having count(distinct nm_uf) <> 27)",
    "sexo diferente de F e M": "select count(*) from tb_silver_afastamentos where tp_sexo is null or tp_sexo not in ('F', 'M')",
    "idade não informada em mais de 1% dos casos": """
        select count(*) from (select 1 from tb_silver_afastamentos having sum(qt_afastamento) filter (nm_faixa_etaria = 'Não informada') > 0.01 * sum(qt_afastamento))""",
    "estado sem taxa calculada": "select 54 - count(*) from tb_gold_taxas where tx_afastamento_por_mil > 0",
}


def testar(con):
    return {nome: int(con.execute(sql).fetchone()[0]) for nome, sql in TESTES.items()}
