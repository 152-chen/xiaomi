const http = require('http');
const https = require('https');
const { URL } = require('url');

const PORT = process.env.PORT ? parseInt(process.env.PORT, 10) : 3000;
const DEEPSEEK_API_KEY = process.env.DEEPSEEK_API_KEY;
const DEEPSEEK_API_URL = process.env.DEEPSEEK_API_URL; // e.g. https://api.deepseek.ai/v1/chat/completions

function sendJson(res, status, obj) {
  res.writeHead(status, { 'Content-Type': 'application/json' });
  res.end(JSON.stringify(obj));
}

const server = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/health') {
    sendJson(res, 200, { ok: true, proxyReady: !!DEEPSEEK_API_KEY && !!DEEPSEEK_API_URL });
    return;
  }

  // Proxy OpenAI-like paths under /v1 to Deepseek
  if (req.method === 'POST' && req.url.startsWith('/v1')) {
    if (!DEEPSEEK_API_KEY || !DEEPSEEK_API_URL) {
      sendJson(res, 500, { error: 'DEEPSEEK_API_KEY or DEEPSEEK_API_URL not configured' });
      return;
    }

    let chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      const body = Buffer.concat(chunks).toString();
      try {
        const target = new URL(DEEPSEEK_API_URL);
        const options = {
          hostname: target.hostname,
          port: target.port || (target.protocol === 'https:' ? 443 : 80),
          path: target.pathname + (target.search || ''),
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${DEEPSEEK_API_KEY}`,
            'User-Agent': 'deepseek-proxy/0.1'
          }
        };

        const proxyReq = (target.protocol === 'https:' ? https : http).request(options, (proxyRes) => {
          // If upstream returns error status, capture body for debugging
          if (proxyRes.statusCode >= 400) {
            let respChunks = [];
            proxyRes.on('data', (d) => respChunks.push(d));
            proxyRes.on('end', () => {
              const respBody = Buffer.concat(respChunks).toString();
              console.error('Deepseek upstream error', proxyRes.statusCode, respBody);
              // forward upstream status and body
              try {
                res.writeHead(proxyRes.statusCode, proxyRes.headers);
                res.end(respBody);
              }
              catch (e) {
                sendJson(res, 502, { error: 'proxy_upstream_error', message: e.message });
              }
            });
            return;
          }

          res.writeHead(proxyRes.statusCode, proxyRes.headers);
          proxyRes.pipe(res);
        });

        proxyReq.on('error', (err) => {
          console.error('proxy request error', err && err.message);
          sendJson(res, 502, { error: 'proxy_error', message: err.message });
        });

        proxyReq.write(body);
        proxyReq.end();
      } catch (err) {
        sendJson(res, 500, { error: 'proxy_error', message: err.message });
      }
    });

    return;
  }

  sendJson(res, 404, { error: 'not_found' });
});

server.listen(PORT, () => {
  console.log(`deepseek-proxy listening on http://localhost:${PORT}`);
  console.log(`DEEPSEEK_API_URL ${DEEPSEEK_API_URL ? '(set)' : '(NOT SET)'} | DEEPSEEK_API_KEY ${DEEPSEEK_API_KEY ? '(set)' : '(NOT SET)'}`);
});
