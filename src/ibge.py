"""Busca no IBGE quantos empregados com carteira existem em cada estado, por sexo, e o salário médio."""
import requests

API = "https://servicodados.ibge.gov.br/api/v3/agregados/"
LOCAIS = "localidades=N1[all]|N3[all]"
CARTEIRA = "31722,31728"  # setor privado e setor público, com carteira assinada


def consultar(caminho):
    """Lista de (categorias, local, {período: valor})."""
    r = requests.get(API + caminho, timeout=60)
    r.raise_for_status()
    saida = []
    for resultado in r.json()[0]["resultados"]:
        categorias = [next(iter(c["categoria"])) for c in resultado["classificacoes"]]
        for s in resultado["series"]:
            saida.append((categorias, s["localidade"]["nome"], {p: float(v) for p, v in s["serie"].items() if v.replace(".", "").isdigit()}))
    return saida


def empregos(consultar=consultar):
    """Uma linha por local e sexo. A pesquisa trimestral dá o total; o Censo 2022 dá a parte de mulheres e homens."""
    total, trimestres = {}, set()
    for _, local, serie in consultar(f"4097/periodos/-4/variaveis/4090?{LOCAIS}&classificacao=11913[{CARTEIRA}]"):
        total[local] = total.get(local, 0) + sum(serie.values()) / len(serie) * 1000
        trimestres |= set(serie)
    salario = {local: serie[max(serie)] for _, local, serie in consultar(f"5440/periodos/-1/variaveis/5932?{LOCAIS}&classificacao=11913[31722]")}
    censo = {}
    for (_, sexo, _), local, serie in consultar(f"10261/periodos/2022/variaveis/4090?{LOCAIS}&classificacao=11913[31722]|2[4,5]|86[95251]"):
        censo[local, {"4": "M", "5": "F"}[sexo]] = serie["2022"]
    return [(local, sexo, round(total[local] * censo[local, sexo] / (censo[local, "F"] + censo[local, "M"])), salario[local], max(trimestres))
            for local in total for sexo in "FM"]
