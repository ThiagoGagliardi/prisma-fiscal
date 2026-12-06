"""Prisma Fiscal — serviço Python + FastAPI (passo 3).

Endpoints:
- GET  /v1/health             — saúde do serviço
- POST /v1/calcular           — cálculo IBS/CBS 2026 de um item
- POST /v1/calcular/lote      — cálculo de uma lista de itens
- POST /v1/importar-planilha  — CSV/XLSX com uma linha por item

Sem transmissão à SEFAZ neste passo. Sem certificado. Cálculo local
com as alíquotas de referência de 2026.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .calc import ANO_SUPORTADO, CalculoError, ItemCalculo, calcular, somar_totais
from .spreadsheet import importar

VERSAO = "0.1.0"

app = FastAPI(
    title="Prisma Fiscal",
    version=VERSAO,
    description=(
        "NF-e/NFC-e com cálculo de IBS/CBS, a partir do sped-nfe, muito melhor. "
        "Passo 3: cálculo 2026, lote e planilha. Sem transmissão à SEFAZ."
    ),
)


class ItemEntrada(BaseModel):
    valor: float = Field(..., ge=0, le=1_000_000_000, description="Valor do item, em R$ (0 permitido: tributos zerados)")
    cst: str = Field("000", description="CST do IBS/CBS (só 000 neste passo)")
    cclass_trib: str = Field("000001", description="cClassTrib, 6 dígitos")
    competencia: str = Field("2026-12", description="AAAA-MM, só 2026 neste passo")
    descricao: str | None = Field(None, description="Descrição do item")
    simulado: bool = Field(False, description="Simulação 2027 com alíquotas nominais")
    aliquota_cbs: float | None = Field(None, description="Alíquota CBS nominal (simulação 2027)")
    aliquota_ibs_uf: float | None = Field(None, description="Alíquota IBS UF nominal (simulação 2027)")
    aliquota_ibs_mun: float | None = Field(None, description="Alíquota IBS município nominal (simulação 2027)")


class LoteEntrada(BaseModel):
    itens: list[ItemEntrada] = Field(..., min_length=1, max_length=1000)


def _para_item(entrada: ItemEntrada) -> ItemCalculo:
    try:
        return ItemCalculo(
            valor=Decimal(str(entrada.valor)),
            cst=entrada.cst,
            cclass_trib=entrada.cclass_trib,
            competencia=entrada.competencia,
            descricao=entrada.descricao,
            simulado=entrada.simulado,
            aliquota_cbs=Decimal(str(entrada.aliquota_cbs))
            if entrada.aliquota_cbs is not None
            else None,
            aliquota_ibs_uf=Decimal(str(entrada.aliquota_ibs_uf))
            if entrada.aliquota_ibs_uf is not None
            else None,
            aliquota_ibs_mun=Decimal(str(entrada.aliquota_ibs_mun))
            if entrada.aliquota_ibs_mun is not None
            else None,
        )
    except InvalidOperation:
        raise HTTPException(status_code=422, detail="valor ou alíquota inválido")


@app.get("/v1/health")
def health():
    return {
        "status": "ok",
        "servico": "prisma-fiscal",
        "versao": VERSAO,
        "competencia_suportada": str(ANO_SUPORTADO),
        "transmissao_sefaz": False,
    }


@app.post("/v1/calcular")
def calcular_item(entrada: ItemEntrada):
    try:
        return calcular(_para_item(entrada))
    except CalculoError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/v1/calcular/lote")
def calcular_lote(lote: LoteEntrada):
    resultados = []
    for entrada in lote.itens:
        try:
            resultados.append(calcular(_para_item(entrada)))
        except CalculoError as e:
            raise HTTPException(status_code=422, detail=str(e))
    return {"resultados": resultados, "totais": somar_totais(resultados)}


@app.post("/v1/importar-planilha")
async def importar_planilha(arquivo: UploadFile = File(...)):
    try:
        conteudo = await arquivo.read()
        return importar(arquivo.filename or "", conteudo)
    except CalculoError as e:
        raise HTTPException(status_code=422, detail=str(e))
