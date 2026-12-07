<?php
/**
 * Prova do passo 4 do Prisma Fiscal (offline, sem transmissão à SEFAZ).
 *
 * Integra o cálculo do Prisma (serviço FastAPI local, /v1/calcular) ao
 * fluxo do sped-nfe: monta NF-e modelo 55 e NFC-e modelo 65 com o grupo
 * IBSCBS usando os valores calculados pelo Prisma, valida contra o XSD
 * (PL_010_V1.30) e assina com o certificado de TESTE do próprio
 * repositório sped-nfe (tests/fixtures/certs/novo_test_certificate.pfx).
 *
 * NADA é transmitido à SEFAZ aqui. Envio de lote, consulta de recibo/
 * chave e status (ToolsTest/CommunicationCoverageTest, 138 testes) só
 * rodam em homologação, com certificado A1 real.
 *
 * Uso:
 *   1. Suba o Prisma: cd ~/workspace/prisma-fiscal && ./run.sh
 *   2. php scripts/prova-emissao-passo4.php
 */

declare(strict_types=1);

error_reporting(E_ERROR);
ini_set('display_errors', 'On');

require '/home/hatch/workspace/sped-nfe-original/vendor/autoload.php';

use NFePHP\Common\Certificate;
use NFePHP\Common\Signer;
use NFePHP\Common\Validator;
use NFePHP\NFe\Factories\QRCode;
use NFePHP\NFe\Make;

$spedBase = '/home/hatch/workspace/sped-nfe-original';
$outDir = '/home/hatch/workspace/prisma-fiscal/docs/passo4';
if (!is_dir($outDir)) {
    mkdir($outDir, 0777, true);
}

// ---------------------------------------------------------------------------
// 1. Cálculo do Prisma (lido do JSON capturado do serviço ao vivo)
// ---------------------------------------------------------------------------
$calc = json_decode(file_get_contents('/tmp/prisma-calculo.json'), true);
if (!$calc) {
    fwrite(STDERR, "ERRO: /tmp/prisma-calculo.json ausente ou inválido.\n");
    exit(1);
}
$base = (float) $calc['base_calculo'];          // 100.00
$vCBS = (float) $calc['v_cbs'];                 // 0.90
$vIBSUF = (float) $calc['v_ibs_uf'];            // 0.10
$vIBSMun = (float) $calc['v_ibs_municipio'];    // 0.00
$pCBS = (float) $calc['aliquotas_efetivas']['cbs'] * 100;        // 0.90 (%)
$pIBSUF = (float) $calc['aliquotas_efetivas']['ibs_uf'] * 100;   // 0.10 (%)
$pIBSMun = (float) $calc['aliquotas_efetivas']['ibs_municipio'] * 100; // 0.00 (%)

printf("Prisma: base %.2f | CBS %.2f (%.2f%%) | IBS UF %.2f (%.2f%%) | IBS Mun %.2f (%.2f%%)\n",
    $base, $vCBS, $pCBS, $vIBSUF, $pIBSUF, $vIBSMun, $pIBSMun);

$xsd = $spedBase . '/schemes/PL_010_V1.30/nfe_v4.00.xsd';
$certContent = file_get_contents($spedBase . '/tests/fixtures/certs/novo_test_certificate.pfx');
$certificate = Certificate::readPfx($certContent, 'nfephp');

function valida(string $rotulo, string $xml, string $xsd): bool
{
    try {
        Validator::isValid($xml, $xsd);
        printf("  [%s] XSD válido: SIM\n", $rotulo);
        return true;
    } catch (Throwable $e) {
        printf("  [%s] XSD válido: NÃO — %s\n", $rotulo, $e->getMessage());
        return false;
    }
}

function assina(string $xml, Certificate $certificate): array
{
    $assinado = Signer::sign($certificate, $xml, 'infNFe', 'Id');
    $ok = Signer::signatureCheck($assinado);
    printf("  Assinatura confere: %s\n", $ok ? 'SIM' : 'NÃO');
    return [$assinado, $ok];
}

// ---------------------------------------------------------------------------
// 2. Monta uma nota (55 ou 65) com os valores do Prisma
// ---------------------------------------------------------------------------
function montaNota(int $modelo, int $nNF, array $calc, float $base, float $vCBS,
    float $vIBSUF, float $vIBSMun, float $pCBS, float $pIBSUF, float $pIBSMun): Make
{
    $mk = new Make('PL_010_V1.30');
    $mk->setOnlyAscii(false);

    $mk->taginfNFe((object) ['Id' => null, 'versao' => '4.00']);

    $mk->tagide((object) [
        'cUF' => 35,
        'cNF' => null,
        'natOp' => 'VENDA DE MERCADORIA',
        'mod' => $modelo,
        'serie' => 1,
        'nNF' => $nNF,
        'dhEmi' => null,
        'dhSaiEnt' => null,
        'tpNF' => 1,
        'idDest' => 1,
        'cMunFG' => 3550308,
        'cMunFGIBS' => null,
        'tpImp' => $modelo === 65 ? 4 : 1,
        'tpEmis' => 1,
        'cDV' => null,
        'tpAmb' => 2, // homologação
        'finNFe' => 1,
        'indFinal' => 1,
        'indPres' => $modelo === 65 ? 1 : 9,
        'indIntermed' => 0,
        'procEmi' => 0,
        'verProc' => 'PRISMA-0.2.0',
        'dhCont' => null,
        'xJust' => null,
    ]);

    $mk->tagEmit((object) [
        'xNome' => 'PRISMA FISCAL TESTE LTDA',
        'xFant' => 'PRISMA',
        'IE' => '111111111111',
        'IEST' => null,
        'IM' => null,
        'CNAE' => null,
        'CRT' => 3,
        'CNPJ' => '58716523000119',
        'CPF' => null,
    ]);
    $mk->tagenderEmit((object) [
        'xLgr' => 'RUA TESTE PRISMA',
        'nro' => '100',
        'xCpl' => null,
        'xBairro' => 'CENTRO',
        'cMun' => 3550308,
        'xMun' => 'SAO PAULO',
        'UF' => 'SP',
        'CEP' => '01000000',
        'cPais' => 1058,
        'xPais' => 'Brasil',
        'fone' => null,
    ]);

    $mk->tagdest((object) [
        'xNome' => 'CONSUMIDOR TESTE',
        'CNPJ' => '12345678901234',
        'CPF' => null,
        'idEstrangeiro' => null,
        'indIEDest' => 9,
        'IE' => null,
        'ISUF' => null,
        'IM' => null,
        'email' => null,
    ]);

    $std = new stdClass();
    $std->item = 1;
    $std->cProd = '0001';
    $std->cEAN = 'SEM GTIN';
    $std->cBarra = 'SEM GTIN';
    $std->xProd = 'PRODUTO TESTE PRISMA FISCAL';
    $std->NCM = 24021000;
    $std->CEST = null;
    $std->indEscala = null;
    $std->CNPJFab = null;
    $std->cBenef = null;
    $std->EXTIPI = null;
    $std->CFOP = 5102;
    $std->uCom = 'UN';
    $std->qCom = 1;
    $std->vUnCom = 100.00;
    $std->vProd = 100.00;
    $std->cEANTrib = 'SEM GTIN';
    $std->uTrib = 'UN';
    $std->qTrib = 1;
    $std->vUnTrib = 100.00;
    $std->vFrete = null;
    $std->vSeg = null;
    $std->vDesc = null;
    $std->vOutro = null;
    $std->indTot = 1;
    $std->indBemMovelUsado = null;
    $std->xPed = null;
    $std->nItemPed = null;
    $std->nFCI = null;
    $std->vItem = null;
    $mk->tagprod($std);

    $std = new stdClass();
    $std->item = 1;
    $std->vTotTrib = 1.00; // IBS + CBS calculados pelo Prisma
    $mk->tagimposto($std);

    $std = new stdClass();
    $std->item = 1;
    $std->orig = 0;
    $std->CST = '00';
    $std->modBC = '3';
    $std->vBC = 100.00;
    $std->pICMS = 18.00;
    $std->vICMS = 18.00;
    $std->pFCP = null;
    $std->vFCP = null;
    $std->vBCFCP = null;
    $std->modBCST = null;
    $std->pMVAST = null;
    $std->pRedBCST = null;
    $std->vBCST = null;
    $std->pICMSST = null;
    $std->vICMSST = null;
    $std->vBCFCPST = null;
    $std->pFCPST = null;
    $std->vFCPST = null;
    $std->vICMSDeson = null;
    $std->motDesICMS = null;
    $std->pRedBC = null;
    $std->vICMSOp = null;
    $std->pDif = null;
    $std->vICMSDif = null;
    $std->vBCSTRet = null;
    $std->pST = null;
    $std->vICMSSTRet = null;
    $std->vBCFCPSTRet = null;
    $std->pFCPSTRet = null;
    $std->vFCPST = null;
    $std->pRedBCEfet = null;
    $std->vBCEfet = null;
    $std->pICMSEfet = null;
    $std->vICMSEfet = null;
    $mk->tagICMS($std);

    // Grupo IBSCBS com os valores calculados pelo Prisma (CST 000, 000001).
    $mk->tagIBSCBS((object) [
        'item' => 1,
        'CST' => '000',
        'cClassTrib' => '000001',
        'vBC' => $base,
        'gIBSUF_pIBSUF' => $pIBSUF,
        'gIBSUF_pDif' => null,
        'gIBSUF_vDif' => null,
        'gIBSUF_vDevTrib' => null,
        'gIBSUF_pRedAliq' => null,
        'gIBSUF_pAliqEfet' => $pIBSUF,
        'gIBSUF_vIBSUF' => $vIBSUF,
        'gIBSMun_pIBSMun' => $pIBSMun,
        'gIBSMun_pDif' => null,
        'gIBSMun_vDif' => null,
        'gIBSMun_vDevTrib' => null,
        'gIBSMun_pRedAliq' => null,
        'gIBSMun_pAliqEfet' => $pIBSMun,
        'gIBSMun_vIBSMun' => $vIBSMun,
        'gCBS_pCBS' => $pCBS,
        'gCBS_pDif' => null,
        'gCBS_vCBSOp' => null,
        'gCBS_vDif' => null,
        'gCBS_vDevTrib' => null,
        'gCBS_pRedAliq' => null,
        'gCBS_pAliqEfet' => $pCBS,
        'gCBS_vCBS' => $vCBS,
    ]);

    $mk->tagtransp((object) ['modFrete' => 9]);

    $mk->tagpag((object) ['vTroco' => 0]);
    $mk->tagdetpag((object) [
        'indPag' => 0,
        'tPag' => '01',
        'xPag' => null,
        'vPag' => 100.00,
        'dPag' => null,
        'tpIntegra' => null,
        'CNPJ' => null,
        'tBand' => null,
        'cAut' => null,
        'CNPJPag' => null,
        'UFPag' => null,
        'CNPJReceb' => null,
        'idTermPag' => null,
    ]);

    $mk->montaNFe();
    return $mk;
}

// ---------------------------------------------------------------------------
// 3. NF-e modelo 55
// ---------------------------------------------------------------------------
echo "\n== NF-e modelo 55 (nNF 30) ==\n";
$mk55 = montaNota(55, 30, $calc, $base, $vCBS, $vIBSUF, $vIBSMun, $pCBS, $pIBSUF, $pIBSMun);
$xml55 = $mk55->getXML();
$chave55 = $mk55->getChave();
printf("Chave: %s\nXML: %d bytes\n", $chave55, strlen($xml55));
printf("Contém <gIBSCBS>: %s | <vCBS>0.90</vCBS>: %s | <vIBSUF>0.10</vIBSUF>: %s\n",
    str_contains($xml55, '<gIBSCBS>') ? 'SIM' : 'NÃO',
    str_contains($xml55, '<vCBS>0.90</vCBS>') ? 'SIM' : 'NÃO',
    str_contains($xml55, '<vIBSUF>0.10</vIBSUF>') ? 'SIM' : 'NÃO');
$okXsd55 = valida('NF-e 55 sem assinatura (esperado: NÃO — o XSD exige Signature)', $xml55, $xsd);
file_put_contents("$outDir/nfe-55.xml", $xml55);
[$xml55Ass, $okAss55] = assina($xml55, $certificate);
$okXsd55Ass = valida('NF-e 55 assinada', $xml55Ass, $xsd);
file_put_contents("$outDir/nfe-55-assinada.xml", $xml55Ass);
printf("XML assinado: %d bytes\n", strlen($xml55Ass));

// ---------------------------------------------------------------------------
// 4. NFC-e modelo 65 (+ QRCode)
// ---------------------------------------------------------------------------
echo "\n== NFC-e modelo 65 (nNF 31) ==\n";
$mk65 = montaNota(65, 31, $calc, $base, $vCBS, $vIBSUF, $vIBSMun, $pCBS, $pIBSUF, $pIBSMun);
$xml65 = $mk65->getXML();
$chave65 = $mk65->getChave();
printf("Chave: %s\nXML: %d bytes\n", $chave65, strlen($xml65));
printf("Contém <gIBSCBS>: %s | <vCBS>0.90</vCBS>: %s | <vIBSUF>0.10</vIBSUF>: %s\n",
    str_contains($xml65, '<gIBSCBS>') ? 'SIM' : 'NÃO',
    str_contains($xml65, '<vCBS>0.90</vCBS>') ? 'SIM' : 'NÃO',
    str_contains($xml65, '<vIBSUF>0.10</vIBSUF>') ? 'SIM' : 'NÃO');
$okXsd65 = valida('NFC-e 65 sem assinatura (esperado: NÃO — o XSD exige Signature)', $xml65, $xsd);
file_put_contents("$outDir/nfce-65.xml", $xml65);
[$xml65Ass, $okAss65] = assina($xml65, $certificate);
$okXsd65Ass = valida('NFC-e 65 assinada', $xml65Ass, $xsd);

// QRCode (versão 200, CSC de teste do config do sped-nfe, URLs de
// homologação SP — offline, só compõe a URL, sem nenhuma chamada de rede).
$dom = new DOMDocument('1.0', 'UTF-8');
$dom->loadXML($xml65Ass);
$xml65Qr = QRCode::putQRTag(
    $dom,
    'GPB0JBWLUR6HWFTVEAS6RJ69GPCROFPBBB8G', // CSC (token de teste)
    '000001',                                // CSCid
    '200',
    'https://www.homologacao.nfce.fazenda.sp.gov.br/qrcode',
    'https://www.homologacao.nfce.fazenda.sp.gov.br/consulta',
    $certificate
);
$okQr = str_contains($xml65Qr, '<infNFeSupl>') && str_contains($xml65Qr, '<qrCode>');
printf("  QRCode (infNFeSupl): %s\n", $okQr ? 'SIM' : 'NÃO');
$okXsd65Qr = valida('NFC-e 65 assinada + QRCode', $xml65Qr, $xsd);
file_put_contents("$outDir/nfce-65-assinada.xml", $xml65Qr);
printf("XML assinado + QRCode: %d bytes\n", strlen($xml65Qr));

// ---------------------------------------------------------------------------
// 5. Resumo
// ---------------------------------------------------------------------------
echo "\n== RESUMO ==\n";
// Veredito: o XML sem assinatura NÃO é válido por construção — o XSD
// exige o elemento Signature (ou infNFeSupl) como filho de NFe. O que
// vale é o XML assinado (e, na NFC-e, com QRCode).
$tudo = $okAss55 && $okXsd55Ass && $okAss65 && $okXsd65Ass && $okQr && $okXsd65Qr;
printf("NF-e 55  chave %s — XSD sem assinatura: esperado NÃO / assinatura %s / XSD assinada %s\n",
    $chave55, $okAss55 ? 'OK' : 'FALHOU', $okXsd55Ass ? 'OK' : 'FALHOU');
printf("NFC-e 65 chave %s — XSD sem assinatura: esperado NÃO / assinatura %s / XSD assinada %s / QRCode %s / XSD+QR %s\n",
    $chave65, $okAss65 ? 'OK' : 'FALHOU', $okXsd65Ass ? 'OK' : 'FALHOU',
    $okQr ? 'OK' : 'FALHOU', $okXsd65Qr ? 'OK' : 'FALHOU');
echo $tudo ? "PASSO 4 (offline): PROVADO\n" : "PASSO 4 (offline): FALHOU — ver mensagens acima\n";
exit($tudo ? 0 : 1);
