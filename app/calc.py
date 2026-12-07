"""Cálculo de IBS/CBS — Reforma Tributária (LC 214/2025), regime regular.

Passo 3 do Prisma Fiscal + ampliação de cobertura (CST 200, IS).
Cálculo LOCAL, com as alíquotas de referência de 2026. Nenhuma chamada
de rede à calculadora RTC oficial neste passo: a validação é o teste
diferencial contra o motor oficial (docs/teste-diferencial-rtc.md).

Política numérica (igual à oficial, ADR003 da calculadora RTC 1.7.3):
- arredondamento HALF_EVEN (ABNT NBR 5891);
- cada número publicado é arredondado uma vez: valor monetário a 2 casas,
  alíquota efetiva a 4 casas, e é a alíquota publicada que multiplica a base;
- somas usam os valores publicados: vIBS = vIBSUF + vIBSMun.

Alíquotas de referência 2026 (NT 2025.002 / RTC 1.7.3, confirmadas pelo
teste diferencial contra a calculadora oficial em 2026-12-06):
- CBS: 0,9%
- IBS: 0,1% — sendo 0,10% de competência das UF e 0,00% dos municípios.

Cobertura:
- CST 000 (tributado integralmente) e CST 200 (alíquota reduzida).
  No CST 200 a redução é da ALÍQUOTA: alíquota efetiva = nominal x
  (1 - pRedAliq/100); a base (vBC) continua integral. O percentual vem
  da tabela oficial (app/tabelas.py, PERCENTUAL_REDUCAO da RTC 1.7.3)
  quando o cClassTrib é conhecido, ou informado explicitamente.
- Imposto Seletivo (IS): só competência 2027 (vigência do IS na tabela
  TRIBUTO da RTC: 2027-01-01), só como simulação, com alíquota
  ad valorem nominal informada. vIS = base IS x alíquota; a base do
  IBS/CBS é a base do IS somada ao vIS (exemplo oficial da RTC).

Limites honestos:
- Só competência 2026. Competência 2027 só é aceita como SIMULADA, com
  alíquotas nominais informadas pelo usuário, e vem marcada como tal —
  a Receita ainda não publicou as taxas de 2027.
- Só CST 000 e 200. Demais tratamentos (diferimento, monofasia, isenção,
  alíquota zero etc.) não são calculados aqui.
- Imposto Seletivo só com alíquota ad valorem informada (sem tabela de
  alíquotas por NCM/NBS — a oficial também exige alíquotas nominais em 2027).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from .tabelas import reducao_cst200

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
FUNDAMENTO_CST200 = (
    "LC 214/2025, art. 125 e Anexos I a XV (alíquotas reduzidas); "
    "redução de alíquota conforme tabela PERCENTUAL_REDUCAO da "
    "calculadora RTC 1.7.3."
)
FUNDAMENTO_IS = (
    "LC 214/2025, arts. 149 a 153 (Imposto Seletivo); alíquota ad valorem "
    "nominal informada pelo usuário (vigência do IS a partir de 2027)."
)

CENTAVOS = Decimal("0.01")
QUATRO_CASAS = Decimal("0.0001")
CEM = Decimal("100")


class CalculoError(ValueError):
    """Erro de validação do cálculo (vira 422 na API)."""


@dataclass(frozen=True)
class ImpostoSeletivo:
    """Imposto Seletivo de um item (só 2027 simulado).

    cst: só "000" (tributado com IS, SITR 19/27 da RTC, vigência 2027).
    base_calculo: base do IS; padrão = valor do item.
    aliquota_ad_valorem: fração (ex.: 0.10 = 10%), informada pelo usuário.
    """

    cst: str = "000"
    cclass_trib: str = "000001"
    base_calculo: Decimal | None = None
    aliquota_ad_valorem: Decimal | None = None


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
    # CST 200: percentual de redução da alíquota (0-100). Se None, usa a
    # tabela oficial pelo cClassTrib; se o código não está na tabela, é
    # obrigatório informar.
    percentual_reducao: Decimal | None = None
    imposto_seletivo: ImpostoSeletivo | None = None


def _arredondar(valor: Decimal) -> Decimal:
    """Arredonda um valor monetário a 2 casas, HALF_EVEN (ADR003)."""
    return valor.quantize(CENTAVOS, rounding=ROUND_HALF_EVEN)


def _arredondar_aliquota(valor: Decimal) -> Decimal:
    """Arredonda uma alíquota publicada a 4 casas, HALF_EVEN (ADR003)."""
    return valor.quantize(QUATRO_CASAS, rounding=ROUND_HALF_EVEN)


def _validar(item: ItemCalculo) -> tuple[int, Decimal, Decimal, Decimal, Decimal]:
    """Valida o item. Retorna (ano, aliq_cbs, aliq_uf, aliq_mun, p_red)."""
    if item.valor < 0:
        raise CalculoError("valor não pode ser negativo")
    if item.cst not in ("000", "200"):
        raise CalculoError(
            f"CST {item.cst} não suportado: só CST 000 (integral) e "
            "CST 200 (alíquota reduzida)"
        )
    if len(item.cclass_trib) != 6 or not item.cclass_trib.isdigit():
        raise CalculoError(
            "cClassTrib deve ter exatamente 6 dígitos (ex.: 000001)"
        )
    if item.cst == "200" and not item.cclass_trib.startswith("200"):
        raise CalculoError(
            "CST 200 exige cClassTrib iniciado por 200 "
            f"(recebido {item.cclass_trib})"
        )
    if item.cst == "000" and not item.cclass_trib.startswith("000"):
        raise CalculoError(
            "CST 000 exige cClassTrib iniciado por 000 "
            f"(recebido {item.cclass_trib})"
        )

    p_red = Decimal("0")
    if item.cst == "200":
        if item.percentual_reducao is not None:
            p_red = item.percentual_reducao
            if p_red < 0 or p_red > 100:
                raise CalculoError(
                    "percentual_reducao deve estar entre 0 e 100"
                )
        else:
            oficial = reducao_cst200(item.cclass_trib)
            if oficial is None:
                raise CalculoError(
                    f"cClassTrib {item.cclass_trib} não está na tabela "
                    "oficial de reduções: informe percentual_reducao "
                    "(0 a 100)"
                )
            p_red = oficial

    if item.imposto_seletivo is not None:
        is_ = item.imposto_seletivo
        if is_.cst != "000":
            raise CalculoError(
                "Imposto Seletivo: só CST 000 (tributado com IS)"
            )
        if len(is_.cclass_trib) != 6 or not is_.cclass_trib.isdigit():
            raise CalculoError(
                "cClassTrib do IS deve ter exatamente 6 dígitos"
            )
        if is_.aliquota_ad_valorem is None:
            raise CalculoError(
                "Imposto Seletivo exige aliquota_ad_valorem informada "
                "(fração, ex.: 0.10 = 10%)"
            )
        if is_.aliquota_ad_valorem < 0:
            raise CalculoError(
                "aliquota_ad_valorem do IS não pode ser negativa"
            )
        base_is = (
            is_.base_calculo if is_.base_calculo is not None else item.valor
        )
        if base_is < 0:
            raise CalculoError("base do IS não pode ser negativa")

    try:
        ano = int(item.competencia[:4])
    except (ValueError, TypeError):
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2026-12)")
    if len(item.competencia) != 7 or item.competencia[4] != "-":
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2026-12")
    if item.imposto_seletivo is not None and ano != 2027:
        raise CalculoError(
            "Imposto Seletivo só existe a partir de 2027 (vigência do IS "
            "na calculadora oficial): use competência 2027 simulada"
        )
    if ano == ANO_SUPORTADO:
        return ano, ALIQUOTA_CBS_2026, ALIQUOTA_IBS_UF_2026, ALIQUOTA_IBS_MUN_2026, p_red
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
            p_red,
        )
    raise CalculoError(
        f"competência {item.competencia} não suportada: só 2026 "
        "(e 2027 como simulação)"
    )


def calcular(item: ItemCalculo) -> dict:
    """Calcula CBS/IBS (e IS, se houver) de um item. Retorna dict pronto para JSON."""
    ano, aliq_cbs, aliq_uf, aliq_mun, p_red = _validar(item)

    # Imposto Seletivo: vIS publicado compõe a base do IBS/CBS (ADR003).
    v_is = Decimal("0")
    base_is = None
    if item.imposto_seletivo is not None:
        is_ = item.imposto_seletivo
        base_is = _arredondar(
            is_.base_calculo if is_.base_calculo is not None else item.valor
        )
        v_is = _arredondar(base_is * is_.aliquota_ad_valorem)

    # Base do IBS/CBS: valor do item + vIS (quando há IS).
    base = _arredondar(item.valor + v_is)

    # Alíquotas efetivas (publicadas, 4 casas): nominal x (1 - pRed/100).
    fator = (CEM - p_red) / CEM
    aliq_cbs_efet = _arredondar_aliquota(aliq_cbs * fator)
    aliq_uf_efet = _arredondar_aliquota(aliq_uf * fator)
    aliq_mun_efet = _arredondar_aliquota(aliq_mun * fator)

    v_cbs = _arredondar(base * aliq_cbs_efet)
    v_ibs_uf = _arredondar(base * aliq_uf_efet)
    v_ibs_mun = _arredondar(base * aliq_mun_efet)
    # Somas usam os valores publicados (ADR003): vIBS = vIBSUF + vIBSMun.
    v_ibs_total = v_ibs_uf + v_ibs_mun

    simulado = ano == 2027
    fundamento = FUNDAMENTO_SIMULADO if simulado else FUNDAMENTO_LEGAL
    if item.cst == "200":
        fundamento += " " + FUNDAMENTO_CST200
    if item.imposto_seletivo is not None:
        fundamento += " " + FUNDAMENTO_IS

    resultado = {
        "descricao": item.descricao,
        "valor": float(_arredondar(item.valor)),
        "base_calculo": float(base),
        "cst": item.cst,
        "cclass_trib": item.cclass_trib,
        "competencia": item.competencia,
        "regime": "regular",
        "simulado": simulado,
        "percentual_reducao": float(p_red) if item.cst == "200" else 0.0,
        "aliquotas": {
            "cbs": float(aliq_cbs),
            "ibs_uf": float(aliq_uf),
            "ibs_municipio": float(aliq_mun),
            "ibs_total": float(aliq_uf + aliq_mun),
        },
        "aliquotas_efetivas": {
            "cbs": float(aliq_cbs_efet),
            "ibs_uf": float(aliq_uf_efet),
            "ibs_municipio": float(aliq_mun_efet),
            "ibs_total": float(aliq_uf_efet + aliq_mun_efet),
        },
        "v_cbs": float(v_cbs),
        "v_ibs_uf": float(v_ibs_uf),
        "v_ibs_municipio": float(v_ibs_mun),
        "v_ibs": float(v_ibs_total),
        "v_total_tributos": float(v_cbs + v_ibs_total + v_is),
        "fundamento_legal": fundamento,
        "grupo_ibscbs_xml": gerar_grupo_ibscbs_xml(
            item, base, aliq_cbs, aliq_uf, aliq_mun,
            aliq_cbs_efet, aliq_uf_efet, aliq_mun_efet,
            v_cbs, v_ibs_uf, v_ibs_mun, p_red,
        ),
    }
    if item.imposto_seletivo is not None:
        is_ = item.imposto_seletivo
        resultado["imposto_seletivo"] = {
            "cst": is_.cst,
            "cclass_trib": is_.cclass_trib,
            "base_calculo": float(base_is),
            "aliquota_ad_valorem": float(is_.aliquota_ad_valorem),
            "v_is": float(v_is),
        }
        resultado["grupo_is_xml"] = gerar_grupo_is_xml(
            is_, base_is, v_is
        )
    return resultado


def _fmt(valor: Decimal, casas: int = 2) -> str:
    quantum = Decimal(1).scaleb(-casas)
    return str(valor.quantize(quantum, rounding=ROUND_HALF_EVEN))


def _g_red_xml(p_red: Decimal, aliq_efet: Decimal) -> str:
    """Grupo gRed do CST 200 (NT 2025.002): pRedAliq e pAliqEfet."""
    return (
        "<gRed>"
        f"<pRedAliq>{_fmt(p_red, 2)}</pRedAliq>"
        f"<pAliqEfet>{_fmt(aliq_efet * CEM, 4)}</pAliqEfet>"
        "</gRed>"
    )


def gerar_grupo_ibscbs_xml(
    item: ItemCalculo,
    base: Decimal,
    aliq_cbs_nom: Decimal,
    aliq_uf_nom: Decimal,
    aliq_mun_nom: Decimal,
    aliq_cbs: Decimal,
    aliq_uf: Decimal,
    aliq_mun: Decimal,
    v_cbs: Decimal,
    v_ibs_uf: Decimal,
    v_ibs_mun: Decimal,
    p_red: Decimal = Decimal("0"),
) -> str:
    """Gera o grupo IBSCBS no formato do sped-nfe (NT 2025.002).

    Mesma ordem de tags do TraitTagDetIBSCBS do sped-nfe:
    IBSCBS > CST, cClassTrib, gIBSCBS > vBC, gIBSUF, gIBSMun, gCBS, vIBS.
    No CST 200, cada grupo (gIBSUF, gIBSMun, gCBS) traz gRed com a
    alíquota efetiva; os campos p* trazem a alíquota nominal.
    As alíquotas efetivas recebidas aqui já são as publicadas (4 casas).
    """
    gred_uf = _g_red_xml(p_red, aliq_uf) if p_red > 0 else ""
    gred_mun = _g_red_xml(p_red, aliq_mun) if p_red > 0 else ""
    gred_cbs = _g_red_xml(p_red, aliq_cbs) if p_red > 0 else ""
    return (
        "<IBSCBS>"
        f"<CST>{item.cst}</CST>"
        f"<cClassTrib>{item.cclass_trib}</cClassTrib>"
        "<gIBSCBS>"
        f"<vBC>{_fmt(base)}</vBC>"
        "<gIBSUF>"
        f"<pIBSUF>{_fmt(aliq_uf_nom * 100, 4)}</pIBSUF>"
        f"{gred_uf}"
        f"<vIBSUF>{_fmt(v_ibs_uf)}</vIBSUF>"
        "</gIBSUF>"
        "<gIBSMun>"
        f"<pIBSMun>{_fmt(aliq_mun_nom * 100, 4)}</pIBSMun>"
        f"{gred_mun}"
        f"<vIBSMun>{_fmt(v_ibs_mun)}</vIBSMun>"
        "</gIBSMun>"
        "<gCBS>"
        f"<pCBS>{_fmt(aliq_cbs_nom * 100, 4)}</pCBS>"
        f"{gred_cbs}"
        f"<vCBS>{_fmt(v_cbs)}</vCBS>"
        "</gCBS>"
        f"<vIBS>{_fmt(v_ibs_uf + v_ibs_mun)}</vIBS>"
        "</gIBSCBS>"
        "</IBSCBS>"
    )


def gerar_grupo_is_xml(
    is_: ImpostoSeletivo,
    base_is: Decimal,
    v_is: Decimal,
) -> str:
    """Gera o grupo IS no formato do sped-nfe (NT 2025.002).

    Mesma ordem de tags do TraitTagDetIS do sped-nfe:
    IS > CSTIS, cClassTribIS, vBCIS, pIS, vIS.
    """
    return (
        "<IS>"
        f"<CSTIS>{is_.cst}</CSTIS>"
        f"<cClassTribIS>{is_.cclass_trib}</cClassTribIS>"
        f"<vBCIS>{_fmt(base_is)}</vBCIS>"
        f"<pIS>{_fmt(is_.aliquota_ad_valorem * 100, 4)}</pIS>"
        f"<vIS>{_fmt(v_is)}</vIS>"
        "</IS>"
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
        "v_is": 0.0,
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
        if "imposto_seletivo" in r:
            total["v_is"] = round(
                total["v_is"] + r["imposto_seletivo"]["v_is"], 2
            )
    return total
