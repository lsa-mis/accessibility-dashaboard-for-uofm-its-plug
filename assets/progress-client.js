// Reading the data files in the browser, for both pages: the password
// screen, decrypting a published file, unpacking a gzip-compressed
// observation, and judging how fresh the data is. scripts/encrypt_data.py
// writes the encrypted files; docs/architecture.md describes their format.
//
// GitHub Pages publishes only encrypted copies (data/<name>.enc.json). On
// this computer (localhost, 127.0.0.1 or [::1]) with no encrypted copies,
// the plain files in data/ are read and the password screen is skipped. On
// any other host the pages never read plain data.
//
// The password is kept for the browser session under a name made from
// "slug" in the settings, so a reload, or a move to the other page, does
// not ask again. Closing the tab forgets it. config.js must be loaded first.
(function () {
  "use strict";
  const LOCAL_HOSTS = ["localhost", "127.0.0.1", "[::1]"];
  let dataKey = null, encrypted = true;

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

  // ---------------------------------------------------------------- password
  const passwordKey = () => `${DashboardConfig.get().slug || "dashboard"}-dashboard-password`;
  function storePassword(password) { try { sessionStorage.setItem(passwordKey(), password); } catch (_) { /* storage may be off */ } }
  function storedPassword() { try { return sessionStorage.getItem(passwordKey()); } catch (_) { return null; } }

  async function fetchEncrypted(name) {
    const response = await fetch(`data/${name}.enc.json`, { cache: "no-cache" });
    if (!response.ok) {
      const error = new Error(`HTTP ${response.status}`);
      error.status = response.status;
      throw error;
    }
    return response.json();
  }
  async function deriveKey(password, payload) {
    const base = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
    return crypto.subtle.deriveKey(
      { name: "PBKDF2", hash: "SHA-256", salt: bytes(payload.salt), iterations: payload.iterations },
      base, { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
  }
  // Keeps the key only if it opens the file.
  async function tryUnlock(password, payload) {
    try {
      const key = await deriveKey(password, payload);
      await decrypt(key, payload);
      dataKey = key;
      return true;
    } catch (_) {
      return false;
    }
  }

  // One data file by name: "sites", "rules", "refresh-status", "history/index"
  // or "history/<observation>", without the extension. The one way the pages
  // read data: it hides the difference between the encrypted files of the
  // published pages and the plain files of a local copy.
  async function load(name) {
    if (!/^(?:history\/)?[A-Za-z0-9_-]+$/.test(name)) throw new Error("Invalid data resource");
    if (!encrypted) {
      const compressed = name.startsWith("history/") && name !== "history/index";
      const response = await fetch(`data/${name}${compressed ? ".json.gz" : ".json"}`, { cache: "no-cache" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return decode(await response.arrayBuffer(), compressed ? "gzip" : "");
    }
    if (!dataKey) throw new Error("The dashboard is still locked");
    return decrypt(dataKey, await fetchEncrypted(name));
  }

  // The password screen: #gate-form with #gate-password and #gate-error.
  // Unlocks the page and calls onUnlock() once the data can be read: at once
  // with a password kept from earlier in the session, or on a local copy.
  async function gate(onUnlock) {
    const form = document.getElementById("gate-form"), input = document.getElementById("gate-password");
    const error = document.getElementById("gate-error"), button = form.querySelector("button");
    const unlock = () => { document.body.classList.remove("locked"); onUnlock(); };
    let payload;
    try {
      payload = await fetchEncrypted("sites");
    } catch (failure) {
      if (failure.status === 404 && LOCAL_HOSTS.includes(location.hostname)) {
        encrypted = false;
        unlock();
      } else {
        error.textContent = `Unable to load encrypted dashboard: ${failure.message}`;
      }
      return;
    }
    const saved = storedPassword();
    if (saved && await tryUnlock(saved, payload)) { unlock(); return; }
    input.focus();
    form.addEventListener("submit", async event => {
      event.preventDefault();
      error.textContent = "";
      if (!input.value) { error.textContent = "Enter the password."; input.focus(); return; }
      button.disabled = true;
      button.textContent = "Unlocking…";
      const ok = await tryUnlock(input.value, payload);
      button.disabled = false;
      button.textContent = "Unlock";
      if (ok) { storePassword(input.value); unlock(); }
      else { error.textContent = "Incorrect password. Try again."; input.select(); }
    });
  }

  // A warning to show next to a comparison, or "" when the data is current.
  // latest: the newest history entry; status: refresh-status.json.
  function freshness(latest, status) {
    if (status.sample) return ""; // sample data is as old as the day it was generated
    if (!status.success) return "The latest refresh failed. Showing the last successful observation; no snapshot was created for the failed attempt.";
    if (Date.now() - new Date(latest.generated_at).getTime() > 30 * 60 * 60 * 1000)
      return "Data is overdue: the last successful observation is more than 30 hours old. Collection time is not scan time.";
    return "";
  }

  window.ProgressClient = { gate, load, decrypt, decode, freshness };
})();
