"""Simples Nacional — cálculo de IBS/CBS (LC 214/2025) e base unificada.

Modelo oficial (calculadora RTC 1.7.3, migrações V0050/V0071 e documento 07
da api-simples-nacional; vigência do regime Simples: 2027-01-01):

- Regimes de apuração (REGIME_APURACAO_SIMPLES_NACIONAL):
  1 SN_PLENO         = IBS e CBS pelo Simples (dentro do DAS);
  2 SN_SUBLIMITE     = só a CBS pelo Simples (excesso de sublimite);
                       o IBS é apurado pelo regime regular, fora do evento;
  3 SOMENTE_RECEITA  = optou pelo regime regular de IBS e CBS: só a
                       receita bruta é informada, sem cálculo pelo SN.
  Opção pendente: valores integralmente pendentes/suspensos (PENDENTE ou
  PENDENTE_SUBLIMITE, conforme o regime).
- MEI: baseSN inaplicável (OpcaoSimplesNacional.baseSNInaplicavel) — não
  há apuração de IBS/CBS pelo SN para o MEI neste modelo.
- Não optante: usa o regime regular (endpoint /v1/calcular).
- As alíquotas do Simples (pIBSSN/pCBSSN) são INFORMADAS pelo usuário —
  elas vêm da repartição do DAS/anexos do Simples; a calculadora oficial
  também as recebe como entrada, não as calcula.
- NFS-e: alíquotas com 2 casas, 1 item, sem IS (VSN-035).

Bases unificadas (endpoint oficial /base-calculo/base-calculo-unificada,
exemplo dos docs da RTC, ano 2027, conferido pelo teste diferencial):
  soma    = vProd + vFrete + vSeg + vOutro - vDesc
  baseSN  = soma + vIS (vIS só compõe a partir de 2027)
  baseIS  = soma - vICMS - vFCP (- vPIS - vCOFINS só em 2026)
  baseRG  = baseIS + vIS (vIS só compõe a partir de 2027)
Exemplo 2027: baseRG 870 / baseIS 840 / baseSN 1060.
Mesmo exemplo em 2026: baseRG 784,50 / baseIS 784,50 / baseSN 1030,00
(vIS ignorado em 2026; PIS/COFINS deduzidos).

O cálculo do Simples é 2027 e só como SIMULAÇÃO, com alíquotas nominais
informadas — as taxas oficiais de 2027 ainda não foram publicadas.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from .calc import CENTAVOS, CalculoError, _arredondar

FUNDAMENTO_SIMPLES = (
    "LC 214/2025, arts. 24 e 130 a 133 (Simples Nacional e IBS/CBS); "
    "regimes de apuração da calculadora RTC 1.7.3 (V0071) e NT 2026.005; "
    "alíquotas do Simples (pIBSSN/pCBSSN) informadas pelo usuário."
)
FUNDAMENTO_SIMULADO_SN = (
    "Simulação 2027 com alíquotas nominais informadas pelo usuário. "
    "As taxas de 2027 ainda não foram publicadas pela Receita Federal."
)

REGIMES = {
    1: ("SN_PLENO", "IBS e CBS pelo Simples Nacional"),
    2: ("SN_SUBLIMITE", "CBS pelo Simples; IBS pelo regime regular"),
    3: ("SOMENTE_RECEITA", "Regime regular de IBS e CBS (só receita bruta)"),
}


@dataclass(frozen=True)
class ComponentesBase:
    """Componentes da base de cálculo unificada (NF-e/NFC-e e NFS-e)."""

    v_prod: Decimal
    v_frete: Decimal = Decimal("0")
    v_seg: Decimal = Decimal("0")
    v_outro: Decimal = Decimal("0")
    v_desc: Decimal = Decimal("0")
    v_is: Decimal = Decimal("0")
    v_icms: Decimal = Decimal("0")
    v_fcp: Decimal = Decimal("0")
    v_pis: Decimal = Decimal("0")
    v_cofins: Decimal = Decimal("0")


def base_unificada(comp: ComponentesBase, ano: int) -> dict:
    """Calcula baseRG, baseIS e baseSN (fórmula oficial, docs da RTC)."""
    if ano not in (2026, 2027):
        raise CalculoError(
            f"ano {ano} não suportado para base unificada: só 2026 e 2027"
        )
    for nome, valor in (
        ("v_prod", comp.v_prod),
        ("v_frete", comp.v_frete),
        ("v_seg", comp.v_seg),
        ("v_outro", comp.v_outro),
        ("v_desc", comp.v_desc),
        ("v_is", comp.v_is),
        ("v_icms", comp.v_icms),
        ("v_fcp", comp.v_fcp),
        ("v_pis", comp.v_pis),
        ("v_cofins", comp.v_cofins),
    ):
        if valor < 0:
            raise CalculoError(f"{nome} não pode ser negativo")
    soma = comp.v_prod + comp.v_frete + comp.v_seg + comp.v_outro - comp.v_desc
    # vIS só compõe as bases a partir de 2027 (vigência 2027–2033);
    # em 2026 ele é ignorado. PIS/COFINS são deduzidos só em 2026
    # (vigência 2026–2026); em 2027 deixam de existir e são ignorados.
    base_sn = _arredondar(soma + (comp.v_is if ano == 2027 else Decimal("0")))
    base_is = soma - comp.v_icms - comp.v_fcp
    if ano == 2026:
        base_is -= comp.v_pis + comp.v_cofins
    base_is = _arredondar(base_is)
    base_rg = _arredondar(
        base_is + (comp.v_is if ano == 2027 else Decimal("0"))
    )
    return {
        "base_rg": float(base_rg),
        "base_is": float(base_is),
        "base_sn": float(base_sn),
    }


@dataclass(frozen=True)
class ItemSimples:
    componentes: ComponentesBase
    opcao: str = "me_epp"  # mei | me_epp | pendente | nao_optante
    regime_apuracao: int = 1  # 1 SN_PLENO | 2 SN_SUBLIMITE | 3 SOMENTE_RECEITA
    documento: str = "nfe"  # nfe | nfse
    competencia: str = "2027-03"
    simulado: bool = True
    aliquota_ibs_sn: Decimal | None = None
    aliquota_cbs_sn: Decimal | None = None
    # Alíquotas nominais do regime regular (2027 simulado), necessárias
    # para o IBS fora do SN (regime 2) e para o regime 3.
    aliquota_cbs: Decimal | None = None
    aliquota_ibs_uf: Decimal | None = None
    aliquota_ibs_mun: Decimal | None = None


def _duas_casas(valor: Decimal) -> bool:
    """True se a alíquota em % tem no máximo 2 casas (NFS-e: 1-2V2)."""
    em_pct = valor * 100
    return em_pct == em_pct.quantize(CENTAVOS, rounding=ROUND_HALF_EVEN)


def calcular_simples(item: ItemSimples) -> dict:
    """Calcula IBS/CBS no Simples Nacional. Retorna dict pronto para JSON."""
    if item.opcao not in ("mei", "me_epp", "pendente", "nao_optante"):
        raise CalculoError(
            "opcao inválida: mei, me_epp, pendente ou nao_optante"
        )
    if item.opcao == "nao_optante":
        raise CalculoError(
            "não optante pelo Simples Nacional: use o regime regular "
            "(/v1/calcular)"
        )
    if item.opcao == "mei":
        raise CalculoError(
            "MEI: baseSN inaplicável no modelo oficial (a apuração de "
            "IBS/CBS pelo Simples não se aplica ao MEI)"
        )
    if item.regime_apuracao not in (1, 2, 3):
        raise CalculoError(
            "regime_apuracao inválido: 1 (SN pleno), 2 (sublimite) ou "
            "3 (somente receita / regime regular)"
        )
    if item.documento not in ("nfe", "nfse"):
        raise CalculoError("documento inválido: nfe ou nfse")
    try:
        ano = int(item.competencia[:4])
    except (ValueError, TypeError):
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2027-03)")
    if len(item.competencia) != 7 or item.competencia[4] != "-":
        raise CalculoError("competencia deve ser AAAA-MM (ex.: 2027-03)")
    if ano != 2027:
        raise CalculoError(
            "Simples Nacional: o modelo oficial de apuração de IBS/CBS "
            "começa em 2027-01-01 (em 2026 não há IBS/CBS no Simples)"
        )
    if not item.simulado:
        raise CalculoError(
            "competência 2027 só é aceita como simulação: envie "
            "simulado=true com as alíquotas nominais"
        )

    comp = item.componentes
    if item.documento == "nfse" and comp.v_is > 0:
        raise CalculoError(
            "NFS-e não admite Imposto Seletivo (VSN-035): v_is deve ser 0"
        )
    for nome, aliq in (
        ("aliquota_ibs_sn", item.aliquota_ibs_sn),
        ("aliquota_cbs_sn", item.aliquota_cbs_sn),
    ):
        if aliq is not None and item.documento == "nfse" and not _duas_casas(aliq):
            raise CalculoError(
                f"NFS-e: {nome} deve ter no máximo 2 casas decimais "
                "(pIBSSN/pCBSSN são 1-2V2)"
            )

    bases = base_unificada(comp, ano)
    base_sn = Decimal(str(bases["base_sn"]))
    base_rg = Decimal(str(bases["base_rg"]))

    def _exige(nome: str, valor: Decimal | None) -> Decimal:
        if valor is None:
            raise CalculoError(
                f"regime {item.regime_apuracao}: {nome} é obrigatória "
                "(alíquota nominal informada pelo usuário)"
            )
        if valor < 0:
            raise CalculoError(f"{nome} não pode ser negativa")
        return valor

    v_ibs_sn = Decimal("0")
    v_cbs_sn = Decimal("0")
    v_ibs_regular = Decimal("0")
    v_cbs_regular = Decimal("0")
    status = "devido"

    if item.regime_apuracao == 1:
        p_ibs = _exige("aliquota_ibs_sn", item.aliquota_ibs_sn)
        p_cbs = _exige("aliquota_cbs_sn", item.aliquota_cbs_sn)
        v_ibs_sn = _arredondar(base_sn * p_ibs)
        v_cbs_sn = _arredondar(base_sn * p_cbs)
        rasn = "SN_PLENO" if item.opcao != "pendente" else "PENDENTE"
        if item.opcao == "pendente":
            status = "pendente_suspenso"
    elif item.regime_apuracao == 2:
        p_cbs = _exige("aliquota_cbs_sn", item.aliquota_cbs_sn)
        p_uf = _exige("aliquota_ibs_uf", item.aliquota_ibs_uf)
        p_mun = _exige("aliquota_ibs_mun", item.aliquota_ibs_mun)
        v_cbs_sn = _arredondar(base_sn * p_cbs)
        # IBS regular, fora do evento: componentes arredondados e somados.
        v_ibs_regular = _arredondar(base_rg * p_uf) + _arredondar(
            base_rg * p_mun
        )
        rasn = (
            "SN_SUBLIMITE"
            if item.opcao != "pendente"
            else "PENDENTE_SUBLIMITE"
        )
        if item.opcao == "pendente":
            status = "pendente_suspenso"
    else:
        p_cbs = _exige("aliquota_cbs", item.aliquota_cbs)
        p_uf = _exige("aliquota_ibs_uf", item.aliquota_ibs_uf)
        p_mun = _exige("aliquota_ibs_mun", item.aliquota_ibs_mun)
        v_cbs_regular = _arredondar(base_rg * p_cbs)
        v_ibs_regular = _arredondar(base_rg * p_uf) + _arredondar(
            base_rg * p_mun
        )
        rasn = "SOMENTE_RECEITA"
        status = "somente_receita"

    v_ibs = v_ibs_sn + v_ibs_regular
    v_cbs = v_cbs_sn + v_cbs_regular
    codigo, descricao = REGIMES[item.regime_apuracao]
    return {
        "opcao": item.opcao,
        "regime_apuracao": item.regime_apuracao,
        "regime_apuracao_codigo": codigo,
        "regime_apuracao_descricao": descricao,
        "rasn": rasn,
        "documento": item.documento,
        "competencia": item.competencia,
        "simulado": True,
        "base_sn": float(base_sn),
        "base_rg": float(base_rg),
        "base_is": bases["base_is"],
        "receita_bruta": float(base_sn),
        "aliquotas_sn": {
            "ibs": (
                float(item.aliquota_ibs_sn)
                if item.aliquota_ibs_sn is not None
                else None
            ),
            "cbs": (
                float(item.aliquota_cbs_sn)
                if item.aliquota_cbs_sn is not None
                else None
            ),
        },
        "v_ibs_sn": float(v_ibs_sn),
        "v_cbs_sn": float(v_cbs_sn),
        "v_ibs_regular": float(v_ibs_regular),
        "v_cbs_regular": float(v_cbs_regular),
        "v_ibs": float(v_ibs),
        "v_cbs": float(v_cbs),
        "v_total_tributos": float(v_ibs + v_cbs),
        "status": status,
        "fundamento_legal": FUNDAMENTO_SIMPLES + " " + FUNDAMENTO_SIMULADO_SN,
    }
