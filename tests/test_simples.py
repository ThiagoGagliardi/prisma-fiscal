"""Testes do Simples Nacional e da base unificada.

Fórmulas oficiais (docs da RTC, exemplo de base unificada, 2027):
  soma    = vProd + vFrete + vSeg + vOutro - vDesc
  baseSN  = soma + vIS
  baseIS  = soma - vICMS - vFCP (+ vPIS + vCOFINS só em 2026)
  baseRG  = baseIS + vIS
Exemplo: vProd 1000, vFrete 50, vSeg 20, vOutro 10, vDesc 50, vIS 30,
vPIS 9,25, vCOFINS 46,25, vICMS 180, vFCP 10
-> baseRG 870,00 / baseIS 840,00 / baseSN 1060,00.
"""

from decimal import Decimal

import pytest

from app.calc import CalculoError
from app.simples import (
    ComponentesBase,
    ItemSimples,
    base_unificada,
    calcular_simples,
)


def _comp(**kw):
    base = dict(v_prod=Decimal("1000"), v_frete=Decimal("50"),
                v_seg=Decimal("20"), v_outro=Decimal("10"),
                v_desc=Decimal("50"), v_is=Decimal("30"),
                v_pis=Decimal("9.25"), v_cofins=Decimal("46.25"),
                v_icms=Decimal("180"), v_fcp=Decimal("10"))
    base.update(kw)
    return ComponentesBase(**base)


def test_base_unificada_exemplo_oficial_2027():
    bases = base_unificada(_comp(), 2027)
    assert bases["base_rg"] == 870.00
    assert bases["base_is"] == 840.00
    assert bases["base_sn"] == 1060.00


def test_base_unificada_2026_pis_cofins_deduzidos_v_is_ignorado():
    # Mesmo exemplo em 2026: vIS é ignorado (vigência 2027–2033);
    # PIS/COFINS são deduzidos (vigência 2026–2026).
    # baseIS = 1030 - 180 - 10 - 9,25 - 46,25 = 784,50.
    bases = base_unificada(_comp(), 2026)
    assert bases["base_is"] == 784.50
    assert bases["base_rg"] == 784.50
    assert bases["base_sn"] == 1030.00


def test_simples_sn_pleno():
    r = calcular_simples(
        ItemSimples(
            componentes=_comp(),
            opcao="me_epp",
            regime_apuracao=1,
            aliquota_ibs_sn=Decimal("0.02"),
            aliquota_cbs_sn=Decimal("0.03"),
        )
    )
    assert r["rasn"] == "SN_PLENO"
    assert r["base_sn"] == 1060.00
    assert r["receita_bruta"] == 1060.00
    assert r["v_ibs_sn"] == 21.20
    assert r["v_cbs_sn"] == 31.80
    assert r["v_total_tributos"] == 53.00
    assert r["status"] == "devido"


def test_simples_sublimite_cbs_pelo_sn_ibs_regular():
    r = calcular_simples(
        ItemSimples(
            componentes=_comp(),
            opcao="me_epp",
            regime_apuracao=2,
            aliquota_cbs_sn=Decimal("0.03"),
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.0005"),
            aliquota_ibs_mun=Decimal("0.0005"),
        )
    )
    assert r["rasn"] == "SN_SUBLIMITE"
    assert r["v_cbs_sn"] == 31.80
    assert r["v_cbs_regular"] == 0.0
    # IBS regular sobre baseRG 870: UF 0,44 (870 x 0,05% = 0,435 -> 0,44
    # HALF_EVEN) + Mun 0,44 = 0,88.
    assert r["v_ibs_regular"] == 0.88
    assert r["v_total_tributos"] == 32.68


def test_simples_somente_receita_regime_regular():
    r = calcular_simples(
        ItemSimples(
            componentes=_comp(),
            opcao="me_epp",
            regime_apuracao=3,
            aliquota_cbs=Decimal("0.088"),
            aliquota_ibs_uf=Decimal("0.0005"),
            aliquota_ibs_mun=Decimal("0.0005"),
        )
    )
    assert r["rasn"] == "SOMENTE_RECEITA"
    assert r["status"] == "somente_receita"
    assert r["v_ibs_sn"] == 0.0
    assert r["v_cbs_sn"] == 0.0
    # baseRG 870 x 8,8% = 76,56 ; IBS 0,44 + 0,44 = 0,88.
    assert r["v_cbs_regular"] == 76.56
    assert r["v_ibs_regular"] == 0.88
    assert r["v_total_tributos"] == 77.44


def test_simples_pendente_valores_suspensos():
    r = calcular_simples(
        ItemSimples(
            componentes=_comp(),
            opcao="pendente",
            regime_apuracao=1,
            aliquota_ibs_sn=Decimal("0.02"),
            aliquota_cbs_sn=Decimal("0.03"),
        )
    )
    assert r["rasn"] == "PENDENTE"
    assert r["status"] == "pendente_suspenso"
    assert r["v_ibs_sn"] == 21.20
    assert r["v_cbs_sn"] == 31.80


def test_simples_mei_sem_base_sn():
    with pytest.raises(CalculoError, match="MEI"):
        calcular_simples(
            ItemSimples(
                componentes=_comp(),
                opcao="mei",
                regime_apuracao=1,
                aliquota_ibs_sn=Decimal("0.02"),
                aliquota_cbs_sn=Decimal("0.03"),
            )
        )


def test_simples_nao_optante_usa_regime_regular():
    with pytest.raises(CalculoError, match="regime regular"):
        calcular_simples(
            ItemSimples(componentes=_comp(), opcao="nao_optante")
        )


def test_simples_2026_rejeitado():
    with pytest.raises(CalculoError, match="2027"):
        calcular_simples(
            ItemSimples(
                componentes=_comp(),
                competencia="2026-12",
                aliquota_ibs_sn=Decimal("0.02"),
                aliquota_cbs_sn=Decimal("0.03"),
            )
        )


def test_simples_sem_aliquota_sn_rejeitado():
    with pytest.raises(CalculoError, match="aliquota_ibs_sn"):
        calcular_simples(ItemSimples(componentes=_comp()))


def test_simples_nfse_aliquota_tres_casas_rejeitada():
    with pytest.raises(CalculoError, match="2 casas"):
        calcular_simples(
            ItemSimples(
                componentes=_comp(v_is=Decimal("0")),
                documento="nfse",
                aliquota_ibs_sn=Decimal("0.02555"),
                aliquota_cbs_sn=Decimal("0.03"),
            )
        )


def test_simples_nfse_com_is_rejeitado():
    with pytest.raises(CalculoError, match="VSN-035"):
        calcular_simples(
            ItemSimples(
                componentes=_comp(v_is=Decimal("30")),
                documento="nfse",
                aliquota_ibs_sn=Decimal("0.02"),
                aliquota_cbs_sn=Decimal("0.03"),
            )
        )
