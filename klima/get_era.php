<?php
// ?d=x,y detail 1 km | ?h=x,y hrubé řady | ?p=temp|vapr|srad&t=N přehled | ?w=1..12 normál větru
ini_set('zlib.output_compression', '0');
$dir = __DIR__ . '/';
function konec($c) { http_response_code($c); exit; }
if (isset($_GET['d']) || isset($_GET['h'])) {
    $h = isset($_GET['h']);
    if (!preg_match('/^(\d{1,3}),(\d{1,3})$/', (string)($_GET[$h ? 'h' : 'd']), $m) || $m[1] > 359 || $m[2] > ($h ? 150 : 149)) konec(400);
    $i = fopen($dir . 'era.idx', 'rb');
    fseek($i, (($h ? 54000 : 0) + $m[2] * 360 + $m[1]) * 8);
    ['o' => $off, 'l' => $len] = unpack('Vo/Vl', fread($i, 8));
} else {
    $r = json_decode(file_get_contents($dir . 'era.json'), true);
    $e = isset($_GET['w']) ? ($r['vitr_normal'][(int)$_GET['w'] - 1] ?? null)
        : ($r['prehled'][(string)($_GET['p'] ?? '')][(int)($_GET['t'] ?? -1)] ?? null);
    if (!$e) konec(400);
    [$off, $len] = $e;
}
if (!$len) konec(204);
header('Content-Type: application/octet-stream');
header('Content-Encoding: gzip');
header('Content-Length: ' . $len);
$f = fopen($dir . 'era.gz.bin', 'rb'); fseek($f, $off); echo fread($f, $len);
