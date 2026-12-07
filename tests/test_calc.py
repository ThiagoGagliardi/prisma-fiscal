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


def test_arredondamento_half_even():
    # 33,33 x 0,9% = 0,29997 -> 0,30 ; IBS 0,03333 -> 0,03
    r = calcular(ItemCalculo(valor=Decimal("33.33")))
    assert r["v_cbs"] == 0.30
    assert r["v_ibs"] == 0.03
    # A decomposição do IBS sempre fecha com o total.
    assert r["v_ibs_uf"] + r["v_ibs_municipio"] == r["v_ibs"]


def test_arredondamento_half_even_empate():
    # ADR003 da RTC: HALF_EVEN. 125 x 0,9% = 1,125 -> 1,12 (par);
    # 125 x 0,1% = 0,125 -> 0,12 (par). HALF_UP daria 1,13 e 0,13.
    r = calcular(ItemCalculo(valor=Decimal("125")))
    assert r["v_cbs"] == 1.12
    assert r["v_ibs_uf"] == 0.12
    assert r["v_ibs"] == 0.12


def test_ibs_soma_dos_componentes_publicados():
    # ADR003: vIBS = vIBSUF + vIBSMun (valores publicados).
    # Base 165, 2027 simulado, nominais 8,8% / 0,05% / 0,05%:
    # UF 0,0825 -> 0,08; Mun 0,0825 -> 0,08; vIBS = 0,16 (não 0,17).
    r = calcular(
        ItemCalculo(
            valor=Decimal("165"),
            competencia="2027-01",
            simulado=True,
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.0005"),
            aliquota_ibs_mun=Decimal("0.0005"),
        )
    )
    assert r["v_ibs_uf"] == 0.08
    assert r["v_ibs_municipio"] == 0.08
    assert r["v_ibs"] == 0.16
    assert r["v_cbs"] == 14.52


def test_cst_diferente_de_000_e_200_rejeitado():
    with pytest.raises(CalculoError, match="não suportado"):
        calcular(ItemCalculo(valor=Decimal("100"), cst="010"))


def test_cst200_educacao_60_porcento_2026():
    # 200028, redução 60% (tabela oficial): CBS 0,9% -> 0,36%;
    # IBS UF 0,1% -> 0,04%; município 0,00%.
    r = calcular(
        ItemCalculo(valor=Decimal("100"), cst="200", cclass_trib="200028")
    )
    assert r["percentual_reducao"] == 60.0
    assert r["aliquotas_efetivas"]["cbs"] == 0.0036
    assert r["aliquotas_efetivas"]["ibs_uf"] == 0.0004
    assert r["v_cbs"] == 0.36
    assert r["v_ibs_uf"] == 0.04
    assert r["v_ibs_municipio"] == 0.00
    assert r["v_ibs"] == 0.04
    assert r["v_total_tributos"] == 0.40
    assert r["base_calculo"] == 100.00  # a base continua integral
    xml = r["grupo_ibscbs_xml"]
    assert "<CST>200</CST>" in xml
    assert "<pRedAliq>60.00</pRedAliq>" in xml
    assert "<pAliqEfet>0.3600</pAliqEfet>" in xml  # CBS efetiva


def test_cst200_cesta_basica_100_porcento_zera():
    # 200003, redução 100%: tributos zerados, base integral.
    r = calcular(
        ItemCalculo(valor=Decimal("100"), cst="200", cclass_trib="200003")
    )
    assert r["v_cbs"] == 0.0
    assert r["v_ibs"] == 0.0
    assert r["v_total_tributos"] == 0.0
    assert r["base_calculo"] == 100.00


def test_cst200_codigo_desconhecido_exige_percentual():
    with pytest.raises(CalculoError, match="percentual_reducao"):
        calcular(
            ItemCalculo(valor=Decimal("100"), cst="200", cclass_trib="200099")
        )
    r = calcular(
        ItemCalculo(
            valor=Decimal("100"),
            cst="200",
            cclass_trib="200099",
            percentual_reducao=Decimal("50"),
        )
    )
    assert r["v_cbs"] == 0.45
    assert r["v_ibs_uf"] == 0.05


def test_cst200_exige_cclass_iniciado_por_200():
    with pytest.raises(CalculoError, match="iniciado por 200"):
        calcular(
            ItemCalculo(valor=Decimal("100"), cst="200", cclass_trib="000001")
        )


def test_cst200_t6_2027_simulado_caso_oficial():
    # T6 do teste diferencial: base 1200, 200028 (60%), nominais
    # CBS 8,8% / IBS UF 0,05% / Mun 0,05% -> CBS 42,24 / IBS 0,48.
    r = calcular(
        ItemCalculo(
            valor=Decimal("1200"),
            cst="200",
            cclass_trib="200028",
            competencia="2027-03",
            simulado=True,
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.0005"),
            aliquota_ibs_mun=Decimal("0.0005"),
        )
    )
    assert r["v_cbs"] == 42.24
    assert r["v_ibs_uf"] == 0.24
    assert r["v_ibs_municipio"] == 0.24
    assert r["v_ibs"] == 0.48
    xml = r["grupo_ibscbs_xml"]
    assert "<pCBS>8.8000</pCBS>" in xml  # nominal
    assert "<pAliqEfet>3.5200</pAliqEfet>" in xml  # efetiva
    assert "<pAliqEfet>0.0200</pAliqEfet>" in xml  # IBS efetiva


def test_is_2027_simulado_exemplo_oficial():
    # Exemplo dos docs da RTC (item 2, cerveja): base IS 150, ad valorem
    # 10% -> vIS 15,00; base IBS/CBS = 150 + 15 = 165; nominais 2027
    # 8,8% / 0,05% / 0,05% -> CBS 14,52 / IBS 0,16.
    from app.calc import ImpostoSeletivo

    r = calcular(
        ItemCalculo(
            valor=Decimal("150"),
            competencia="2027-03",
            simulado=True,
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.0005"),
            aliquota_ibs_mun=Decimal("0.0005"),
            imposto_seletivo=ImpostoSeletivo(
                aliquota_ad_valorem=Decimal("0.10")
            ),
        )
    )
    assert r["imposto_seletivo"]["v_is"] == 15.00
    assert r["imposto_seletivo"]["base_calculo"] == 150.00
    assert r["base_calculo"] == 165.00
    assert r["v_cbs"] == 14.52
    assert r["v_ibs"] == 0.16
    assert r["v_total_tributos"] == 29.68
    xml = r["grupo_is_xml"]
    assert xml.startswith("<IS>")
    assert "<CSTIS>000</CSTIS>" in xml
    assert "<cClassTribIS>000001</cClassTribIS>" in xml
    assert "<vBCIS>150.00</vBCIS>" in xml
    assert "<pIS>10.0000</pIS>" in xml
    assert "<vIS>15.00</vIS>" in xml


def test_is_em_2026_rejeitado():
    from app.calc import ImpostoSeletivo

    with pytest.raises(CalculoError, match="2027"):
        calcular(
            ItemCalculo(
                valor=Decimal("150"),
                imposto_seletivo=ImpostoSeletivo(
                    aliquota_ad_valorem=Decimal("0.10")
                ),
            )
        )


def test_is_sem_aliquota_rejeitado():
    from app.calc import ImpostoSeletivo

    with pytest.raises(CalculoError, match="aliquota_ad_valorem"):
        calcular(
            ItemCalculo(
                valor=Decimal("150"),
                competencia="2027-03",
                simulado=True,
                aliquota_cbs=Decimal("0.088"),
                aliquota_ibs_uf=Decimal("0.0005"),
                aliquota_ibs_mun=Decimal("0.0005"),
                imposto_seletivo=ImpostoSeletivo(),
            )
        )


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
