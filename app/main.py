"""Prisma Fiscal — serviço Python + FastAPI (passo 3 + ampliação).

Endpoints:
- GET  /v1/health             — saúde do serviço
- POST /v1/calcular           — cálculo IBS/CBS 2026 de um item
- POST /v1/calcular/lote      — cálculo de uma lista de itens
- POST /v1/importar-planilha  — CSV/XLSX com uma linha por item
- POST /v1/calcular/simples   — IBS/CBS no Simples Nacional (2027 simulado)
- POST /v1/base-calculo-unificada — baseRG/baseIS/baseSN (fórmula oficial)

Sem transmissão à SEFAZ neste passo. Sem certificado. Cálculo local
com as alíquotas de referência de 2026 (2027 só simulado).
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .calc import (
    ANO_SUPORTADO,
    CalculoError,
    ImpostoSeletivo,
    ItemCalculo,
    calcular,
    somar_totais,
)
from .simples import (
    ComponentesBase,
    ItemSimples,
    base_unificada,
    calcular_simples,
)
from .spreadsheet import importar

VERSAO = "0.2.0"

app = FastAPI(
    title="Prisma Fiscal",
    version=VERSAO,
    description=(
        "NF-e/NFC-e com cálculo de IBS/CBS, a partir do sped-nfe, muito melhor. "
        "CST 000 e 200, Imposto Seletivo (2027 simulado) e Simples Nacional. "
        "Sem transmissão à SEFAZ."
    ),
)


class ImpostoSeletivoEntrada(BaseModel):
    cst: str = Field("000", description="CST do IS (só 000)")
    cclass_trib: str = Field("000001", description="cClassTrib do IS, 6 dígitos")
    base_calculo: float | None = Field(
        None, description="Base do IS; padrão = valor do item"
    )
    aliquota_ad_valorem: float = Field(
        ..., description="Alíquota ad valorem do IS, fração (ex.: 0.10 = 10%)"
    )


class ItemEntrada(BaseModel):
    valor: float = Field(..., ge=0, le=1_000_000_000, description="Valor do item, em R$ (0 permitido: tributos zerados)")
    cst: str = Field("000", description="CST do IBS/CBS: 000 ou 200")
    cclass_trib: str = Field("000001", description="cClassTrib, 6 dígitos")
    competencia: str = Field("2026-12", description="AAAA-MM: 2026, ou 2027 simulado")
    descricao: str | None = Field(None, description="Descrição do item")
    simulado: bool = Field(False, description="Simulação 2027 com alíquotas nominais")
    aliquota_cbs: float | None = Field(None, description="Alíquota CBS nominal (simulação 2027)")
    aliquota_ibs_uf: float | None = Field(None, description="Alíquota IBS UF nominal (simulação 2027)")
    aliquota_ibs_mun: float | None = Field(None, description="Alíquota IBS município nominal (simulação 2027)")
    percentual_reducao: float | None = Field(
        None,
        description="CST 200: % de redução da alíquota (0-100); se omitido, usa a tabela oficial pelo cClassTrib",
    )
    imposto_seletivo: ImpostoSeletivoEntrada | None = Field(
        None, description="Imposto Seletivo (só 2027 simulado)"
    )


class LoteEntrada(BaseModel):
    itens: list[ItemEntrada] = Field(..., min_length=1, max_length=1000)


def _para_item(entrada: ItemEntrada) -> ItemCalculo:
    try:
        is_ = None
        if entrada.imposto_seletivo is not None:
            e = entrada.imposto_seletivo
            is_ = ImpostoSeletivo(
                cst=e.cst,
                cclass_trib=e.cclass_trib,
                base_calculo=(
                    Decimal(str(e.base_calculo))
                    if e.base_calculo is not None
                    else None
                ),
                aliquota_ad_valorem=Decimal(str(e.aliquota_ad_valorem)),
            )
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
            percentual_reducao=(
                Decimal(str(entrada.percentual_reducao))
                if entrada.percentual_reducao is not None
                else None
            ),
            imposto_seletivo=is_,
        )
    except InvalidOperation:
        raise HTTPException(status_code=422, detail="valor ou alíquota inválido")


class SimplesEntrada(BaseModel):
    v_prod: float = Field(..., ge=0, description="Valor dos produtos/serviços (receita bruta base)")
    v_frete: float = Field(0, ge=0)
    v_seg: float = Field(0, ge=0)
    v_outro: float = Field(0, ge=0)
    v_desc: float = Field(0, ge=0)
    v_is: float = Field(0, ge=0, description="Valor do Imposto Seletivo (0 na NFS-e)")
    v_icms: float = Field(0, ge=0)
    v_fcp: float = Field(0, ge=0)
    v_pis: float = Field(0, ge=0, description="Só compõe a base em 2026")
    v_cofins: float = Field(0, ge=0, description="Só compõe a base em 2026")
    opcao: str = Field("me_epp", description="mei | me_epp | pendente | nao_optante")
    regime_apuracao: int = Field(1, description="1 SN pleno | 2 sublimite | 3 somente receita")
    documento: str = Field("nfe", description="nfe | nfse")
    competencia: str = Field("2027-03", description="AAAA-MM; só 2027 simulado")
    simulado: bool = Field(True, description="Simulação 2027 com alíquotas nominais")
    aliquota_ibs_sn: float | None = Field(None, description="pIBSSN, fração (informada)")
    aliquota_cbs_sn: float | None = Field(None, description="pCBSSN, fração (informada)")
    aliquota_cbs: float | None = Field(None, description="CBS nominal do regime regular (regimes 2 e 3)")
    aliquota_ibs_uf: float | None = Field(None, description="IBS UF nominal do regime regular (regimes 2 e 3)")
    aliquota_ibs_mun: float | None = Field(None, description="IBS município nominal (regimes 2 e 3)")


class BaseUnificadaEntrada(BaseModel):
    ano: int = Field(2027, description="2026 ou 2027")
    v_prod: float = Field(..., ge=0)
    v_frete: float = Field(0, ge=0)
    v_seg: float = Field(0, ge=0)
    v_outro: float = Field(0, ge=0)
    v_desc: float = Field(0, ge=0)
    v_is: float = Field(0, ge=0)
    v_icms: float = Field(0, ge=0)
    v_fcp: float = Field(0, ge=0)
    v_pis: float = Field(0, ge=0)
    v_cofins: float = Field(0, ge=0)


def _dec(valor: float | None) -> Decimal | None:
    return Decimal(str(valor)) if valor is not None else None


def _para_simples(entrada: SimplesEntrada) -> ItemSimples:
    try:
        return ItemSimples(
            componentes=ComponentesBase(
                v_prod=Decimal(str(entrada.v_prod)),
                v_frete=Decimal(str(entrada.v_frete)),
                v_seg=Decimal(str(entrada.v_seg)),
                v_outro=Decimal(str(entrada.v_outro)),
                v_desc=Decimal(str(entrada.v_desc)),
                v_is=Decimal(str(entrada.v_is)),
                v_icms=Decimal(str(entrada.v_icms)),
                v_fcp=Decimal(str(entrada.v_fcp)),
                v_pis=Decimal(str(entrada.v_pis)),
                v_cofins=Decimal(str(entrada.v_cofins)),
            ),
            opcao=entrada.opcao,
            regime_apuracao=entrada.regime_apuracao,
            documento=entrada.documento,
            competencia=entrada.competencia,
            simulado=entrada.simulado,
            aliquota_ibs_sn=_dec(entrada.aliquota_ibs_sn),
            aliquota_cbs_sn=_dec(entrada.aliquota_cbs_sn),
            aliquota_cbs=_dec(entrada.aliquota_cbs),
            aliquota_ibs_uf=_dec(entrada.aliquota_ibs_uf),
            aliquota_ibs_mun=_dec(entrada.aliquota_ibs_mun),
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
        "cobertura": ["CST 000", "CST 200", "Imposto Seletivo (2027 simulado)", "Simples Nacional (2027 simulado)"],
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


@app.post("/v1/calcular/simples")
def calcular_simples_endpoint(entrada: SimplesEntrada):
    try:
        return calcular_simples(_para_simples(entrada))
    except CalculoError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/v1/base-calculo-unificada")
def base_calculo_unificada(entrada: BaseUnificadaEntrada):
    try:
        return base_unificada(
            ComponentesBase(
                v_prod=Decimal(str(entrada.v_prod)),
                v_frete=Decimal(str(entrada.v_frete)),
                v_seg=Decimal(str(entrada.v_seg)),
                v_outro=Decimal(str(entrada.v_outro)),
                v_desc=Decimal(str(entrada.v_desc)),
                v_is=Decimal(str(entrada.v_is)),
                v_icms=Decimal(str(entrada.v_icms)),
                v_fcp=Decimal(str(entrada.v_fcp)),
                v_pis=Decimal(str(entrada.v_pis)),
                v_cofins=Decimal(str(entrada.v_cofins)),
            ),
            entrada.ano,
        )
    except CalculoError as e:
        raise HTTPException(status_code=422, detail=str(e))
