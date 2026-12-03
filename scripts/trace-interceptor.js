/**
 * Skidora / Habitat Open Trace Interceptor
 * 
 * Lightweight client-side network & error sniffer inspired by Habitat Browser Recorder.
 * Intercepts fetch/XHR, maintains an in-memory ring buffer, and auto-generates
 * reproduction cURL commands for any API call returning HTTP status >= 400.
 * 
 * Usage:
 * - Browser: Paste into DevTools console or include in index.html / layout.tsx
 * - Node.js: require('./scripts/trace-interceptor.js')
 */

(function (global) {
  'use strict';

  if (global.__skidora_trace_installed) return;
  global.__skidora_trace_installed = true;

  const MAX_RING_BUFFER = 30;
  const traces = [];
  const SKIP_HEADERS = new Set([
    'host', 'content-length', 'connection', 'sec-ch-ua', 'sec-fetch-dest', 'sec-fetch-mode', 'sec-fetch-site'
  ]);
  const SENSITIVE_HEADERS = new Set([
    'authorization', 'proxy-authorization', 'cookie', 'set-cookie', 'x-api-key', 'x-auth-token', 'x-csrf-token'
  ]);
  const SENSITIVE_QUERY_KEYS = new Set([
    'token', 'access_token', 'auth', 'api_key', 'apikey', 'key', 'secret', 'password', 'signature', 'sig'
  ]);

  function shellQuote(value) {
    return `'${String(value).replace(/'/g, "'\\''")}'`;
  }

  function redactUrl(rawUrl) {
    const str = String(rawUrl || '');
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

  function sanitizeHeaders(headers) {
    const clean = {};
    for (const [key, val] of Object.entries(headers || {})) {
      const lower = key.toLowerCase();
      if (SKIP_HEADERS.has(lower)) continue;
      clean[key] = SENSITIVE_HEADERS.has(lower) ? '[REDACTED]' : String(val);
    }
    return clean;
  }

  function toCurl(req) {
    const rawMethod = String(req.method || 'GET').toUpperCase();
    const method = /^[A-Z]+$/.test(rawMethod) ? rawMethod : 'GET';
    const url = redactUrl(req.url);
    let cmd = `curl -v -X ${shellQuote(method)} ${shellQuote(url)}`;

    for (const [key, val] of Object.entries(sanitizeHeaders(req.headers))) {
      cmd += ` \\\n  -H ${shellQuote(`${key}: ${val}`)}`;
    }

    if (req.body && method !== 'GET' && method !== 'HEAD') {
      const bodyStr = typeof req.body === 'string' ? req.body : JSON.stringify(req.body);
      cmd += ` \\\n  --data ${shellQuote(bodyStr)}`;
    }

    return cmd;
  }

  function recordTrace(trace) {
    traces.push(trace);
    if (traces.length > MAX_RING_BUFFER) {
      traces.shift();
    }

    if (trace.status >= 400 || trace.error) {
      const statusLabel = trace.error ? `NETWORK ERROR (${trace.error})` : `HTTP ${trace.status}`;
      console.warn(
        `%c[Skidora / Habitat Trace] 🚨 ${statusLabel}: ${trace.method} ${trace.url}`,
        'background: #7928ca; color: #fff; padding: 2px 6px; font-weight: bold; border-radius: 3px;'
      );
      console.info(
        `%c📋 Reproduction cURL:\n${trace.curl}`,
        'color: #0070f3; font-family: monospace; font-size: 11px;'
      );
    }
  }

  // Intercept window.fetch / globalThis.fetch
  if (typeof global.fetch === 'function') {
    const originalFetch = global.fetch;
    global.fetch = async function (input, init = {}) {
      const startTime = Date.now();
      const isRequest = typeof Request !== 'undefined' && input instanceof Request;
      const method = String(init.method || (isRequest ? input.method : 'GET')).toUpperCase();
      const url = typeof input === 'string' ? input : (isRequest ? input.url : String(input));
      
      let headers = {};
      const rawHeaders = init.headers || (isRequest ? input.headers : null);
      if (rawHeaders) {
        if (typeof Headers !== 'undefined' && rawHeaders instanceof Headers) {
          rawHeaders.forEach((v, k) => { headers[k] = v; });
        } else if (Array.isArray(rawHeaders)) {
          rawHeaders.forEach(([k, v]) => { headers[k] = v; });
        } else {
          headers = { ...rawHeaders };
        }
      }

      let body = init.body || (isRequest ? input.body : null);
      const reqRecord = {
        id: `req_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
        timestamp: new Date().toISOString(),
        method,
        url: redactUrl(url),
        headers: sanitizeHeaders(headers),
        body
      };
      reqRecord.curl = toCurl(reqRecord);

      try {
        const response = await originalFetch.apply(this, arguments);
        const durationMs = Date.now() - startTime;
        
        recordTrace({
          ...reqRecord,
          status: response.status,
          statusText: response.statusText,
          durationMs,
          ok: response.ok
        });

        return response;
      } catch (err) {
        const durationMs = Date.now() - startTime;
        recordTrace({
          ...reqRecord,
          status: 0,
          statusText: 'Fetch Error',
          durationMs,
          error: err.message,
          ok: false
        });
        throw err;
      }
    };
  }

  // Intercept XMLHttpRequest in browser environments
  if (typeof global.XMLHttpRequest === 'function') {
    const XHR = global.XMLHttpRequest;
    const originalOpen = XHR.prototype.open;
    const originalSend = XHR.prototype.send;
    const originalSetRequestHeader = XHR.prototype.setRequestHeader;

    XHR.prototype.open = function (method, url) {
      this.__skidora_req = {
        id: `xhr_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
        timestamp: new Date().toISOString(),
        method: String(method || 'GET').toUpperCase(),
        url: redactUrl(url),
        headers: {},
        body: null
      };
      return originalOpen.apply(this, arguments);
    };

    XHR.prototype.setRequestHeader = function (header, value) {
      if (this.__skidora_req) {
        this.__skidora_req.headers[header] = value;
      }
      return originalSetRequestHeader.apply(this, arguments);
    };

    XHR.prototype.send = function (body) {
      if (this.__skidora_req) {
        this.__skidora_req.headers = sanitizeHeaders(this.__skidora_req.headers);
        this.__skidora_req.body = body;
        this.__skidora_req.curl = toCurl(this.__skidora_req);
        const reqData = this.__skidora_req;
        const startTime = Date.now();

        this.addEventListener('loadend', function () {
          recordTrace({
            ...reqData,
            status: this.status,
            statusText: this.statusText,
            durationMs: Date.now() - startTime,
            ok: this.status >= 200 && this.status < 300
          });
        });
      }
      return originalSend.apply(this, arguments);
    };
  }

  // Global API
  global.__skidora = {
    version: '1.0.0-habitat-trace',
    toCurl,
    redactUrl,
    sanitizeHeaders,
    getTraces: () => [...traces],
    getFailed: () => traces.filter(t => t.status >= 400 || t.error),
    clear: () => { traces.length = 0; },
    exportJson: () => {
      const payload = JSON.stringify(traces, null, 2);
      if (typeof document !== 'undefined') {
        const blob = new Blob([payload], { type: 'application/json' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `skidora-trace-${Date.now()}.json`;
        a.click();
      }
      return payload;
    }
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = global.__skidora;
  }

})(typeof window !== 'undefined' ? window : globalThis);
