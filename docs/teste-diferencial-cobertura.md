# Teste diferencial — cobertura ampliada (CST 200, IS, Simples)

Data: 2026-12-06/07. Local, sem push, sem transmissão à SEFAZ, sem certificado real.

## Alvo oficial

- Repositório: ReceitaFederal/calculadora-rtc-regime-regular, commit `0d4b073`
  (release 1.7.3, banco V0074), licença MIT.
- Serviço oficial no ar: `http://127.0.0.1:8080/api/calculadora`
  (perfil `offline`, jar de 88 MB já compilado; Java 25.0.5.1 reinstalado
  por apt após o reinício da VM — o jar e o banco sobreviveram no workspace).
- Serviço do Prisma: FastAPI em processo (TestClient) e provado ao vivo em
  `http://127.0.0.1:8000`.
- Script de comparação: `~/workspace/comparar-rtc-prisma-cobertura.py`
  (resultado em `comparar-rtc-prisma-cobertura-resultado.json`).

## Resultado geral

**30 comparações numéricas, 30 iguais, 0 divergências** (tolerância zero).
Casos T1–T5 do teste anterior (CST 000, 2026) continuam válidos; o
serviço passou de 23 para **51 testes pytest, 0 falhas**.

## Casos comparados

| Caso | O que compara | RTC oficial | Prisma | Resultado |
|---|---|---|---|---|
| T6 | CST 200 200028, 60%, base 1200, 2027 simulado | CBS 42,24 / IBS 0,48 | iguais | **igual** |
| T7 | CST 200 200003, 100%, base 100, 2026 | tudo 0,00, vBC 100,00 | iguais | **igual** |
| T8 | CST 200 200035, 60%, base 100, 2026 | CBS 0,36 / IBS 0,04 | iguais | **igual** |
| T9 | IS, base 150, ad valorem 10%, 2027 | FALHA_TECNICA (bug 000001/2027) | vIS 15,00; base 165; CBS 14,52; IBS 0,16 | **verificado contra os totais do exemplo documentado**: vIS 15,00; vBC 1465,00; vIBS 0,64; vCBS 56,76 — todos iguais |
| T10 | Base unificada, exemplo oficial, 2027 | baseRG 870 / baseIS 840 / baseSN 1060 | iguais | **igual** |
| T10b | Base unificada, mesmo exemplo, 2026 | baseRG 784,50 / baseIS 784,50 / baseSN 1030 | iguais | **igual** |
| T11 | 2027 CST 000 | HTTP 500 (bug conhecido) | simulado calcula | sem comparação (oficial quebra) |
| T12 | HALF_EVEN, base 125, 2026 | CBS 1,12 / IBS 0,12 | iguais | **igual** |

## Divergências encontradas e corrigidas (local, sem subir)

1. **Base unificada 2026 — sinal do PIS/COFINS e vigência do IS.**
   A primeira versão somava PIS/COFINS e incluía vIS em 2026. O oficial
   mostrou o contrário: em 2026 o vIS é ignorado (vigência 2027–2033) e
   o PIS/COFINS é DEDUZIDO (vigência 2026–2026). Corrigido em
   `app/simples.py`: baseSN = soma + vIS (só 2027); baseIS = soma −
   vICMS − vFCP − vPIS − vCOFINS (só 2026); baseRG = baseIS + vIS
   (só 2027). Após a correção: T10b igual.
2. **Arredondamento HALF_EVEN (ADR003).** O Prisma usava HALF_UP; o
   oficial usa HALF_EVEN (ABNT NBR 5891). Trocado em `app/calc.py`.
   O caso T12 (base 125: CBS 1,125 → 1,12; IBS 0,125 → 0,12) confirma
   o empate para o par, igual ao oficial.
3. **vIBS = soma dos componentes publicados (ADR003).** Antes o Prisma
   calculava vIBS = arredondar(base × (UF + Mun)); agora vIBSUF e
   vIBSMun são arredondados separadamente e somados (ex.: base 165,
   0,05% + 0,05% → 0,08 + 0,08 = 0,16, não 0,17).

## O que o oficial cobre e o Prisma ainda não cobre

- **Simples Nacional: sem oráculo ao vivo.** O cálculo do Simples vive
  na API própria da Receita (api-simples-nacional, endpoint
  `POST calculadora/observabilidade/simples-nacional`); este repositório
  (regime regular) só traz o vocabulário e as tabelas (V0071). O Prisma
  implementa o modelo das tabelas (regimes SN_PLENO, SN_SUBLIMITE,
  PENDENTE, SOMENTE_RECEITA; baseSN/baseRG pela fórmula oficial, que foi
  conferida contra o endpoint de base unificada), mas os valores de
  IBS/CBS do Simples não foram comparados com o motor oficial do Simples.
- **IS ao vivo em 2027:** não foi possível comparar contra o endpoint
  oficial porque o item cai no bug do 000001 duplicado em 2027 (o mesmo
  do T11). A verificação foi contra os totais do exemplo documentado
  pela própria Receita em `docs/exemplos.md` — todos iguais.
- Demais CSTs (010, 011, 220, 400, 510, 515, 620 etc.), diferimento,
  monofasia, crédito presumido, compra governamental, pedágio.

## O que falta para subir ao GitHub

1. Aprovação do Thiago para subir (nada foi enviado).
2. Arquivos novos/alterados desde o commit `f30cc5ac`: `app/calc.py`,
   `app/tabelas.py` (novo), `app/simples.py` (novo), `app/main.py`,
   `app/spreadsheet.py`, `tests/test_calc.py`, `tests/test_api.py`,
   `tests/test_simples.py` (novo), `README.md`,
   `docs/teste-diferencial-cobertura.md` (novo). O `.venv/` fica de
   fora pelo `.gitignore`.
3. Licença ainda não escolhida — nenhum arquivo LICENSE criado.
