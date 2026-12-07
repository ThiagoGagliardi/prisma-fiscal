"""Testes do cálculo IBS/CBS 2026 — casos reais de 2026.

Alíquotas de referência 2026: CBS 0,9%, IBS 0,1% (UF 0,10% + município 0,00%),
conforme a calculadora RTC oficial (teste diferencial, 2026-12-06).
"""

from decimal import Decimal

import pytest

from app.calc import CalculoError, ItemCalculo, calcular, somar_totais


def test_caso_base_100_reais():
    r = calcular(ItemCalculo(valor=Decimal("100.00")))
    assert r["v_cbs"] == 0.90
    assert r["v_ibs"] == 0.10
    assert r["v_ibs_uf"] == 0.10
    assert r["v_ibs_municipio"] == 0.00
    assert r["v_total_tributos"] == 1.00
    assert r["base_calculo"] == 100.00
    assert r["simulado"] is False
    assert r["regime"] == "regular"
    assert r["cst"] == "000"


def test_caso_1000_reais():
    r = calcular(ItemCalculo(valor=Decimal("1000.00")))
    assert r["v_cbs"] == 9.00
    assert r["v_ibs"] == 1.00
    assert r["v_ibs_uf"] == 1.00
    assert r["v_ibs_municipio"] == 0.00


def test_valor_zero_zera_tributos():
    r = calcular(ItemCalculo(valor=Decimal("0")))
    assert r["v_cbs"] == 0.0
    assert r["v_ibs"] == 0.0
    assert r["v_total_tributos"] == 0.0


def test_arredondamento_meio_para_cima():
    # 33,33 x 0,9% = 0,29997 -> 0,30 ; IBS 0,03333 -> 0,03
    r = calcular(ItemCalculo(valor=Decimal("33.33")))
    assert r["v_cbs"] == 0.30
    assert r["v_ibs"] == 0.03
    # A decomposição do IBS sempre fecha com o total.
    assert r["v_ibs_uf"] + r["v_ibs_municipio"] == r["v_ibs"]


def test_cst_diferente_de_000_rejeitado():
    with pytest.raises(CalculoError, match="não suportado"):
        calcular(ItemCalculo(valor=Decimal("100"), cst="010"))


def test_cclass_trib_invalido():
    with pytest.raises(CalculoError, match="6 dígitos"):
        calcular(ItemCalculo(valor=Decimal("100"), cclass_trib="123"))
    with pytest.raises(CalculoError, match="6 dígitos"):
        calcular(ItemCalculo(valor=Decimal("100"), cclass_trib="abcdef"))


def test_valor_negativo_rejeitado():
    with pytest.raises(CalculoError, match="negativo"):
        calcular(ItemCalculo(valor=Decimal("-1")))


def test_competencia_2027_sem_simulacao_rejeitada():
    with pytest.raises(CalculoError, match="simulação"):
        calcular(ItemCalculo(valor=Decimal("100"), competencia="2027-01"))


def test_competencia_2027_simulada_com_aliquotas_nominais():
    r = calcular(
        ItemCalculo(
            valor=Decimal("100"),
            competencia="2027-01",
            simulado=True,
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.141"),
            aliquota_ibs_mun=Decimal("0.060"),
        )
    )
    assert r["simulado"] is True
    assert r["v_cbs"] == 8.80
    assert r["v_ibs"] == 20.10
    assert "Simulação" in r["fundamento_legal"]


def test_competencia_2025_rejeitada():
    with pytest.raises(CalculoError, match="não suportada"):
        calcular(ItemCalculo(valor=Decimal("100"), competencia="2025-12"))


def test_xml_grupo_ibscbs_contem_tags_do_sped_nfe():
    r = calcular(
        ItemCalculo(valor=Decimal("100.00"), cclass_trib="000001")
    )
    xml = r["grupo_ibscbs_xml"]
    assert xml.startswith("<IBSCBS>")
    assert "<CST>000</CST>" in xml
    assert "<cClassTrib>000001</cClassTrib>" in xml
    assert "<vBC>100.00</vBC>" in xml
    assert "<pIBSUF>0.1000</pIBSUF>" in xml
    assert "<vIBSUF>0.10</vIBSUF>" in xml
    assert "<pIBSMun>0.0000</pIBSMun>" in xml
    assert "<vIBSMun>0.00</vIBSMun>" in xml
    assert "<pCBS>0.9000</pCBS>" in xml
    assert "<vCBS>0.90</vCBS>" in xml
    assert "<vIBS>0.10</vIBS>" in xml
    assert xml.endswith("</IBSCBS>")


def test_somar_totais():
    resultados = [
        calcular(ItemCalculo(valor=Decimal("100"))),
        calcular(ItemCalculo(valor=Decimal("200"))),
    ]
    totais = somar_totais(resultados)
    assert totais["itens"] == 2
    assert totais["base_calculo"] == 300.00
    assert totais["v_cbs"] == 2.70
    assert totais["v_ibs"] == 0.30
    assert totais["v_total_tributos"] == 3.00
