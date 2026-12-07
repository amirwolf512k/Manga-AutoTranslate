function missingRequiredCookies(names) {
  const required = ["SID", "HSID", "SSID", "SAPISID"];
  return required.filter((name) => !names.includes(name));
}

function formatCookieHeader(cookies) {
  return cookies.map((c) => c.name + "=" + c.value).join("; ");
}

function toBase64(text) {
  const bytes = new TextEncoder().encode(text);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}

function toNetscapeText(cookies) {
  const lines = ["# Netscape HTTP Cookie File", "# https://curl.se/docs/http-cookies.html", ""];
  for (const c of cookies) {
    const domain = c.hostOnly ? c.domain : "." + c.domain.replace(/^\./, "");
    const includeSubdomains = c.hostOnly ? "FALSE" : "TRUE";
    const secure = c.secure ? "TRUE" : "FALSE";
    const expiry = Math.floor(c.expirationDate || 0);
    lines.push(domain + "\t" + includeSubdomains + "\t" + (c.path || "/") + "\t" + secure + "\t" + expiry + "\t" + c.name + "\t" + c.value);
  }
  return lines.join("\n") + "\n";
}

if (typeof chrome !== "undefined" && chrome.cookies) {
  const AI_STUDIO_URL = "https://aistudio.google.com/";

  const $ = (id) => document.getElementById(id);
  let currentCookies = [];

  function setStatus(kind, title, detail) {
    $("statusDot").className = "dot " + kind;
    $("statusTitle").textContent = title;
    $("statusDetail").textContent = detail || "";
  }

  function toast(message, isError) {
    const el = $("toast");
    el.textContent = message;
    el.className = isError ? "err" : "";
    setTimeout(() => el.classList.add("hidden"), 3000);
  }

  function refresh() {
    chrome.cookies.getAll({ url: AI_STUDIO_URL }, (cookies) => {
      currentCookies = cookies || [];
      const names = currentCookies.map((c) => c.name);
      const missing = missingRequiredCookies(names);

      if (currentCookies.length === 0) {
        setStatus("bad", "کوکی‌ای پیدا نشد", "اول وارد aistudio.google.com شوید، بعد این پنجره را دوباره باز کنید.");
      } else if (missing.length > 0) {
        setStatus("bad", "لاگین کامل نیست", "این کوکی‌ها موجود نیستند: " + missing.join(", "));
      } else {
        setStatus("ok", "لاگین شناسایی شد", currentCookies.length + " کوکی آماده است — همه دکمه‌ها فعال‌اند.");
      }

      $("cookieList").classList.toggle("hidden", currentCookies.length === 0);
      $("cookieCount").textContent = String(currentCookies.length);
      $("requiredOk").textContent = missing.length === 0 ? "همه موجود" : missing.length + " مورد کم دارد";
      $("missingHint").textContent = missing.length ? "کوکی‌های ناقص: " + missing.join(", ") : "";

      const ready = currentCookies.length > 0 && missing.length === 0;
      $("btnB64").disabled = !ready;
      $("btnCopy").disabled = currentCookies.length === 0;
      $("btnDownload").disabled = currentCookies.length === 0;
    });
  }

  function copyText(text, okMessage) {
    navigator.clipboard.writeText(text).then(
      () => toast(okMessage),
      () => toast("کپی ناموفق بود", true)
    );
  }

  $("btnB64").addEventListener("click", () => {
    const header = formatCookieHeader(currentCookies);
    copyText(toBase64(header), "base64 کپی شد — در اپ داخل فیلد کوکی aistudio بچسبانید");
  });

  $("btnCopy").addEventListener("click", () => {
    copyText(formatCookieHeader(currentCookies), "هدر Cookie کپی شد");
  });

  $("btnDownload").addEventListener("click", () => {
    const blob = new Blob([toNetscapeText(currentCookies)], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    chrome.downloads.download(
      { url, filename: "cookies.txt", saveAs: true },
      (id) => {
        if (id === undefined) toast("دانلود ناموفق بود", true);
        setTimeout(() => URL.revokeObjectURL(url), 10000);
      }
    );
  });

  $("btnOpen").addEventListener("click", () => {
    chrome.tabs.create({ url: AI_STUDIO_URL });
  });

  refresh();
}
