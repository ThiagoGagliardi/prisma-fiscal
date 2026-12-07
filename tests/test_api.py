"""Testes da API FastAPI — saúde, cálculo, lote e planilha."""

import io

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/v1/health")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "ok"
    assert corpo["servico"] == "prisma-fiscal"
    assert corpo["competencia_suportada"] == "2026"
    assert corpo["transmissao_sefaz"] is False


def test_calcular_100_reais():
    r = client.post(
        "/v1/calcular",
        json={"valor": 100.00, "cst": "000", "cclass_trib": "000001"},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["v_cbs"] == 0.90
    assert corpo["v_ibs"] == 0.10
    assert corpo["v_ibs_uf"] == 0.10
    assert corpo["v_ibs_municipio"] == 0.00
    assert corpo["v_total_tributos"] == 1.00
    assert "<vCBS>0.90</vCBS>" in corpo["grupo_ibscbs_xml"]


def test_calcular_valor_zero():
    r = client.post("/v1/calcular", json={"valor": 0})
    assert r.status_code == 200
    assert r.json()["v_total_tributos"] == 0.0


def test_calcular_cst_invalido_422():
    r = client.post("/v1/calcular", json={"valor": 100, "cst": "010"})
    assert r.status_code == 422
    assert "não suportado" in r.json()["detail"]


def test_calcular_2027_sem_simulacao_422():
    r = client.post(
        "/v1/calcular", json={"valor": 100, "competencia": "2027-01"}
    )
    assert r.status_code == 422


def test_calcular_2027_simulado():
    r = client.post(
        "/v1/calcular",
        json={
            "valor": 100,
            "competencia": "2027-01",
            "simulado": True,
            "aliquota_cbs": 0.088,
            "aliquota_ibs_uf": 0.141,
            "aliquota_ibs_mun": 0.060,
        },
    )
    assert r.status_code == 200
    assert r.json()["simulado"] is True
    assert r.json()["v_cbs"] == 8.80


def test_calcular_lote():
    r = client.post(
        "/v1/calcular/lote",
        json={"itens": [{"valor": 100}, {"valor": 200}]},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["resultados"]) == 2
    assert corpo["totais"]["v_cbs"] == 2.70
    assert corpo["totais"]["v_total_tributos"] == 3.00


def test_importar_planilha_csv():
    csv = (
        "descricao,valor,cst,cclass_trib\n"
        "Item A,100.00,000,000001\n"
        "Item B,200.00,000,000001\n"
    )
    r = client.post(
        "/v1/importar-planilha",
        files={"arquivo": ("itens.csv", csv.encode(), "text/csv")},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["resultados"]) == 2
    assert corpo["resultados"][0]["descricao"] == "Item A"
    assert corpo["resultados"][0]["v_cbs"] == 0.90
    assert corpo["totais"]["v_total_tributos"] == 3.00
    assert corpo["erros"] == []


def test_importar_planilha_csv_com_linha_invalida():
    csv = (
        "descricao,valor\n"
        "Bom,100.00\n"
        "Ruim,abc\n"
        "Zero,0\n"
    )
    r = client.post(
        "/v1/importar-planilha",
        files={"arquivo": ("itens.csv", csv.encode(), "text/csv")},
    )
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["resultados"]) == 2  # Bom e Zero
    assert len(corpo["erros"]) == 1
    assert corpo["erros"][0]["linha"] == 3


def test_importar_planilha_xlsx():
    from openpyxl import Workbook

    wb = Workbook()
    aba = wb.active
    aba.append(["descricao", "valor", "cst", "cclass_trib"])
    aba.append(["Item A", 100.00, "000", "000001"])
    aba.append(["Item B", 50.00, "000", "000001"])
    buf = io.BytesIO()
    wb.save(buf)
    r = client.post(
        "/v1/importar-planilha",
        files={
            "arquivo": (
                "itens.xlsx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert r.status_code == 200
    corpo = r.json()
    assert len(corpo["resultados"]) == 2
    assert corpo["totais"]["base_calculo"] == 150.00
    assert corpo["totais"]["v_cbs"] == 1.35


def test_importar_formato_nao_suportado_422():
    r = client.post(
        "/v1/importar-planilha",
        files={"arquivo": ("itens.txt", b"ola", "text/plain")},
    )
    assert r.status_code == 422
