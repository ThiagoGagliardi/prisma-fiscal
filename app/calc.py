"""Cálculo de IBS/CBS — Reforma Tributária (LC 214/2025), regime regular.

Passo 3 do Prisma Fiscal. Cálculo LOCAL, com as alíquotas de referência
de 2026. Nenhuma chamada de rede à calculadora RTC oficial neste passo:
o teste diferencial contra o motor oficial é o próximo passo.

Alíquotas de referência 2026 (NT 2025.002 / RTC 1.7.3, confirmadas pelo
teste diferencial contra a calculadora oficial em 2026-12-06):
- CBS: 0,9%
- IBS: 0,1% — sendo 0,10% de competência das UF e 0,00% dos municípios
  (tabela ALIQUOTA_REFERENCIA da calculadora oficial; endpoints
  /dados-abertos/aliquota-uf e /aliquota-municipio retornam 0,1 e 0,0
  para 2026 em RS/SP/BA e Porto Alegre/São Paulo/Salvador).
  A repartição 0,07%/0,03% usada antes estava errada: o total 0,1%
  batia, mas a divisão UF/município divergia do motor oficial.

Limites honestos:
- Só competência 2026. Competência 2027 só é aceita como SIMULADA, com
  alíquotas nominais informadas pelo usuário, e vem marcada como tal —
  a Receita ainda não publicou as taxas de 2027.
- Só CST 000 (tributado integralmente, sem redução/diferimento) neste passo.
- Imposto Seletivo (IS) não é calculado aqui.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

# Alíquotas de referência 2026 (fração, ex.: 0.009 = 0,9%).
# Corrigidas em 2026-12-06 pelo teste diferencial contra a calculadora
# RTC oficial (ReceitaFederal/calculadora-rtc-regime-regular 1.7.3):
# a divisão anterior (UF 0,07% / município 0,03%) divergia do oficial,
# que usa UF 0,10% / município 0,00% em 2026.
ALIQUOTA_CBS_2026 = Decimal("0.009")
ALIQUOTA_IBS_2026 = Decimal("0.001")
ALIQUOTA_IBS_UF_2026 = Decimal("0.001")
ALIQUOTA_IBS_MUN_2026 = Decimal("0.0000")

ANO_SUPORTADO = 2026

FUNDAMENTO_LEGAL = (
    "LC 214/2025, arts. 3º e 4º (IBS e CBS); alíquotas de referência de 2026 "
    "(CBS 0,9% e IBS 0,1%, sendo 0,10% UF e 0,00% município) conforme "
    "NT 2025.002 e calculadora RTC 1.7.3 (teste diferencial, 2026-12-06)."
)
FUNDAMENTO_SIMULADO = (
    "Simulação com alíquotas nominais informadas pelo usuário. "
    "As taxas de 2027 ainda não foram publicadas pela Receita Federal."
)

CENTAVOS = Decimal("0.01")
QUATRO_CASAS = Decimal("0.0001")


class CalculoError(ValueError):
    """Erro de validação do cálculo (vira 422 na API)."""


@dataclass(frozen=True)
class ItemCalculo:
    valor: Decimal
    cst: str = "000"
    cclass_trib: str = "000001"
    competencia: str = "2026-12"
    descricao: str | None = None
    # Simulação 2027: só usada quando competencia é 2027 e simulado=True.
    simulado: bool = False
    aliquota_cbs: Decimal | None = None
    aliquota_ibs_uf: Decimal | None = None
    aliquota_ibs_mun: Decimal | None = None


def _arredondar(valor: Decimal) -> Decimal:
    return valor.quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def _validar(item: ItemCalculo) -> tuple[int, Decimal, Decimal, Decimal]:
    if item.valor < 0:
        raise CalculoError("valor não pode ser negativo")
    if item.cst != "000":
        raise CalculoError(
            f"CST {item.cst} não suportado neste passo: só CST 000 "
            "(tributado integralmente)"
        )
    if len(item.cclass_trib) != 6 or not item.cclass_trib.isdigit():
        raise CalculoError(
            "cClassTrib deve ter exatamente 6 dígitos (ex.: 000001)"
        )
    try:
        ano = int(item.competencia[:4])
    except (ValueError, TypeError):
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2026-12)")
    if len(item.competencia) != 7 or item.competencia[4] != "-":
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2026-12")
    if ano == ANO_SUPORTADO:
        return ano, ALIQUOTA_CBS_2026, ALIQUOTA_IBS_UF_2026, ALIQUOTA_IBS_MUN_2026
    if ano == 2027:
        if not item.simulado:
            raise CalculoError(
                "competência 2027 só é aceita como simulação: envie "
                "simulado=true com as alíquotas nominais "
                "(aliquota_cbs, aliquota_ibs_uf, aliquota_ibs_mun)"
            )
        if (
            item.aliquota_cbs is None
            or item.aliquota_ibs_uf is None
            or item.aliquota_ibs_mun is None
        ):
            raise CalculoError(
                "simulação 2027 exige aliquota_cbs, aliquota_ibs_uf e "
                "aliquota_ibs_mun"
            )
        return (
            ano,
            item.aliquota_cbs,
            item.aliquota_ibs_uf,
            item.aliquota_ibs_mun,
        )
    raise CalculoError(
        f"competência {item.competencia} não suportada: só 2026 "
        "(e 2027 como simulação)"
    )


def calcular(item: ItemCalculo) -> dict:
    """Calcula CBS/IBS de um item. Retorna dict pronto para JSON."""
    ano, aliq_cbs, aliq_uf, aliq_mun = _validar(item)
    base = _arredondar(item.valor)

    v_cbs = _arredondar(base * aliq_cbs)
    v_ibs_uf = _arredondar(base * aliq_uf)
    v_ibs_total = _arredondar(base * (aliq_uf + aliq_mun))
    # O município fecha a conta, para vIBSUF + vIBSMun == vIBS sempre.
    v_ibs_mun = v_ibs_total - v_ibs_uf

    simulado = ano == 2027
    return {
        "descricao": item.descricao,
        "valor": float(base),
        "base_calculo": float(base),
        "cst": item.cst,
        "cclass_trib": item.cclass_trib,
        "competencia": item.competencia,
        "regime": "regular",
        "simulado": simulado,
        "aliquotas": {
            "cbs": float(aliq_cbs),
            "ibs_uf": float(aliq_uf),
            "ibs_municipio": float(aliq_mun),
            "ibs_total": float(aliq_uf + aliq_mun),
        },
        "v_cbs": float(v_cbs),
        "v_ibs_uf": float(v_ibs_uf),
        "v_ibs_municipio": float(v_ibs_mun),
        "v_ibs": float(v_ibs_total),
        "v_total_tributos": float(v_cbs + v_ibs_total),
        "fundamento_legal": (
            FUNDAMENTO_SIMULADO if simulado else FUNDAMENTO_LEGAL
        ),
        "grupo_ibscbs_xml": gerar_grupo_ibscbs_xml(
            item, base, aliq_cbs, aliq_uf, aliq_mun, v_cbs, v_ibs_uf, v_ibs_mun
        ),
    }


def _fmt(valor: Decimal, casas: int = 2) -> str:
    quantum = Decimal(1).scaleb(-casas)
    return str(valor.quantize(quantum, rounding=ROUND_HALF_UP))


def gerar_grupo_ibscbs_xml(
    item: ItemCalculo,
    base: Decimal,
    aliq_cbs: Decimal,
    aliq_uf: Decimal,
    aliq_mun: Decimal,
    v_cbs: Decimal,
    v_ibs_uf: Decimal,
    v_ibs_mun: Decimal,
) -> str:
    """Gera o grupo IBSCBS no formato do sped-nfe (NT 2025.002).

    Mesma ordem de tags do TraitTagDetIBSCBS do sped-nfe:
    IBSCBS > CST, cClassTrib, gIBSCBS > vBC, gIBSUF, gIBSMun, gCBS, vIBS.
    """
    return (
        "<IBSCBS>"
        f"<CST>{item.cst}</CST>"
        f"<cClassTrib>{item.cclass_trib}</cClassTrib>"
        "<gIBSCBS>"
        f"<vBC>{_fmt(base)}</vBC>"
        "<gIBSUF>"
        f"<pIBSUF>{_fmt(aliq_uf * 100, 4)}</pIBSUF>"
        f"<vIBSUF>{_fmt(v_ibs_uf)}</vIBSUF>"
        "</gIBSUF>"
        "<gIBSMun>"
        f"<pIBSMun>{_fmt(aliq_mun * 100, 4)}</pIBSMun>"
        f"<vIBSMun>{_fmt(v_ibs_mun)}</vIBSMun>"
        "</gIBSMun>"
        "<gCBS>"
        f"<pCBS>{_fmt(aliq_cbs * 100, 4)}</pCBS>"
        f"<vCBS>{_fmt(v_cbs)}</vCBS>"
        "</gCBS>"
        f"<vIBS>{_fmt(v_ibs_uf + v_ibs_mun)}</vIBS>"
        "</gIBSCBS>"
        "</IBSCBS>"
    )


def somar_totais(resultados: list[dict]) -> dict:
    """Soma os valores de uma lista de resultados de calcular()."""
    total = {
        "itens": len(resultados),
        "base_calculo": 0.0,
        "v_cbs": 0.0,
        "v_ibs_uf": 0.0,
        "v_ibs_municipio": 0.0,
        "v_ibs": 0.0,
        "v_total_tributos": 0.0,
    }
    for r in resultados:
        for chave in (
            "base_calculo",
            "v_cbs",
            "v_ibs_uf",
            "v_ibs_municipio",
            "v_ibs",
            "v_total_tributos",
        ):
            total[chave] = round(total[chave] + r[chave], 2)
    return total
