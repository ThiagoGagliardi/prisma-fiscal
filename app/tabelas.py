"""Tabelas oficiais usadas pelo cálculo (fonte: calculadora RTC 1.7.3).

Reduções de alíquota do CST 200, extraídas da tabela PERCENTUAL_REDUCAO
do banco da calculadora oficial (ReceitaFederal/calculadora-rtc-regime-regular,
release 1.7.3, banco V0074), filtradas pela situação tributária CST 200
(SITR_ID = 4, "Alíquota reduzida", vigência 2026-01-01). O percentual é o
mesmo para CBS, IBS-UF e IBS-município em cada código.

A redução é da ALÍQUOTA, não da base: a alíquota efetiva é a nominal
multiplicada por (1 - pRedAliq/100), e a base de cálculo (vBC) continua
integral (exemplo oficial: cClassTrib 200028, redução 60%, base 1.200,
CBS nominal 8,8% -> efetiva 3,52% -> vCBS 42,24).

Códigos sem redução cadastrada (> 0) não estão aqui: para eles o usuário
precisa informar percentual_reducao explicitamente.
"""

from __future__ import annotations

from decimal import Decimal

# cClassTrib -> percentual de redução da alíquota (0-100).
REDUCOES_CST200: dict[str, Decimal] = {
    "200001": Decimal("100"),
    "200002": Decimal("100"),
    "200003": Decimal("100"),
    "200004": Decimal("100"),
    "200005": Decimal("100"),
    "200006": Decimal("100"),
    "200007": Decimal("100"),
    "200008": Decimal("100"),
    "200009": Decimal("100"),
    "200010": Decimal("100"),
    "200011": Decimal("100"),
    "200012": Decimal("100"),
    "200013": Decimal("100"),
    "200014": Decimal("100"),
    "200015": Decimal("100"),
    "200016": Decimal("100"),
    "200017": Decimal("100"),
    "200018": Decimal("100"),
    "200019": Decimal("100"),
    "200020": Decimal("100"),
    "200021": Decimal("100"),
    "200022": Decimal("100"),
    "200023": Decimal("100"),
    "200024": Decimal("100"),
    "200025": Decimal("100"),
    "200026": Decimal("80"),
    "200027": Decimal("70"),
    "200028": Decimal("60"),
    "200029": Decimal("60"),
    "200030": Decimal("60"),
    "200031": Decimal("60"),
    "200032": Decimal("60"),
    "200033": Decimal("60"),
    "200034": Decimal("60"),
    "200035": Decimal("60"),
    "200036": Decimal("60"),
    "200037": Decimal("60"),
    "200038": Decimal("60"),
    "200039": Decimal("60"),
    "200040": Decimal("60"),
    "200041": Decimal("60"),
    "200042": Decimal("60"),
    "200043": Decimal("60"),
    "200044": Decimal("60"),
    "200045": Decimal("60"),
    "200046": Decimal("50"),
    "200047": Decimal("40"),
    "200048": Decimal("40"),
    "200049": Decimal("40"),
    "200050": Decimal("40"),
    "200051": Decimal("40"),
    "200052": Decimal("30"),
    "200054": Decimal("100"),
}


def reducao_cst200(cclass_trib: str) -> Decimal | None:
    """Retorna o percentual de redução oficial de um cClassTrib CST 200, ou None."""
    return REDUCOES_CST200.get(cclass_trib)
