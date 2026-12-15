// Reading the data files in the browser: decrypting a published file,
// unpacking a gzip-compressed observation, and judging how fresh the data is.
// scripts/encrypt_data.py writes the encrypted files; docs/architecture.md
// describes their format.
(function () {
  "use strict";
  const bytes = text => Uint8Array.from(atob(text), c => c.charCodeAt(0));
  // Bytes -> JSON. History observations stay gzip-compressed inside the encryption.
  async function decode(data, compression) {
    if (compression) {
      if (compression !== "gzip" || !globalThis.DecompressionStream) throw new Error("This history requires a browser with gzip decompression support.");
      data = await new Response(new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
    }
    return JSON.parse(new TextDecoder().decode(data));
  }
  // payload: { salt, iv, iterations, ct, [compression] }, all base64. Throws when the key is wrong.
  async function decrypt(cryptoKey, payload) {
    const data = await crypto.subtle.decrypt({ name: "AES-GCM", iv: bytes(payload.iv) }, cryptoKey, bytes(payload.ct));
    return decode(data, payload.compression);
  }
  // A warning to show next to the comparison, or "" when the data is current.
  // latest: the newest history entry; status: refresh-status.json.
  function freshness(latest, status) {
    if (status.sample) return ""; // sample data is as old as the day it was generated
    if (!status.success) return "The latest refresh failed. Showing the last successful observation; no snapshot was created for the failed attempt.";
    if (Date.now() - new Date(latest.generated_at).getTime() > 30 * 60 * 60 * 1000)
      return "Data is overdue: the last successful observation is more than 30 hours old. Collection time is not scan time.";
    return "";
  }
  window.ProgressClient = { decrypt, decode, freshness };
})();
