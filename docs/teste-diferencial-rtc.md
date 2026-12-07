# Teste diferencial — Prisma Fiscal × calculadora RTC oficial

Data: 2026-12-06. Local, sem push, sem transmissão à SEFAZ, sem certificado real.

## Alvo oficial

- Repositório: ReceitaFederal/calculadora-rtc-regime-regular, commit `0d4b073`
  (release 1.7.3, merge PR #25), licença MIT.
- Versão do app em execução: **1.7.3**, versão do banco: **V0074**
  (`dataVersaoDb 2026-11-26`, ambiente `offline`).
- Stack para rodar localmente: Java 25.0.5.1 (openjdk-25-jdk-headless),
  Maven 3.9.5 (baixado via curl para `~/tools/apache-maven-3.9.5`),
  banco SQLite em `calculadora/db/calculadora-pro.db` (4,4 MB, perfil offline).
- Atenção: processos Java **não abrem sockets de saída** neste sandbox
  (política de rede), então o Maven não baixa nada direto. As dependências
  foram resolvidas com um resolvedor em Python (`~/workspace/rtc-resolver.py`,
  usa curl/urllib pelo proxy) e o build foi feito offline
  (`mvn -o ... resources:resources compiler:compile jar:jar spring-boot:repackage`).
  Build final: **BUILD SUCCESS**, 479 arquivos compilados, jar 88 MB.
- Banco gerado por script Python (`~/workspace/gen-rtc-db.py`, em `/tmp`
  por lentidão de SQLite no workspace): 57 tabelas, 5.573 municípios,
  15.162 NCM, 1.237 NBS. **12 arquivos de migração falharam por FK e foram
  ignorados** (`afterMigrate.sql` — callback, não migração — e V0011, V0013,
  V0027, V0035, V0041, V0042, V0048, V0060, V0061, V0062, V0064).
  A causa raiz de V0011: `DELETE FROM SITUACAO_TRIBUTARIA WHERE SITR_ID=26`
  com uma `CLASSIFICACAO_TRIBUTARIA` ainda apontando para 26. O teste
  definitivo (`mvn -o flyway:migrate` com o driver JDBC real) ainda não
  foi rodado; os resultados abaixo validam o banco gerado na prática
  (a fixture oficial T1 bateu exata).
- Serviço oficial no ar: `http://127.0.0.1:8080/api/calculadora`
  (perfil `offline`, `java -Dspring.profiles.active=offline -jar target/api-regime-geral.jar`).
- Serviço do Prisma: `http://127.0.0.1:8000` (FastAPI, `./run.sh`).

## Casos comparados (tolerância zero)

CST 000, cClassTrib 000001, NCM 24021000, regime geral, 2026.

| Caso | Base | Município | RTC oficial (vCBS / vIBSUF / vIBSMun / vIBS) | Prisma (após correção) | Resultado |
|---|---|---|---|---|---|
| T1 — fixture oficial `Teste_000001_1` | 200,00 | Porto Alegre/RS (4314902), 2026-01 | 1,80 / 0,20 / 0,00 / 0,20 | 1,80 / 0,20 / 0,00 / 0,20 | **igual** |
| T2 | 100,00 | Porto Alegre/RS, 2026-06 | 0,90 / 0,10 / 0,00 / 0,10 | 0,90 / 0,10 / 0,00 / 0,10 | **igual** |
| T3 — arredondamento | 33,33 | Porto Alegre/RS, 2026-06 | 0,30 / 0,03 / 0,00 / 0,03 | 0,30 / 0,03 / 0,00 / 0,03 | **igual** |
| T4 | 1.000,00 | São Paulo/SP (3550308), 2026-06 | 9,00 / 1,00 / 0,00 / 1,00 | 9,00 / 1,00 / 0,00 / 1,00 | **igual** |
| T5 — borda zero | 0,00 | Porto Alegre/RS, 2026-06 | 0,00 / 0,00 / 0,00 / 0,00 | 0,00 / 0,00 / 0,00 / 0,00 | **igual** |
| T6 — 2027 simulado, CST 200, cClassTrib 200028, redução 60%, base 1.200 | 1.200,00 | Porto Alegre/RS, 2027-03 (nominais CBS 8,8 / UF 0,05 / Mun 0,05) | 42,24 / 0,24 / 0,24 / 0,48 | HTTP 422 — CST 200 não suportado | **lacuna de cobertura** (não é divergência numérica) |

Alíquotas de referência 2026 confirmadas nos endpoints oficiais
`/dados-abertos/aliquota-uniao`, `/aliquota-uf` e `/aliquota-municipio`
(RS/SP/BA; Porto Alegre, São Paulo e Salvador): **CBS 0,90%, IBS-UF 0,10%,
IBS-município 0,00%** — a divisão é global em 2026, não varia por município.

## Divergência encontrada e corrigida (local, sem subir)

O Prisma usava IBS 2026 como **UF 0,07% / município 0,03%**. O total
(0,10%) batia, mas a divisão divergia em todos os casos não nulos:

- R$ 100,00: oficial UF 0,10 / Mun 0,00 — Prisma (antes) UF 0,07 / Mun 0,03.
- R$ 200,00: oficial UF 0,20 / Mun 0,00 — Prisma (antes) UF 0,14 / Mun 0,06.
- R$ 33,33: oficial UF 0,03 / Mun 0,00 — Prisma (antes) UF 0,02 / Mun 0,01.

**Correção aplicada localmente** (não enviada ao GitHub):
`app/calc.py` — `ALIQUOTA_IBS_UF_2026` 0,0007 → 0,001; `ALIQUOTA_IBS_MUN_2026`
0,0003 → 0,0000; textos de fundamento e docstring atualizados.
`tests/test_calc.py`, `tests/test_api.py` e `README.md` (exemplo) atualizados.
Após a correção: **23 testes pytest passando** e divergência zero nos 5
casos comparáveis (T1–T5), incluindo arredondamento e município diferente.
Script de comparação: `~/workspace/comparar-rtc-prisma.py`.

## Achado no motor oficial (não é divergência do Prisma)

**2027, CST 000 / cClassTrib 000001 → HTTP 500 no oficial.**
`POST /regime-geral` com `dhFatoGerador` 2027-03-10, NCM 24021000 ou
22030000, retorna `{"status":500,"title":"Erro de sistema não previsto",
"detail":"Query did not return a unique result: 2 results were returned"}`.
Causa: a tabela `CLASSIFICACAO_TRIBUTARIA` do seed oficial (B0001) tem
**duas linhas com `CLTR_CD='000001'`** — ID 1 (vigência 2026-01-01, fim
NULL) e ID 139 (vigência 2027-01-01, fim NULL, SITR 19 = IS) — e a consulta
`buscarClassificacaoTributaria` (retorno único) aceita as duas para 2027,
porque a linha de 2026 nunca termina. Nenhuma migração do repositório
fecha a vigência da linha 1. O próprio exemplo dos docs oficiais
(item com NCM 22030000, CST 000, 000001, 2027-03-10) cai nesse erro.
Para 2026 a consulta retorna exatamente 1 linha. Ou seja: **não foi
possível comparar o caso 2027 CST 000** — o oficial quebra antes de
calcular. O Prisma, no modo simulado, calcula (ex.: base 100, nominais
8,8 / 0,05 / 0,05 → CBS 8,80 / IBS UF 0,05 / Mun 0,05 / total 0,10).

## O que a RTC cobre e o Prisma ainda não cobre

- **CST ≠ 000** (ex.: CST 200 com redução de 60% — T6) e demais
  tratamentos (diferimento, monofasia, isenção, alíquota zero etc.).
- **Imposto Seletivo (IS)** — nem cálculo, nem cClassTrib com IS.
- **Simples Nacional** (o oficial tem `V0071__calculo_simples_nacional`).
- **2027 real** (sem simulação): o Prisma só aceita 2027 simulado, com
  alíquotas nominais informadas; as taxas oficiais de 2027 não existem.
- Validação NCM/NBS × cClassTrib (ex.: erro `REG-011`), base de cálculo
  unificada (NF-e/NFC-e e NFS-e), geração/validação de XML (`/xml/generate`,
  `/xml/validate`), dados abertos (CST, cClassTrib, fundamentações).
- Redução de base, crédito presumido, apropriação de créditos,
  transferência de CBS, compra governamental, monofasia com retenção etc.

## O que falta para zerar a divergência (próximos passos)

1. **Subir a correção local** para o GitHub (commit no Prisma) — depende de
   aprovação; nada foi enviado.
2. Ampliar o diferencial: CST 200/010/400 etc., IS, Simples, NCM inválida
   (REG-011) e base unificada — exige implementar esses casos no Prisma
   antes de comparar.
3. Re-rodar o `mvn -o flyway:migrate` real para fechar a pendência do banco
   (V0011) e confirmar o achado do HTTP 500 em 2027 com o banco 100%
   oficial — e, se confirmado, reportar à Receita (issue no repositório).
