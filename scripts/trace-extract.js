#!/usr/bin/env node
/**
 * Skidora / Habitat Open Trace Extractor
 * 
 * Extracts failing HTTP requests from:
 * 1. Habitat Browser Recorder JSON exports
 * 2. W3C Standard .HAR files (Chrome/Firefox DevTools)
 * 3. Skidora trace JSON logs or STDIN
 * 
 * Outputs:
 * - Failing endpoint & status code
 * - Executable cURL reproduction command
 * - Suggested router/handler file targets for Pass A
 */

const fs = require('fs');

const SENSITIVE_HEADERS = new Set([
  'authorization',
  'proxy-authorization',
  'cookie',
  'set-cookie',
  'x-api-key',
  'x-auth-token',
  'x-csrf-token',
]);

const SENSITIVE_QUERY_KEYS = new Set([
  'token',
  'access_token',
  'auth',
  'api_key',
  'apikey',
  'key',
  'secret',
  'password',
  'signature',
  'sig',
]);

function shellQuote(value) {
  return `'${String(value).replace(/'/g, "'\\''")}'`;
}

function redactUrl(rawUrl, redactSecrets) {
  if (!redactSecrets || !rawUrl) return String(rawUrl || '');
  const str = String(rawUrl);
  try {
    const isAbsolute = /^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(str);
    const parsed = new URL(str, isAbsolute ? undefined : 'http://skidora.invalid');
    for (const [k] of parsed.searchParams) {
      if (SENSITIVE_QUERY_KEYS.has(k.toLowerCase())) {
        parsed.searchParams.set(k, 'REDACTED');
      }
    }
    return isAbsolute ? parsed.toString() : `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return str;
  }
}

function normalizeHeaders(headers) {
  if (Array.isArray(headers)) {
    return headers
      .filter((h) => h && (h.name || h.key) && h.value !== undefined)
      .map((h) => [String(h.name || h.key), String(h.value)]);
  }
  if (headers && typeof headers === 'object') {
    return Object.entries(headers).map(([k, v]) => [String(k), String(v)]);
  }
  return [];
}

function toCurl(entry, options = {}) {
  const redactSecrets = options.redactSecrets !== false;
  const rawMethod = String(entry.method || entry.request?.method || 'GET').toUpperCase();
  const method = /^[A-Z]+$/.test(rawMethod) ? rawMethod : 'GET';
  const url = redactUrl(entry.url || entry.request?.url || '', redactSecrets);
  let cmd = `curl -v -X ${shellQuote(method)} ${shellQuote(url)}`;

  for (const [name, val] of normalizeHeaders(entry.headers || entry.request?.headers)) {
    const lower = name.toLowerCase();
    if (['host', 'content-length', 'connection'].includes(lower)) continue;
    const safeVal = redactSecrets && SENSITIVE_HEADERS.has(lower) ? '[REDACTED]' : val;
    cmd += ` \\\n  -H ${shellQuote(`${name}: ${safeVal}`)}`;
  }

  const body = entry.body || entry.request?.postData?.text || null;
  if (body && method !== 'GET' && method !== 'HEAD') {
    const safeBody = typeof body === 'string' ? body : JSON.stringify(body);
    cmd += ` \\\n  --data ${shellQuote(safeBody)}`;
  }

  return cmd;
}

function parseData(raw) {
  try {
    return JSON.parse(raw);
  } catch (err) {
    console.error('Error: Input is not valid JSON. Provide a .har file or Habitat JSON report.');
    process.exit(1);
  }
}

function extractFailures(data, options = {}) {
  const failures = [];
  const redactSecrets = options.redactSecrets !== false;

  // HAR format: data.log.entries
  if (data.log && Array.isArray(data.log.entries)) {
    for (const entry of data.log.entries) {
      const status = entry.response?.status || 0;
      if (status >= 400 || status === 0) {
        failures.push({
          method: entry.request?.method || 'GET',
          url: redactUrl(entry.request?.url || '', redactSecrets),
          status,
          statusText: entry.response?.statusText || (status === 0 ? 'Network/CORS Failed' : ''),
          time: entry.time ? `${Math.round(entry.time)}ms` : '—',
          curl: toCurl(entry, { redactSecrets }),
          errorResponse: entry.response?.content?.text || '—'
        });
      }
    }
  }
  // Habitat / Skidora Trace format: Array of trace objects
  else if (Array.isArray(data)) {
    for (const item of data) {
      if (item.status >= 400 || item.error || item.status === 0) {
        failures.push({
          method: item.method || 'GET',
          url: redactUrl(item.url || '', redactSecrets),
          status: item.status || 0,
          statusText: item.error || item.statusText || 'Error',
          time: item.durationMs ? `${item.durationMs}ms` : '—',
          curl: (!redactSecrets && item.curl) ? item.curl : toCurl(item, { redactSecrets }),
          errorResponse: item.responseBody || '—'
        });
      }
    }
  }

  return failures;
}

function suggestRouterFile(urlStr) {
  try {
    const url = new URL(urlStr);
    const parts = url.pathname.split('/').filter(Boolean);
    if (parts.length === 0) return 'router entry';
    const last = parts[parts.length - 1];
    return `app/api/${parts.join('/')}/route.ts or routes/${last}.ts or router.ex`;
  } catch {
    return 'router handler';
  }
}

function main() {
  const args = process.argv.slice(2);
  const unsafeRaw = args.includes('--unsafe-raw-headers');
  const fileArg = args.find((a) => a !== '--unsafe-raw-headers');

  if (fileArg && fileArg !== '-') {
    if (!fs.existsSync(fileArg)) {
      console.error(`Error: File not found: ${fileArg}`);
      process.exit(1);
    }
    const content = fs.readFileSync(fileArg, 'utf8');
    runExtraction(content, { redactSecrets: !unsafeRaw });
  } else {
    // Read from STDIN
    let input = '';
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', chunk => { input += chunk; });
    process.stdin.on('end', () => { runExtraction(input, { redactSecrets: !unsafeRaw }); });
  }
}

function runExtraction(content, options = {}) {
  const data = parseData(content);
  const failures = extractFailures(data, options);

  if (failures.length === 0) {
    console.log('✅ No failed network requests (HTTP >= 400) detected.');
    return;
  }

  console.log(`🚨 Found ${failures.length} failing network request(s):\n`);
  failures.forEach((f, idx) => {
    console.log(`[Failure #${idx + 1}] ${f.method} ${f.url}`);
    console.log(`- Status: ${f.status} ${f.statusText} (${f.time})`);
    console.log(`- Pass A Target: Look for route handler in ${suggestRouterFile(f.url)}`);
    console.log(`- Pass B Reproduction cURL:\n${f.curl}\n`);
  });
}

if (require.main === module) {
  main();
} else {
  module.exports = { toCurl, extractFailures, redactUrl, shellQuote };
}
