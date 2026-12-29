"""Custo direto de um afastamento para a empresa. O painel repete a mesma conta no simulador."""
DIAS_EMPRESA = 15   # a empresa paga os 15 primeiros dias; depois disso, o INSS assume
FGTS = 0.08
ADICIONAL = 0.50    # premissa: a ausência é coberta com hora extra, que custa no mínimo 50% a mais


def por_afastamento(salario, dias_inss, adicional=ADICIONAL):
    dia = salario / 30
    pagos = dia * DIAS_EMPRESA                                    # quem está afastado recebe sem trabalhar
    cobertura = dia * (DIAS_EMPRESA + dias_inss) * adicional      # custo a mais de quem cobre
    return (pagos + cobertura) * (1 + FGTS)
