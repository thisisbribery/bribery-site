// LubadhBribe firmware builder: adds Bribery's files to your own copy of Instruo's Lubadh 2.1 firmware, in the browser.
// Copyright 2026 Bribery (https://thisisbribery.com). Licence: https://thisisbribery.com/lubadhbribe/LICENSE.txt
// Mirrors build_public.py step for step; every result is checked against a known sha256.
(function (root) {
  "use strict";
  var enc = new TextEncoder(), dec = new TextDecoder();
  function str(u8) { var n = u8.indexOf(0); return dec.decode(n < 0 ? u8 : u8.subarray(0, n)); }
  function octal(u8) { return parseInt(str(u8).trim() || "0", 8); }
  function unb64(s) { var b = atob(s), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
  function oct(n, w) { return ("000000000000" + n.toString(8)).slice(-w); }
  function entries(d) {
    var out = [], at = 0;
    while (at + 512 <= d.length && d.subarray(at, at + 512).some(function (x) { return x; })) {
      var h = d.subarray(at, at + 512), size = octal(h.subarray(124, 136));
      out.push({ name: str(h.subarray(0, 100)), head: h, body: d.subarray(at + 512, at + 512 + size) });
      at += 512 + Math.ceil(size / 512) * 512;
    }
    return out;
  }
  function header(src, size, name, mtime) {
    var h = new Uint8Array(src), sum = 0;
    if (name) { h.fill(0, 0, 100); h.set(enc.encode(name), 0); }
    h.set(enc.encode(oct(size, 11) + "\0"), 124);
    if (mtime != null) h.set(enc.encode(oct(mtime, 11) + "\0"), 136);
    h.fill(32, 148, 156);
    for (var i = 0; i < 512; i++) sum += h[i];
    h.set(enc.encode(oct(sum, 6) + "\0 "), 148);
    return h;
  }
  function build(D, stock, picks) {
    var add = D.files.concat(D.modes.filter(function (m) { return picks[m.key]; })), parts = [], len = 0, seen = 0;
    function put(h, b) { parts.push([len, h], [len + 512, b]); len += 512 + Math.ceil(b.length / 512) * 512; }
    entries(stock).forEach(function (e) {
      var h = e.head, body = e.body;
      if (e.name === "scripts/launcher") {
        var t = dec.decode(body).replace(/\n+$/, "");
        if (t.split(D.anchor).length !== 2 || t.slice(-D.anchor.length) !== D.anchor) throw new Error("launcher not as expected");
        body = enc.encode(t.slice(0, -D.anchor.length) + D.launcher);
        h = header(h, body.length);
      }
      put(h, body);
      add.forEach(function (a) {
        if (a.after !== e.name) return;
        var b = unb64(a.b64);
        put(header(h, b.length, a.name, D.mtime), b); seen++;
      });
    });
    if (seen !== add.length) throw new Error("archive layout not as expected");
    var out = new Uint8Array(Math.ceil((len + 1024) / 10240) * 10240);
    parts.forEach(function (p) { out.set(p[1], p[0]); });
    return out;
  }
  function key(D, picks) { return D.modes.map(function (m) { return picks[m.key] ? "1" : "0"; }).join(""); }
  root.LubadhBribe = { build: build, key: key, unb64: unb64 };
})(typeof window === "undefined" ? globalThis : window);
