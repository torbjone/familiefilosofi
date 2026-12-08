<?php
// Enkel lagring av "ferdig"-markeringer og tommel opp/ned, felles for alle
// enheter i familien. Ingen innlogging (privat side). Data ligger i svar.json
// ved siden av denne filen.
//
//   GET  svar.php                  -> {"<slug>": {"ferdig": n, "opp": n, "ned": n}, ...}
//   POST svar.php  {"enhet": "...", "slug": "...", "ferdig": bool, "tommel": "opp"|"ned"|null}
//                                  -> oppdatert telleverk for det spørsmålet

header('Content-Type: application/json; charset=utf-8');

$FIL = __DIR__ . '/svar.json';
$GYLDIG = '/^[a-z0-9][a-z0-9-]{0,60}$/';

function les_data($fp) {
    $tekst = stream_get_contents($fp);
    $data = json_decode($tekst, true);
    return is_array($data) ? $data : [];
}

function tell_opp($data) {
    $ut = [];
    foreach ($data as $slug => $rad) {
        $ferdig = 0;
        $opp = 0;
        $ned = 0;
        foreach (($rad['enheter'] ?? []) as $svar) {
            if (!empty($svar['ferdig'])) $ferdig++;
            if (($svar['tommel'] ?? null) === 'opp') $opp++;
            if (($svar['tommel'] ?? null) === 'ned') $ned++;
        }
        $ut[$slug] = ['ferdig' => $ferdig, 'opp' => $opp, 'ned' => $ned];
    }
    return $ut;
}

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    $fp = is_file($FIL) ? fopen($FIL, 'r') : false;
    $data = [];
    if ($fp) {
        flock($fp, LOCK_SH);
        rewind($fp);
        $data = les_data($fp);
        flock($fp, LOCK_UN);
        fclose($fp);
    }
    echo json_encode(tell_opp($data), JSON_UNESCAPED_UNICODE);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $body = json_decode(file_get_contents('php://input'), true);
    if (!is_array($body)) {
        http_response_code(400);
        echo json_encode(['feil' => 'ugyldig JSON']);
        exit;
    }
    $slug = $body['slug'] ?? '';
    $enhet = $body['enhet'] ?? '';
    if (!is_string($slug) || !preg_match($GYLDIG, $slug) ||
        !is_string($enhet) || !preg_match($GYLDIG, $enhet)) {
        http_response_code(400);
        echo json_encode(['feil' => 'ugyldig slug eller enhet']);
        exit;
    }
    $ferdig = !empty($body['ferdig']);
    $tommel = $body['tommel'] ?? null;
    if (!in_array($tommel, ['opp', 'ned', null], true)) {
        $tommel = null;
    }

    // Sjekk at spørsmålet faktisk finnes på siden.
    $sp = json_decode(@file_get_contents(__DIR__ . '/data/sporsmal.json'), true);
    $finnes = false;
    foreach (($sp['sporsmal'] ?? []) as $s) {
        if (($s['slug'] ?? '') === $slug) {
            $finnes = true;
            break;
        }
    }
    if (!$finnes) {
        http_response_code(404);
        echo json_encode(['feil' => 'ukjent spørsmål']);
        exit;
    }

    $fp = fopen($FIL, 'c+');
    if (!$fp) {
        http_response_code(500);
        echo json_encode(['feil' => 'kan ikke åpne lagringsfil']);
        exit;
    }
    flock($fp, LOCK_EX);
    rewind($fp);
    $data = les_data($fp);
    $data[$slug]['enheter'][$enhet] = ['ferdig' => $ferdig, 'tommel' => $tommel];
    rewind($fp);
    ftruncate($fp, 0);
    fwrite($fp, json_encode($data, JSON_UNESCAPED_UNICODE));
    fflush($fp);
    flock($fp, LOCK_UN);
    fclose($fp);

    $tall = tell_opp($data);
    echo json_encode($tall[$slug] ?? ['ferdig' => 0, 'opp' => 0, 'ned' => 0], JSON_UNESCAPED_UNICODE);
    exit;
}

http_response_code(405);
echo json_encode(['feil' => 'kun GET og POST støttes']);
