<?php
declare(strict_types=1);

// Metadata a kombinace jsou už zagzipované, PHP je jen pošle
$soubory = ['meta' => ['svet2_meta.json.gz', 'application/json; charset=utf-8'],
            'kombinace' => ['svet2_kombinace.bin.gz', 'application/octet-stream']];
foreach ($soubory as $param => [$file, $type]) {
    if (isset($_GET[$param])) {
        ini_set('zlib.output_compression', '0');
        header("Content-Type: $type");
        header('Content-Encoding: gzip');
        header('Content-Length: ' . filesize(__DIR__ . "/$file"));
        readfile(__DIR__ . "/$file");
        exit;
    }
}

$input = json_decode(file_get_contents('php://input'), true);
$tiles = $input['tiles'] ?? [];
if (!is_array($tiles) || !$tiles || count($tiles) > 512) { http_response_code(400); exit; }

$ix = fopen(__DIR__ . '/svet2_index.bin', 'rb');
$fp = fopen(__DIR__ . '/svet2_dlazdice.bin', 'rb');
if (!$fp || !$ix) { http_response_code(500); exit; }
header('Content-Type: application/octet-stream');

// [1B délka klíče][klíč][4B délka dat][gzip data]; délka 0 = dlaždice neexistuje
foreach ($tiles as $key) {
    if (!is_string($key) || strlen($key) > 20) continue;
    $off = $len = 0;
    if (preg_match('~^(4|6|8)/(\d{1,3})/(\d{1,3})$~', $key, $m)) {
        [, $z, $x, $y] = array_map('intval', $m);
        $n = 1 << $z;
        if ($x < $n && $y < $n) {
            fseek($ix, ([4 => 0, 6 => 256, 8 => 4352][$z] + $x * $n + $y) * 8);
            ['o' => $off, 'l' => $len] = unpack('Vo/Vl', fread($ix, 8));
        }
    }
    echo pack('C', strlen($key)), $key, pack('V', $len);
    if ($len) { fseek($fp, $off); echo fread($fp, $len); }
}
fclose($fp);
