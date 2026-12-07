"""Importação de planilha (CSV ou XLSX) para cálculo em lote.

Colunas esperadas (cabeçalho na primeira linha):
- valor (obrigatório, número, ex.: 100.00)
- cst (opcional, padrão 000; aceita 000 e 200)
- cclass_trib (opcional, padrão 000001)
- competencia (opcional, padrão 2026-12)
- descricao (opcional)
- percentual_reducao (opcional, CST 200: % de redução da alíquota;
  se omitido, usa a tabela oficial pelo cClassTrib)
- is_cst, is_cclass_trib, is_base_calculo, is_aliquota_ad_valorem
  (opcionais, Imposto Seletivo — só 2027 simulado; a alíquota é fração,
  ex.: 0.10 = 10%)

Linhas com erro não derrubam o arquivo: entram na lista de erros com o
número da linha e o motivo, e as demais são calculadas normalmente.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

from .calc import CalculoError, ImpostoSeletivo, ItemCalculo, calcular

COLUNAS = (
    "valor",
    "cst",
    "cclass_trib",
    "competencia",
    "descricao",
    "percentual_reducao",
    "is_cst",
    "is_cclass_trib",
    "is_base_calculo",
    "is_aliquota_ad_valorem",
)


def _dec(valor, campo: str) -> Decimal | None:
    if valor is None or str(valor).strip() == "":
        return None
    try:
        return Decimal(str(valor).strip().replace(",", "."))
    except InvalidOperation:
        raise CalculoError(f"{campo} inválido: {valor!r}")


def _normalizar_linha(linha: dict, numero: int) -> ItemCalculo:
    valor_raw = linha.get("valor")
    if valor_raw is None or str(valor_raw).strip() == "":
        raise CalculoError("valor vazio")
    try:
        valor = Decimal(str(valor_raw).strip().replace(",", "."))
    except InvalidOperation:
        raise CalculoError(f"valor inválido: {valor_raw!r}")
    is_ = None
    aliq_is = _dec(linha.get("is_aliquota_ad_valorem"), "is_aliquota_ad_valorem")
    if aliq_is is not None:
        is_ = ImpostoSeletivo(
            cst=str(linha.get("is_cst") or "000").strip(),
            cclass_trib=str(linha.get("is_cclass_trib") or "000001").strip(),
            base_calculo=_dec(linha.get("is_base_calculo"), "is_base_calculo"),
            aliquota_ad_valorem=aliq_is,
        )
    return ItemCalculo(
        valor=valor,
        cst=str(linha.get("cst") or "000").strip(),
        cclass_trib=str(linha.get("cclass_trib") or "000001").strip(),
        competencia=str(linha.get("competencia") or "2026-12").strip(),
        descricao=(str(linha.get("descricao")).strip() or None)
        if linha.get("descricao") is not None
        else None,
        percentual_reducao=_dec(
            linha.get("percentual_reducao"), "percentual_reducao"
        ),
        imposto_seletivo=is_,
    )


def _processar(linhas: list[dict]) -> dict:
    resultados: list[dict] = []
    erros: list[dict] = []
    for i, linha in enumerate(linhas, start=2):  # linha 1 é o cabeçalho
        try:
            item = _normalizar_linha(linha, i)
            resultados.append(calcular(item))
        except CalculoError as e:
            erros.append({"linha": i, "erro": str(e)})
    from .calc import somar_totais

    return {"resultados": resultados, "totais": somar_totais(resultados), "erros": erros}


def importar_csv(conteudo: bytes) -> dict:
    texto = conteudo.decode("utf-8-sig")
    leitor = csv.DictReader(io.StringIO(texto))
    if leitor.fieldnames is None:
        raise CalculoError("CSV vazio ou sem cabeçalho")
    campos = {c.strip().lower() for c in leitor.fieldnames if c}
    if "valor" not in campos:
        raise CalculoError("CSV precisa da coluna 'valor'")
    linhas = [
        {k.strip().lower(): v for k, v in row.items() if k}
        for row in leitor
        if any(v not in (None, "") for v in row.values())
    ]
    return _processar(linhas)


def importar_xlsx(conteudo: bytes) -> dict:
    planilha = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    aba = planilha.active
    linhas_iter = aba.iter_rows(values_only=True)
    cabecalho = next(linhas_iter, None)
    if cabecalho is None:
        raise CalculoError("XLSX vazio ou sem cabeçalho")
    campos = [str(c).strip().lower() if c is not None else "" for c in cabecalho]
    if "valor" not in campos:
        raise CalculoError("XLSX precisa da coluna 'valor'")
    linhas = []
    for row in linhas_iter:
        if all(v is None for v in row):
            continue
        linhas.append(
            {campos[j]: row[j] for j in range(min(len(campos), len(row)))}
        )
    return _processar(linhas)


def importar(nome_arquivo: str, conteudo: bytes) -> dict:
    nome = nome_arquivo.lower()
    if nome.endswith(".csv"):
        return importar_csv(conteudo)
    if nome.endswith((".xlsx", ".xlsm")):
        return importar_xlsx(conteudo)
    raise CalculoError("formato não suportado: envie .csv ou .xlsx")
