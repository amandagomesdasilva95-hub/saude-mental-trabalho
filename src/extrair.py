"""Lê os arquivos mensais de benefícios concedidos do INSS e devolve só os afastamentos por incapacidade.

O INSS já mudou quatro vezes o nome, a ordem e o conteúdo das colunas. Por isso, cada coluna é achada pelo nome aproximado.
A data de nascimento só serve para calcular a idade, e o município não é lido.
A tabela com uma linha por pessoa é temporária: some assim que a silver soma os totais.
"""
import re
import time
import unicodedata
from datetime import date
from html import unescape

import requests

PAGINA = "https://dadosabertos.inss.gov.br/dataset/beneficios-concedidos-plano-de-dados-abertos-jun-2023-a-dez-2027"
MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
COLUNAS = {  # nome no projeto: trechos aceitos no arquivo
    "cid": ["cid"], "nascimento": ["nascimento"], "sexo": ["sexo"], "filiacao": ["filiacao"], "uf": ["uf"],
    "dcb": ["dcb"], "dib": ["dib"],
}


def limpar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def ler_pagina(html):
    """{mês: endereço do arquivo}, a partir da lista de arquivos da página oficial."""
    arquivos = {}
    for item in html.split('class="resource-item"')[1:]:
        nome = limpar(unescape(" ".join(re.findall(r'title="([^"]*)"', item)[:1])))
        link = re.search(r'href="(https?://[^"]+\.(?:xlsx|csv))"', item, re.I)
        mes, ano = next((i for i, m in enumerate(MESES, 1) if m in nome.split()), None), re.search(r"20\d\d", nome)
        if mes and ano and link:
            arquivos[date(int(ano[0]), mes, 1)] = unescape(link[1])
    if not arquivos:
        raise RuntimeError("nenhum arquivo encontrado na página do INSS: o formato pode ter mudado")
    return dict(sorted(arquivos.items()))


def listar():
    r = requests.get(PAGINA, timeout=60)
    r.raise_for_status()
    return ler_pagina(r.text)


def achar_cabecalho(con, arquivo):
    """Número da linha que traz os nomes das colunas. Alguns arquivos têm um título antes."""
    linhas = con.execute(f"from read_xlsx('{arquivo}', range='A1:AB5', all_varchar=true, header=false)").fetchall()
    for n, linha in enumerate(linhas, 1):
        if any(limpar(v).startswith("especie") for v in linha):
            return n
    raise RuntimeError("cabeçalho não encontrado: o INSS pode ter mudado o formato do arquivo")


def mapear(colunas):
    limpas = {c: limpar(c) for c in colunas}
    mapa = {}
    for campo, trechos in COLUNAS.items():
        achada = next((c for c, l in limpas.items() if any(f" {t} " in f" {l} " for t in trechos)), None)
        if not achada:
            raise RuntimeError(f"coluna '{campo}' não encontrada: o INSS pode ter mudado o formato do arquivo")
        mapa[campo] = achada
    return mapa, [c for c, l in limpas.items() if l.startswith("especie")]


def data_sql(coluna):
    """A data chega como número de série do Excel ou como texto."""
    return f"""coalesce(date '1899-12-30' + try_cast(try_cast("{coluna}" as double) as int), try_cast(left("{coluna}", 10) as date),
        try_strptime("{coluna}", '%d/%m/%Y')::date)"""


def baixar(endereco, destino, tentativas=4):
    for n in range(tentativas):
        try:
            with requests.get(endereco, stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(destino, "wb") as f:
                    for parte in r.iter_content(1 << 20):
                        f.write(parte)
            return destino
        except requests.RequestException:
            if n == tentativas - 1:
                raise
            time.sleep(10 * (n + 1))


def ler(con, arquivo, mes):
    """Cria a tabela temporária tmp_afastamentos, com 1 linha por afastamento por incapacidade concedido no mês."""
    con.execute("install excel")
    con.execute("load excel")
    n = achar_cabecalho(con, arquivo)
    con.execute(f"create or replace temp table tmp_origem as from read_xlsx('{arquivo}', range='A{n}:AB2000000', header=true, all_varchar=true, stop_at_empty=true)")
    m, especies = mapear([c[0] for c in con.execute("describe tmp_origem").fetchall()])
    especie = ", ".join(f"""try_cast("{c}" as int)""" for c in especies)  # às vezes só uma das duas colunas traz o código
    con.execute(f"""
        create or replace temp table tmp_afastamentos as
        select
            date '{mes}' as dt_mes,
            coalesce({especie}) = 91 as st_acidente_trabalho,  -- 31 é o auxílio comum e 91 é o ligado ao trabalho
            regexp_extract(upper("{m['cid']}"), '([A-Z][0-9][0-9])', 1) as cd_cid,
            upper(left(trim("{m['sexo']}"), 1)) as tp_sexo,
            upper(strip_accents(trim("{m['uf']}"))) as nm_uf,
            upper(strip_accents(trim("{m['filiacao']}"))) as nm_filiacao,
            date_diff('year', {data_sql(m['nascimento'])}, {data_sql(m['dib'])}) as qt_idade,
            date_diff('day', {data_sql(m['dib'])}, {data_sql(m['dcb'])}) as qt_dia
        from tmp_origem
        where coalesce({especie}) in (31, 91)""")
    con.execute("drop table tmp_origem")
