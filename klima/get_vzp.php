<?php
// get_vzp.php?vrstva=vapr|srad|vitr&mesic=1..12   -> přehled 0,25° (mapa)
// get_vzp.php?lat=50.72&lon=15.17                  -> detailní dlaždice 1°x1° (bod, polygon)
ini_set('zlib.output_compression', '0');          // data už jsou gzip
$dir  = __DIR__ . '/';
$off = 0; $len = 0;

if (isset($_GET['vrstva'])) {
    $reg = json_decode(file_get_contents($dir . 'vzp.json'), true);
    $v = $_GET['vrstva']; $m = (int)($_GET['mesic'] ?? 0) - 1;
    if (!is_string($v) || !isset($reg['prehled']['bloky'][$v][$m])) { http_response_code(400); exit; }
    [$off, $len] = $reg['prehled']['bloky'][$v][$m];
} else {
    if (!is_numeric($_GET['lat'] ?? null) || !is_numeric($_GET['lon'] ?? null)) { http_response_code(400); exit; }
    $y = (int)floor(90 - (float)$_GET['lat']);
    $x = (int)floor((float)$_GET['lon'] + 180);
    $x = (($x % 360) + 360) % 360;
    if ($y < 0 || $y >= 150) { http_response_code(204); exit; }
    $i = fopen($dir . 'vzp.idx', 'rb');
    fseek($i, ($y * 360 + $x) * 8);
    ['o' => $off, 'l' => $len] = unpack('Vo/Vl', fread($i, 8));
    fclose($i);
    if ($len === 0) { http_response_code(204); exit; }   // moře
}

$f = fopen($dir . 'vzp.gz.bin', 'rb');
fseek($f, $off);
header('Content-Type: application/octet-stream');
header('Content-Encoding: gzip');
header('Content-Length: ' . $len);
header('Cache-Control: public, max-age=604800');
echo fread($f, $len);
