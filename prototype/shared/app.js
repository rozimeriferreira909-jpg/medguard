// 用药守护 · 全局工具与 API

// ========== API 配置 ==========
// 自动判断环境：在 susuyao.site / www.susuyao.site / *.vercel.app 走生产 API；
// 本地（127.0.0.1 / localhost / file:）走本地 8000。
const API_CONFIG = (() => {
  const host = (typeof location !== "undefined" ? location.hostname : "") || "";
  const isLocal = host === "" || host === "localhost" || host === "127.0.0.1" || host.endsWith(".local");
  return {
    backend_enabled: true,
    backend_url: isLocal ? "http://127.0.0.1:8000" : "https://api.susuyao.site",
  };
})();

// ========== 检测后端是否在线 ==========
let _backendOnline = null;
async function isBackendOnline() {
  if (_backendOnline !== null) return _backendOnline;
  if (!API_CONFIG.backend_enabled) { _backendOnline = false; return false; }
  try {
    const resp = await fetch(`${API_CONFIG.backend_url}/api/health`, {
      signal: AbortSignal.timeout(1500)
    });
    _backendOnline = resp.ok;
  } catch {
    _backendOnline = false;
  }
  return _backendOnline;
}

// ========== 冲突扫描主入口 ==========
// 强制走真后端 LLM。失败抛错让 UI 显示真实原因，绝不返回写死剧本。
async function checkDrugConflicts(drugs, patientInfo) {
  if (!Array.isArray(drugs) || drugs.length === 0) {
    throw new Error("药品清单为空");
  }
  if (!(await isBackendOnline())) {
    throw new Error("后端服务未启动 (127.0.0.1:8000)。请先运行 backend/server.py。");
  }
  const resp = await fetch(`${API_CONFIG.backend_url}/api/scan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ drugs, patient_info: patientInfo || null })
  });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try { const j = await resp.json(); if (j?.detail) detail = j.detail; } catch (_) {}
    throw new Error(detail);
  }
  return await resp.json();
}

// ========== 拍照识别（后端 OCR 代理）==========
// 同样不再使用写死剧本兜底，失败时抛真实错误。
async function recognizeDrugPhoto(file) {
  if (!(await isBackendOnline())) {
    throw new Error("后端服务未启动，无法识别。");
  }
  const fd = new FormData();
  fd.append("file", file);
  const resp = await fetch(`${API_CONFIG.backend_url}/api/ocr`, { method: "POST", body: fd });
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try { const j = await resp.json(); if (j?.detail) detail = j.detail; } catch (_) {}
    throw new Error(detail);
  }
  return await resp.json();
}

// ========== 手机号处理 ==========
function validatePhone(countryCode, phone) {
  const country = COUNTRIES.find(c => c.code === countryCode);
  if (!country) return { valid: false, error: "请选择国家" };
  const cleaned = phone.replace(/[\s\-()]/g, "");
  if (country.regex.test(cleaned)) {
    return {
      valid: true,
      formatted: country.format(cleaned),
      e164: country.dial + cleaned,
      country
    };
  }
  return { valid: false, error: "手机号格式不正确" };
}

function formatPhoneMasked(phone, countryCode = "CN") {
  const country = COUNTRIES.find(c => c.code === countryCode) || COUNTRIES[0];
  const cleaned = phone.replace(/[\s\-()+]/g, "").replace(/^86/, "").replace(/^1/, (m) => m);
  if (countryCode === "CN" && cleaned.length === 11) {
    return cleaned.substring(0, 3) + " **** " + cleaned.substring(7);
  }
  return phone;
}

// ========== 发短信（调起 sms:）==========
function sendSmsPreview(phoneE164, body) {
  const href = `sms:${phoneE164}?body=${encodeURIComponent(body)}`;
  // 判断是否手机端
  const isMobile = /iPhone|Android|Mobile/i.test(navigator.userAgent);
  if (isMobile) {
    window.location.href = href;
    return "mobile";
  } else {
    return "desktop"; // 调用方用 showSmsPreview 弹模态框
  }
}

// ========== Toast ==========
function toast(msg, duration = 2500) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.classList.add("show"), 10);
  setTimeout(() => {
    el.classList.remove("show");
    setTimeout(() => el.remove(), 300);
  }, duration);
}

// ========== 复制到剪贴板 ==========
async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (e) {
    // 降级
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    ta.remove();
    return true;
  }
}

// ========== 工具 ==========
function sleep(ms) {
  return new Promise(r => setTimeout(r, ms));
}

function severityMeta(severity) {
  // 数据 key 保留英文（与 LLM 输出对齐），label 用中文显示
  const map = {
    Severe: { color: "#991b1b", dot: "●", label: "严重", cls: "severity-severe", bar: "severity-bar-severe" },
    Major: { color: "#dc2626", dot: "●", label: "重要", cls: "severity-major", bar: "severity-bar-major" },
    Moderate: { color: "#f59e0b", dot: "●", label: "中等", cls: "severity-moderate", bar: "severity-bar-moderate" },
    Minor: { color: "#6b7280", dot: "●", label: "轻微", cls: "severity-minor", bar: "severity-bar-minor" }
  };
  return map[severity] || map.Minor;
}

function severityOrder(s) {
  return { Severe: 0, Major: 1, Moderate: 2, Minor: 3 }[s] ?? 4;
}

// ========== 登录守卫 ==========
function requireLogin() {
  const user = DB.getUser();
  if (!user) {
    window.location.href = "login.html";
    return null;
  }
  return user;
}

function requirePatient() {
  const user = requireLogin();
  if (!user) return null;
  const family = DB.getFamily();
  if (!family || !family.patient || !family.patient.name) {
    window.location.href = "setup-patient.html";
    return null;
  }
  return { user, family };
}

// ========== 邀请链接 ==========
function buildInviteUrl(familyId, inviterNickname) {
  const origin = window.location.origin;
  const basePath = window.location.pathname.replace(/\/[^\/]*$/, "");
  return `${origin}${basePath}/join.html?family=${familyId}&from=${encodeURIComponent(inviterNickname)}`;
}

// 暴露到全局
window.API_CONFIG = API_CONFIG;
window.checkDrugConflicts = checkDrugConflicts;
window.recognizeDrugPhoto = recognizeDrugPhoto;
window.validatePhone = validatePhone;
window.formatPhoneMasked = formatPhoneMasked;
window.sendSmsPreview = sendSmsPreview;
window.toast = toast;
window.copyToClipboard = copyToClipboard;
window.sleep = sleep;
window.severityMeta = severityMeta;
window.severityOrder = severityOrder;
window.requireLogin = requireLogin;
window.requirePatient = requirePatient;
window.buildInviteUrl = buildInviteUrl;
