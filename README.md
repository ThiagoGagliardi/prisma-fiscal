# Prisma Fiscal

> NF-e e NFC-e com cálculo de IBS/CBS, painel, API e MCP — a partir do [sped-nfe](https://github.com/nfephp-org/sped-nfe), muito melhor.

## Visão

O Prisma Fiscal recria o sped-nfe como um serviço completo, não só uma biblioteca: uma nota entra, e todos os tributos saem decompostos — como a luz passa por um prisma.

## Arquitetura híbrida

- **Núcleo PHP por baixo:** o sped-nfe como dependência, com atribuição — XML, assinatura, validação XSD e comunicação SOAP com a SEFAZ.
- **Serviço novo em Python + FastAPI por cima:** REST, painel em pt-BR, MCP, CLI, validação em lote, importação de planilha e cálculo de tributos.

Reescrever o núcleo PHP do zero seria anos de Notas Técnicas. O que muda é tudo ao redor dele.

## O que o original faz

O [sped-nfe](https://github.com/nfephp-org/sped-nfe) (nfephp-org, 1.658 estrelas, LGPLv3 ou MIT) é uma biblioteca PHP que gera, assina e envia NF-e (modelo 55) e NFC-e (modelo 65) para todas as SEFAZ. Já traz as tags IBS/CBS da NT 2025.002, mas só recebe os valores prontos — não calcula tributo nenhum.

## O que o Prisma vai ter de diferente

- **Cálculo de IBS/CBS via calculadora RTC oficial**, com teste diferencial automático (divergência zero contra o motor oficial).
- **API REST + painel em pt-BR + MCP + CLI**.
- **Validação em lote e importação de planilha**: colar uma planilha de itens e receber CBS/IBS/IS por item, com fundamento legal, CST/cClassTrib e o XML do grupo gerado e validado.
- **NFS-e Nacional** (NT 009, novos endpoints v1.02), aproveitando o trabalho do fork Corvo.
- **Emissão de teste de ponta a ponta**: NF-e/NFC-e em homologação, DANFE/DANFSe e reconciliação.
- **Split payment** como módulo separado e testado.
- **100% funcional, com testes**: suíte com casos reais de 2026, CI no GitHub, docs em pt-BR, sem provedor pago e sem pedir chave para consultar.

## Serviço Python (passo 3)

Serviço FastAPI em `app/`, cálculo local com as alíquotas de referência de 2026.

### Como rodar

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run.sh        # sobe em http://127.0.0.1:8000
```

Ou, com o ambiente já criado: `.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`.

### Testes

```bash
.venv/bin/python -m pytest -q
```

51 testes, todos passando: cálculo 2026 (incluindo R$ 100,00 → CBS 0,90 / IBS 0,10), CST 200 com redução de alíquota, Imposto Seletivo, Simples Nacional e base unificada, bordas (valor zero, CST inválido, competência inválida, arredondamento HALF_EVEN), API e importação de planilha CSV/XLSX.

### Endpoints

| Método | Rota | O que faz |
|---|---|---|
| GET | `/v1/health` | Saúde do serviço |
| POST | `/v1/calcular` | IBS/CBS de um item (CST 000 e 200, com IS opcional) |
| POST | `/v1/calcular/lote` | IBS/CBS de uma lista de itens (até 1000) |
| POST | `/v1/importar-planilha` | CSV/XLSX, uma linha por item |
| POST | `/v1/calcular/simples` | IBS/CBS no Simples Nacional (2027 simulado) |
| POST | `/v1/base-calculo-unificada` | baseRG / baseIS / baseSN (fórmula oficial) |

### Cobertura (ampliação)

- **CST 200 (alíquota reduzida):** a redução é da alíquota, não da base — alíquota efetiva = nominal × (1 − pRedAliq/100), base integral. O percentual vem da tabela oficial `PERCENTUAL_REDUCAO` da RTC 1.7.3 (53 códigos, ex.: 200028 educação 60%, 200003 cesta básica 100%, 200047 bares e restaurantes 40%) ou informado explicitamente em `percentual_reducao`.
- **Imposto Seletivo:** só 2027 simulado (vigência do IS: 2027-01-01), alíquota ad valorem nominal informada. vIS = base × alíquota; a base do IBS/CBS é a base do IS somada ao vIS, conforme o exemplo oficial da RTC.
- **Simples Nacional:** só 2027 simulado. Regimes: 1 SN pleno (IBS+CBS pelo SN), 2 sublimite (CBS pelo SN + IBS regular) e 3 somente receita (regime regular). Alíquotas pIBSSN/pCBSSN informadas pelo usuário. MEI não apura IBS/CBS pelo SN (baseSN inaplicável no modelo oficial); opção pendente sai como pendente/suspenso; NFS-e exige alíquotas com 2 casas e não admite IS.
- **Base unificada:** baseSN = vProd + vFrete + vSeg + vOutro − vDesc + vIS (vIS só a partir de 2027); baseIS = soma − vICMS − vFCP (− vPIS − vCOFINS só em 2026); baseRG = baseIS + vIS (vIS só a partir de 2027).
- **Política numérica (ADR003 da RTC):** arredondamento HALF_EVEN; alíquota efetiva publicada a 4 casas e é ela que multiplica a base; somas usam os valores publicados (vIBS = vIBSUF + vIBSMun).

### Exemplo

```bash
curl -X POST http://127.0.0.1:8000/v1/calcular \
  -H 'Content-Type: application/json' \
  -d '{"valor": 100.00, "cst": "000", "cclass_trib": "000001", "descricao": "Serviço de teste"}'
```

Resposta (resumida):

```json
{
  "valor": 100.0,
  "base_calculo": 100.0,
  "cst": "000",
  "cclass_trib": "000001",
  "competencia": "2026-12",
  "regime": "regular",
  "simulado": false,
  "v_cbs": 0.9,
  "v_ibs_uf": 0.1,
  "v_ibs_municipio": 0.0,
  "v_ibs": 0.1,
  "v_total_tributos": 1.0,
  "fundamento_legal": "LC 214/2025, arts. 3º e 4º (IBS e CBS); alíquotas de referência de 2026 (CBS 0,9% e IBS 0,1%, sendo 0,10% UF e 0,00% município) conforme NT 2025.002 e calculadora RTC 1.7.3 (teste diferencial, 2026-12-06).",
  "grupo_ibscbs_xml": "<IBSCBS><CST>000</CST><cClassTrib>000001</cClassTrib><gIBSCBS><vBC>100.00</vBC><gIBSUF><pIBSUF>0.1000</pIBSUF><vIBSUF>0.10</vIBSUF></gIBSUF><gIBSMun><pIBSMun>0.0000</pIBSMun><vIBSMun>0.00</vIBSMun></gIBSMun><gCBS><pCBS>0.9000</pCBS><vCBS>0.90</vCBS></gCBS><vIBS>0.10</vIBS></gIBSCBS></IBSCBS>"
}
```

O XML do grupo IBSCBS segue a mesma ordem de tags do `TraitTagDetIBSCBS` do sped-nfe.

### Planilha

CSV ou XLSX com cabeçalho na primeira linha. Colunas: `valor` (obrigatória), `cst`, `cclass_trib`, `competencia`, `descricao`, `percentual_reducao` (CST 200), `is_cst`, `is_cclass_trib`, `is_base_calculo`, `is_aliquota_ad_valorem` (IS, fração). Linhas com erro não derrubam o arquivo: entram em `erros` com o número da linha e o motivo.

```bash
curl -X POST http://127.0.0.1:8000/v1/importar-planilha \
  -F 'arquivo=@itens.csv'
```

### Limites honestos (cobertura ampliada)

- **Só competência 2026 no regime regular.** Competência 2027 só é aceita como simulação, com alíquotas nominais informadas (`simulado=true`, `aliquota_cbs`, `aliquota_ibs_uf`, `aliquota_ibs_mun`), e vem marcada como `simulado: true` — as taxas de 2027 ainda não foram publicadas pela Receita.
- **CST 000 e 200.** Demais tratamentos (diferimento, monofasia, isenção, alíquota zero, CST 010/011/220/400/510 etc.) não são calculados aqui.
- **Imposto Seletivo só em 2027 simulado**, com alíquota ad valorem informada — não há tabela de alíquotas de IS por NCM/NBS (a oficial também exige alíquotas nominais em 2027).
- **Simples Nacional só em 2027 simulado**, com pIBSSN/pCBSSN informadas. O cálculo do Simples vive na API própria da Receita (api-simples-nacional); aqui o modelo segue as tabelas e fórmulas da RTC 1.7.3 (V0071), e a base unificada é conferida contra o endpoint oficial.
- **Sem transmissão à SEFAZ, sem certificado, sem emissão.** Este passo só calcula.
- **Sem dependência de rede com a calculadora RTC oficial.** O cálculo é local. A validação é o teste diferencial contra o motor oficial (docs/teste-diferencial-rtc.md).

## Status

**Passo 1b — original provado offline (06/12/2026):**

- PHP 8.3.6 + Composer 2.7.1
- PHPUnit: **613 testes / 2.720 assertions, 0 falhas**
- NF-e montada, validada no XSD e assinada com certificado de teste, com grupo IBSCBS
- CBS **0,90** / IBS **0,10** em R$ 100,00 (alíquotas 2026: CBS 0,9%, IBS 0,1%)
- Sem transmissão à SEFAZ — os 138 testes de envio e consulta só rodam em homologação, com certificado real

**Passo 3 — serviço Python (06/12/2026):**

- FastAPI, 51 testes passando, serviço provado ao vivo em `127.0.0.1:8000`
- Cálculo 2026, lote e planilha (CSV/XLSX) funcionando
- Cobertura ampliada (06/12/2026): CST 200 com tabela oficial de reduções, Imposto Seletivo (2027 simulado), Simples Nacional (2027 simulado) e base unificada; arredondamento HALF_EVEN conforme ADR003 da RTC

**Passo 4 — emissão de teste, parte offline (07/12/2026):**

- Integração Prisma → sped-nfe provada: item de R$ 100,00 calculado pelo serviço ao vivo (`POST /v1/calcular` → CBS 0,90 / IBS UF 0,10 / Mun 0,00) e montado com o `Make` do sped-nfe
- NF-e modelo 55, chave `35261258716523000119550010000000301456231172`, XML assinado de 6.467 bytes, válido no XSD PL_010_V1.30, assinatura conferida
- NFC-e modelo 65, chave `35261258716523000119650010000000311683257571`, XML assinado + QRCode de 6.793 bytes, válido no XSD, assinatura conferida
- Ambas com o grupo `<gIBSCBS>` (CST 000, cClassTrib 000001) e `vTotTrib` 1,00
- Prova reproduzível em `scripts/prova-emissao-passo4.php`; XMLs em `docs/passo4/`
- **Não provado aqui:** envio de lote, consulta de recibo/chave e status na SEFAZ (os 138 testes de `ToolsTest`/`CommunicationCoverageTest`) — só rodam em homologação, com certificado A1 real. Nada foi transmitido à SEFAZ.

## Roadmap

1. **Passo 2 — escopo e repositório:** este repositório, abordagem híbrida confirmada.
2. **Passo 3 — serviço Python:** API + painel + lote/planilha + cálculo IBS/CBS 2026 com teste diferencial contra a RTC oficial. ✅ API, lote e planilha prontos; teste diferencial e painel são os próximos subpassos.
3. **Passo 4 — emissão de teste:** parte offline provada em 07/12/2026 (NF-e 55 e NFC-e 65 montadas com o cálculo do Prisma, validadas no XSD e assinadas com certificado de teste). Falta a homologação: envio e consulta na SEFAZ com certificado A1 real. Depois: NFS-e Nacional (NT 009) e split payment separado.
4. **Passo 5 — publicar e divulgar:** README em pt-BR, CI verde, release v0.1.0.

## Atribuição

Este projeto usa o [sped-nfe](https://github.com/nfephp-org/sped-nfe) (nfephp-org), licenciado sob LGPLv3 ou MIT, como núcleo PHP. Não é um fork do sped-nfe nem um produto oficial.

## Avisos

- O Prisma Fiscal **não é oficial da SEFAZ nem da Receita Federal** e **não é consultoria tributária**. Os cálculos seguem a legislação e a calculadora RTC oficial, mas a responsabilidade tributária é de quem emite.
- Competência 2027 no regime regular só com alíquotas nominais publicadas, marcada como simulada até a Receita publicar as taxas.

## Licença

A definir (proposta: MIT — a registrar na criação do repositório).
