"""Publica o painel com os insights e o relatório de texto."""
import json
import shutil
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from insights import num

RAIZ = Path(__file__).resolve().parents[1]
CONSULTAS = {
    "meses": "from tb_gold_meses order by dt_mes, nm_uf, tp_sexo",
    "motivos": "from tb_gold_motivos order by all",
    "idades": "from tb_gold_idades order by all",
    "taxas": "from tb_gold_taxas order by nm_uf, tp_sexo",
    "salarios": "select distinct nm_uf, vl_salario_med_brl from tb_silver_empregos order by 1",
    "cargas": "select dt_mes, qt_afastamento_total, qt_saude_mental_total, ts_carga_utc from tb_controle_meses order by 1 desc",
}


def simples(v):
    if isinstance(v, Decimal):
        return float(v)
    return v.isoformat(timespec="minutes") if isinstance(v, datetime) else str(v) if isinstance(v, date) else v


def publicar(con, lista, r, destino):
    dados = {"resumo": {k: simples(v) for k, v in r.items()}, "insights": [{k: v for k, v in i.items() if k != "valor"} for i in lista]}
    for chave, sql in CONSULTAS.items():
        c = con.execute(sql)
        dados[chave] = {"colunas": [d[0] for d in c.description], "linhas": [[simples(v) for v in l] for l in c.fetchall()]}
    shutil.copytree(RAIZ / "painel", destino, dirs_exist_ok=True)
    (Path(destino) / "dados.json").write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def relatorio(lista, r):
    partes = ["# Saúde mental e trabalho", "",
              f"Verificado em {r['referencia']:%d/%m/%Y às %Hh%M} (Brasília). Último mês do INSS: {r['ultimo_mes']:%m/%Y}. Meses carregados agora: {num(r['novos'])}.", ""]
    if not r["fonte_ok"]:
        partes += ["> **Atenção:** o INSS não respondeu nesta execução. Os números são os do último mês já carregado.", ""]
    for i in lista:
        partes += [f"## {i['destaque']}: {i['titulo']}", "", f"**Por que importa:** {i['importa']}", "", f"**O que fazer:** {i['fazer']}", "", f"**Limite:** {i['limite']}", ""]
    partes += ["## Testes de qualidade", "", "| Teste | Problemas |", "|---|---|", *[f"| {t} | {q} |" for t, q in r["testes"].items()], ""]
    return "\n".join(partes)
