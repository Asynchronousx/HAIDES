'use strict';
/**
 * A child of the shell's checks written in Node alone, for a system where the fake app does not run: a server on the
 * loopback that says its address as the backend says it (`ADDRESS <url>` with a one-time code), gives another at each
 * line `address`, and ends with code 0 when its input does. It asks nothing of the environment but what Node asks.
 */
const crypto = require('node:crypto');                                       // the codes
const http = require('node:http');                                           // the page's server

const codes = new Set();                                                     // given out and not used yet
const server = http.createServer((request, response) => {
  const known = codes.delete(request.url.slice(1));                          // once
  response.writeHead(known ? 302 : 404, known ? { location: '/' } : {}).end();  // to the page, or nowhere
});

/** Say a fresh address, on one line. */
function say() {
  const code = crypto.randomBytes(16).toString('hex');                       // never the same
  codes.add(code);                                                           // good for one visit
  process.stdout.write(`ADDRESS http://127.0.0.1:${server.address().port}/${code}\n`);  // to the window
}

server.listen(0, '127.0.0.1', say);                                          // served, then said
process.stdin.setEncoding('utf8').on('data', (text) => { if (text.includes('address\n')) say(); })  // the page was lost
  .on('end', () => { server.closeAllConnections(); server.close(() => process.exit(0)); });  // the window closed
