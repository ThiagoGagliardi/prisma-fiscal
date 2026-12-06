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

## Status

**Passo 1b — original provado offline (06/12/2026):**

- PHP 8.3.6 + Composer 2.7.1
- PHPUnit: **613 testes / 2.720 assertions, 0 falhas**
- NF-e montada, validada no XSD e assinada com certificado de teste, com grupo IBSCBS
- CBS **0,90** / IBS **0,10** em R$ 100,00 (alíquotas 2026: CBS 0,9%, IBS 0,1%)
- Sem transmissão à SEFAZ — os 138 testes de envio e consulta só rodam em homologação, com certificado real

## Roadmap

1. **Passo 2 — escopo e repositório:** este repositório, abordagem híbrida confirmada.
2. **Passo 3 — serviço Python:** API + painel + lote/planilha + cálculo IBS/CBS 2026 com teste diferencial contra a RTC oficial.
3. **Passo 4 — emissão de teste:** NF-e/NFC-e em homologação com certificado de teste, depois NFS-e Nacional (NT 009) e split payment separado.
4. **Passo 5 — publicar e divulgar:** README em pt-BR, CI verde, release v0.1.0.

## Atribuição

Este projeto usa o [sped-nfe](https://github.com/nfephp-org/sped-nfe) (nfephp-org), licenciado sob LGPLv3 ou MIT, como núcleo PHP. Não é um fork do sped-nfe nem um produto oficial.

## Avisos

- O Prisma Fiscal **não é oficial da SEFAZ nem da Receita Federal** e **não é consultoria tributária**. Os cálculos seguem a legislação e a calculadora RTC oficial, mas a responsabilidade tributária é de quem emite.
- Competência 2027 no regime regular só com alíquotas nominais publicadas, marcada como simulada até a Receita publicar as taxas.

## Licença

A definir (proposta: MIT — a registrar na criação do repositório).
