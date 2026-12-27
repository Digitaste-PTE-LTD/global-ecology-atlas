<?php
// Passes one round of the page's chat to DeepSeek or Claude and streams the answer back. The key never reaches the browser.
// Both speak the Messages API; which one is used follows from the key: sk-ant- is Claude, any other sk- is DeepSeek.
// Settings live beside this file in ask-config.php, which shows nothing when opened from the web. Without a key the page shows no chat.
declare(strict_types=1);
header('X-Robots-Tag: noindex'); header('Cache-Control: no-store, no-transform'); header('X-Content-Type-Options: nosniff');
$up = __DIR__; $cfg = is_file("$up/ask-config.php") ? (array) @include "$up/ask-config.php" : [];
$key = trim((string) ($cfg['key'] ?? '')); $ready = (bool) preg_match('/^sk-[\w-]{16,}$/', $key) && function_exists('curl_init'); $claude = strncmp($key, 'sk-ant-', 7) === 0;
$by = $claude ? ['name' => 'Claude', 'endpoint' => 'https://api.anthropic.com/v1/messages', 'model' => 'claude-sonnet-5-6', 'usd' => ['in' => 2, 'write' => 2.5, 'read' => 0.1, 'out' => 10]]
  : ['name' => 'DeepSeek', 'endpoint' => 'https://api.deepseek.com/anthropic/v1/messages', 'model' => 'deepseek-flash', 'usd' => ['in' => 0.3, 'write' => 0.3, 'read' => 0.006, 'out' => 1.2]]; // peak prices
function stop(int $code, string $why): never { http_response_code($code); header('Content-Type: application/json'); echo json_encode(['error' => $why]); exit; }
if ($_SERVER['REQUEST_METHOD'] === 'GET') { header('Content-Type: application/json'); echo json_encode($ready ? ['ready' => true, 'by' => $by['name']] : ['ready' => false]); exit; }
if ($_SERVER['REQUEST_METHOD'] !== 'POST') stop(405, 'method');
if (!$ready) stop(503, 'off');
$host = strtolower((string) ($_SERVER['HTTP_HOST'] ?? '')); $origin = parse_url((string) ($_SERVER['HTTP_ORIGIN'] ?? ''));
if (strtolower(($origin['host'] ?? '') . (isset($origin['port']) ? ':' . $origin['port'] : '')) !== $host) stop(403, 'origin');

// ---- the request: only the turns come from the page; model, rules and lookups are fixed here ----
$raw = (string) file_get_contents('php://input', false, null, 0, 300001); if (strlen($raw) > 300000) stop(413, 'too_large');
$in = json_decode($raw); if (!$in || !isset($in->messages) || !is_array($in->messages) || !$in->messages || count($in->messages) > 40) stop(400, 'bad_request');
$ok = ['text' => 1, 'tool_use' => 1, 'tool_result' => 1, 'thinking' => 1, 'redacted_thinking' => 1]; $msgs = [];
foreach ($in->messages as $m) {
  if (!is_object($m) || !in_array($m->role ?? '', ['user', 'assistant'], true)) stop(400, 'bad_request'); $c = $m->content ?? '';
  if (is_string($c)) { if (trim($c) === '') continue; $c = [(object) ['type' => 'text', 'text' => $c]]; }
  if (!is_array($c)) stop(400, 'bad_request');
  foreach ($c as $b) if (!is_object($b) || !isset($b->type) || !is_string($b->type) || !isset($ok[$b->type]) || isset($b->cache_control)) stop(400, 'bad_request');
  $msgs[] = (object) ['role' => $m->role, 'content' => $c];
}
if (!$msgs || $msgs[0]->role !== 'user' || end($msgs)->role !== 'user') stop(400, 'bad_request');
$chat = json_decode((string) file_get_contents(__DIR__ . '/chat.json')); if (!$chat) stop(500, 'setup');

// ---- limits: rounds per visitor and hour, spending per day ----
$dir = "$up/ask-data"; if (!is_dir($dir) && !@mkdir($dir, 0700)) stop(500, 'setup'); $day = gmdate('Y-m-d');
const HEAD = "<?php exit; ?>\n"; // the books are php files that stop at once, so nobody can read them from the web
function book(string $file, callable $f) { $h = fopen($file, 'c+'); if (!$h) stop(500, 'setup'); flock($h, LOCK_EX); $d = json_decode(substr((string) stream_get_contents($h), strlen(HEAD)), true) ?: []; $r = $f($d); ftruncate($h, 0); rewind($h); fwrite($h, HEAD . json_encode($d)); fflush($h); flock($h, LOCK_UN); fclose($h); return $r; }
$cap = (float) ($cfg['daily_usd'] ?? 5); $perHour = (int) ($cfg['per_visitor_hour'] ?? 60); $who = substr(hash('sha256', $day . $key . ($_SERVER['REMOTE_ADDR'] ?? '')), 0, 16); $slot = gmdate('H');
$no = book("$dir/$day.php", function (&$d) use ($cap, $perHour, $who, $slot) {
  if (($d['usd'] ?? 0) + ($d['open'] ?? 0) * 0.03 >= $cap) return 'budget'; $k = "$slot-$who"; if (($d['n'][$k] ?? 0) >= $perHour) return 'rate_limited';
  $d['n'][$k] = ($d['n'][$k] ?? 0) + 1; $d['open'] = ($d['open'] ?? 0) + 1; $d['rounds'] = ($d['rounds'] ?? 0) + 1; return '';
});
if ($no) stop(429, $no);

// ---- the call ----
$last = end($msgs); $lb = end($last->content); $lb->cache_control = (object) ['type' => 'ephemeral'];
$body = ['model' => ($cfg['model'] ?? '') ?: $by['model'], 'max_tokens' => 6000, 'stream' => true, 'system' => [['type' => 'text', 'text' => $chat->rules, 'cache_control' => ['type' => 'ephemeral']]], 'tools' => $chat->tools, 'messages' => $msgs];
if (!$claude) $body['output_config'] = ['effort' => $cfg['effort'] ?? 'low']; // a lookup needs little thinking, and answers start sooner
if (!empty($in->final)) $body['tool_choice'] = ['type' => 'none'];
@ini_set('zlib.output_compression', '0'); @ini_set('output_buffering', '0'); if (function_exists('apache_setenv')) @apache_setenv('no-gzip', '1'); while (ob_get_level()) ob_end_clean();
ignore_user_abort(true); @set_time_limit(300);
$use = ['in' => 0, 'write' => 0, 'read' => 0, 'out' => 0]; $tail = ''; $sent = false; $status = 0; $err = ''; $chars = 0;
$ch = curl_init($cfg['endpoint'] ?? $by['endpoint']);
curl_setopt_array($ch, [CURLOPT_POST => true, CURLOPT_POSTFIELDS => json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES), CURLOPT_HTTPHEADER => ['content-type: application/json', 'anthropic-version: 2023-06-01', 'x-api-key: ' . $key], CURLOPT_CONNECTTIMEOUT => 15, CURLOPT_TIMEOUT => 280,
  CURLOPT_WRITEFUNCTION => function ($c, $s) use (&$use, &$tail, &$sent, &$status, &$err, &$chars) {
    $status = curl_getinfo($c, CURLINFO_HTTP_CODE); if ($status !== 200) { $err .= $s; return strlen($s); }
    if (!$sent) { header('Content-Type: text/event-stream; charset=utf-8'); header('X-Accel-Buffering: no'); $sent = true; }
    echo $s; flush(); $chars += strlen($s); $tail .= $s;
    while (($p = strpos($tail, "\n")) !== false) { $l = substr($tail, 0, $p); $tail = substr($tail, $p + 1); if (strncmp($l, 'data:', 5) || strpos($l, '"usage"') === false) continue; $d = json_decode(substr($l, 5), true); $u = $d['message']['usage'] ?? $d['usage'] ?? null; if (!$u) continue;
      foreach (['in' => 'input_tokens', 'write' => 'cache_creation_input_tokens', 'read' => 'cache_read_input_tokens', 'out' => 'output_tokens'] as $a => $b) if (isset($u[$b])) $use[$a] = max($use[$a], (int) $u[$b]); }
    return connection_aborted() ? 0 : strlen($s);
  }]);
for ($try = 0; ; $try++) { // a dropped connection or a busy service is tried again, as long as nothing has reached the page
  $err = ''; $status = 0; $t0 = microtime(true); curl_exec($ch); $bad = curl_errno($ch); if (!$status) $status = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
  if ($sent || connection_aborted() || $try >= 2 || !($status >= 500 || (!$status && $bad && microtime(true) - $t0 < 40))) break;
  usleep(400000 * ($try + 1));
}
curl_close($ch);
$rate = $by['usd']; if ($bad && $sent) $use['out'] = max($use['out'], intdiv($chars, 40)); $usd = 0; foreach ($use as $k => $n) $usd += $n * $rate[$k] / 1e6;
book("$dir/$day.php", function (&$d) use ($usd) { $d['open'] = max(0, ($d['open'] ?? 1) - 1); $d['usd'] = round(($d['usd'] ?? 0) + $usd, 5); });
if (!$sent) { if (!is_file("$dir/errors.php")) @file_put_contents("$dir/errors.php", HEAD); @file_put_contents("$dir/errors.php", gmdate('c') . " $status $bad try$try " . substr(preg_replace('/\s+/', ' ', $err), 0, 300) . "\n", FILE_APPEND); stop($status === 429 || $status === 529 ? 429 : 502, $status === 429 || $status === 529 ? 'rate_limited' : ($status === 413 ? 'too_large' : 'upstream_error')); }
