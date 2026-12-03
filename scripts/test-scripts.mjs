import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import test from 'node:test';

const require = createRequire(import.meta.url);
const { toCurl, extractFailures, redactUrl, shellQuote } = require('./trace-extract.js');
const interceptor = require('./trace-interceptor.js');

test('trace-extract redacts sensitive headers and query params by default', () => {
  const har = {
    log: {
      entries: [
        {
          request: {
            method: 'POST',
            url: 'https://api.example.com/v1/orders?token=secret_tok&page=2',
            headers: [
              { name: 'Authorization', value: 'Bearer super_secret' },
              { name: 'Cookie', value: 'sid=abc123' },
              { name: 'Content-Type', value: 'application/json' },
            ],
            postData: { text: '{"amount":10}' },
          },
          response: { status: 500, statusText: 'Internal Server Error' },
        },
      ],
    },
  };

  const failures = extractFailures(har);
  assert.equal(failures.length, 1);
  assert.equal(failures[0].url, 'https://api.example.com/v1/orders?token=REDACTED&page=2');
  assert.match(failures[0].curl, /Authorization: \[REDACTED\]/);
  assert.match(failures[0].curl, /Cookie: \[REDACTED\]/);
  assert.doesNotMatch(failures[0].curl, /super_secret|abc123|secret_tok/);
  assert.match(failures[0].curl, /Content-Type: application\/json/);
});

test('trace-extract redacts relative URLs and escapes shell injection cleanly', () => {
  assert.equal(redactUrl('/api/me?api_key=xyz&ok=1', true), '/api/me?api_key=REDACTED&ok=1');

  const evilCurl = toCurl({
    method: 'POST; rm -rf /',
    url: "https://evil.test/$(whoami)'`id`",
    headers: { 'X-Custom': '$(cat /etc/passwd)' },
  });

  assert.match(evilCurl, /-X 'GET'/);
  assert.equal(shellQuote("a'b"), "'a'\\''b'");
  assert.ok(evilCurl.includes("'https://evil.test/$(whoami)'\\''%60id%60'"));
  assert.ok(evilCurl.includes("-H 'X-Custom: $(cat /etc/passwd)'"));

  const malformedCurl = toCurl({ url: "http://[bad url]'$(id)" });
  assert.ok(malformedCurl.includes("'http://[bad url]'\\''$(id)'"));
});

test('trace-extract allows raw headers only when explicitly requested', () => {
  const curl = toCurl(
    {
      method: 'GET',
      url: 'https://api.example.com?token=raw_tok',
      headers: { Authorization: 'Bearer raw_secret' },
    },
    { redactSecrets: false },
  );
  assert.match(curl, /Bearer raw_secret/);
  assert.match(curl, /token=raw_tok/);
});

test('trace-interceptor sanitizes headers and query secrets', () => {
  const clean = interceptor.sanitizeHeaders({
    Authorization: 'Bearer top_secret',
    'x-api-key': 'k_123',
    Accept: 'application/json',
    Host: 'example.com',
  });
  assert.deepEqual(clean, {
    Authorization: '[REDACTED]',
    'x-api-key': '[REDACTED]',
    Accept: 'application/json',
  });
  assert.equal(
    interceptor.redactUrl('https://app.test/cb?access_token=abc&state=1'),
    'https://app.test/cb?access_token=REDACTED&state=1',
  );
});
