<?php
declare(strict_types=1);

$FAST_BIN  = __DIR__ . '/pudy_fast.bin';
$META_JSON = __DIR__ . '/pudy_meta.json';

// 1. Odeslání metadat (slovníky + souřadnice dlaždic) při startu mapy
if (isset($_GET['meta'])) {
    header('Content-Type: application/json; charset=utf-8');
    // Předáme přímo soubor bez re-parsování v PHP (minimální zátěž RAM i CPU)
    readfile($META_JSON);
    exit;
}

// 2. Dávkové stažení binárních dat pro viditelné dlaždice
$input = json_decode(file_get_contents('php://input'), true);
$requestedTiles = $input['tiles'] ?? [];

if (!is_array($requestedTiles) || empty($requestedTiles)) {
    http_response_code(400);
    exit;
}

$meta = json_decode(file_get_contents($META_JSON), true);
$tilesMeta = $meta['tiles'] ?? [];

header('Content-Type: application/octet-stream');

$fp = fopen($FAST_BIN, 'rb');
if (!$fp) {
    http_response_code(500);
    exit;
}

// Formát odpovědi pro každou dlaždici:
// [1B keyLen][key][4B gridLen][4B legendLen][gridGzipBytes][legendGzipBytes]
foreach ($requestedTiles as $tileKey) {
    if (!isset($tilesMeta[$tileKey])) {
        continue;
    }

    [$gOff, $gLen] = $tilesMeta[$tileKey]['b'];
    [$lOff, $lLen] = $tilesMeta[$tileKey]['l'];

    // Protože legend leží hned za gridem, přečteme oba bloky jedním skokem
    fseek($fp, $gOff);
    $combinedData = fread($fp, $gLen + $lLen);

    $keyLen = strlen($tileKey);
    echo pack('C', $keyLen) . $tileKey . pack('VV', $gLen, $lLen) . $combinedData;
}

fclose($fp);
