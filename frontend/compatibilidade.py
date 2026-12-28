"""Regras de compatibilidade entre painéis fotovoltaicos.

Critérios atuais da seção "Compatibilidade de Painéis":
- Voc, Vmp e Imp: variação máxima de 5% em relação ao painel base.
- Isc: o candidato precisa ter Isc maior que o painel base.
- Potência: diferença máxima de 10%.
"""


def diferenca_percentual(valor_base, valor_candidato):
    """Retorna a diferença percentual absoluta em relação ao painel base."""
    if not valor_base or valor_candidato is None:
        return None
    return round(abs(valor_base - valor_candidato) / valor_base * 100, 2)


def avaliar_compatibilidade(painel_base, painel_candidato):
    """Avalia um candidato contra o painel base e devolve diffs e critérios."""
    diffs = {
        "voc": diferenca_percentual(painel_base["voc_v"], painel_candidato["voc_v"]),
        "vmp": diferenca_percentual(painel_base["vmp_v"], painel_candidato["vmp_v"]),
        "imp": diferenca_percentual(painel_base["imp_a"], painel_candidato["imp_a"]),
        "isc": diferenca_percentual(painel_base["isc_a"], painel_candidato["isc_a"]),
        "potencia": diferenca_percentual(
            painel_base["potencia_wp"], painel_candidato["potencia_wp"]
        ),
    }
    criterios = {
        "voc": diffs["voc"] is not None and diffs["voc"] <= 5.0,
        "vmp": diffs["vmp"] is not None and diffs["vmp"] <= 5.0,
        "imp": diffs["imp"] is not None and diffs["imp"] <= 5.0,
        "isc": (
            painel_base["isc_a"] is not None
            and painel_candidato["isc_a"] is not None
            and painel_candidato["isc_a"] > painel_base["isc_a"]
        ),
        "potencia": diffs["potencia"] is not None and diffs["potencia"] <= 10.0,
    }
    return {
        "painel": painel_candidato,
        "diferencas": diffs,
        "criterios": criterios,
        "compativel": all(criterios.values()),
    }


def buscar_compativeis(painel_base, paineis):
    """Busca todos os painéis compatíveis com o base, sem candidato específico.

    O próprio painel base é excluído pelo ``id`` e painéis com dados
    elétricos faltantes (``None`` no banco) são ignorados, em vez de
    derrubar a busca. O resultado vem ordenado
    do mais próximo para o mais distante: primeiro pela diferença de
    potência e, em caso de empate, pela soma das diferenças elétricas.
    """
    compativeis = []
    for painel in paineis:
        if painel.get("id") == painel_base.get("id"):
            continue
        resultado = avaliar_compatibilidade(painel_base, painel)
        if resultado["compativel"]:
            compativeis.append(resultado)

    def proximidade(resultado):
        diffs = resultado["diferencas"]
        return (
            diffs["potencia"],
            diffs["voc"] + diffs["vmp"] + diffs["imp"] + diffs["isc"],
        )

    return sorted(compativeis, key=proximidade)
