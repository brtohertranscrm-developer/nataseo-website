import base64
import hashlib
import hmac
import os
import sqlite3
import time
from contextlib import closing
from datetime import date, datetime
from html import escape
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlencode
from wsgiref.simple_server import make_server
from zoneinfo import ZoneInfo

from jobs import check_host, check_project, run_checks
from store import FIELDS, connect, delete_record, save, system_health

ROOT = "/admin/projects"
SESSION_COOKIE = "nataseo_monitor_session"
SESSION_TTL = 12 * 3600
LABEL = {"projects": "Project", "hosts": "VPS / Hosting", "domains": "Domain"}
NAV_TABS = [
    ("overview", "Ringkasan", "overview"),
    ("projects", "Project", "projects"),
    ("hosts", "VPS & Hosting", "hosts"),
    ("domains", "Domain", "domains"),
]
CSS = Path(__file__).with_name("dashboard.css").read_text(encoding="utf-8")

ICONS = {
    "logo": '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12h4l3-7 4 14 3-7h4"/></svg>',
    "logo_lg": '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12h4l3-7 4 14 3-7h4"/></svg>',
    "overview": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
    "projects": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>',
    "hosts": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><circle cx="7" cy="7.5" r="1"/><circle cx="7" cy="16.5" r="1"/></svg>',
    "domains": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7.5.5l2.5-2.5a5 5 0 0 0-7.1-7.1L11.5 5.3"/><path d="M14 11a5 5 0 0 0-7.5-.5L4 13a5 5 0 0 0 7.1 7.1l1.4-1.4"/></svg>',
    "plus": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
    "globe_ext": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 3h7v7"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>',
    "refresh": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>',
    "logout": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/></svg>',
    "sidebar": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>',
    "search": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/></svg>',
    "sun": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    "moon": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
    "eye": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
    "alert": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    "check": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>',
    "back": '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>',
    "close": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    "menu_grid": '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="5" cy="5" r="1.5"/><circle cx="12" cy="5" r="1.5"/><circle cx="19" cy="5" r="1.5"/><circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/><circle cx="5" cy="19" r="1.5"/><circle cx="12" cy="19" r="1.5"/><circle cx="19" cy="19" r="1.5"/></svg>',
}

THEME_AND_UI_SCRIPT = """
<script>
(() => {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const mq = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)');
  const getSystem = () => (mq && mq.matches ? 'dark' : 'light');

  document.querySelectorAll('.theme-toggle').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!meta) return;
      const sys = getSystem();
      const current = meta.content === 'dark' || meta.content === 'light' ? meta.content : sys;
      const target = current === 'dark' ? 'light' : 'dark';
      try {
        if (target === sys) localStorage.removeItem('color-scheme');
        else localStorage.setItem('color-scheme', target);
      } catch (err) {}
      meta.content = target === sys ? 'light dark' : target;
    });
  });

  window.addEventListener('storage', (ev) => {
    if (ev.key === 'color-scheme' && meta) {
      meta.content = ev.newValue === 'light' || ev.newValue === 'dark' ? ev.newValue : 'light dark';
    }
  });

  const win = document.getElementById('mac-window');
  const collapseBtn = document.getElementById('sidebar-collapse-btn');
  const restoreBtn = document.getElementById('sidebar-restore-btn');
  const mobileBtn = document.getElementById('mobile-drawer-btn');
  const backdrop = document.getElementById('drawer-backdrop');

  if (win) {
    try {
      if (localStorage.getItem('nataseo_sidebar_collapsed') === '1') {
        win.classList.add('sidebar-collapsed');
      }
    } catch (err) {}

    const setCollapsed = (collapsed) => {
      win.classList.toggle('sidebar-collapsed', collapsed);
      try {
        localStorage.setItem('nataseo_sidebar_collapsed', collapsed ? '1' : '0');
      } catch (err) {}
    };

    if (collapseBtn) collapseBtn.addEventListener('click', () => setCollapsed(true));
    if (restoreBtn) restoreBtn.addEventListener('click', () => setCollapsed(false));

    const setDrawer = (open) => {
      win.classList.toggle('drawer-open', open);
      if (mobileBtn) mobileBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    if (mobileBtn) mobileBtn.addEventListener('click', () => setDrawer(!win.classList.contains('drawer-open')));
    if (backdrop) backdrop.addEventListener('click', () => setDrawer(false));
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && win.classList.contains('drawer-open')) setDrawer(false);
    });
  }

  const searchInput = document.getElementById('titlebar-search');
  if (searchInput) {
    document.addEventListener('keydown', (ev) => {
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === 'k') {
        ev.preventDefault();
        searchInput.focus();
        searchInput.select();
      }
    });
  }

  const pw = document.getElementById('password');
  const togglePw = document.getElementById('toggle-pw');
  if (pw && togglePw) {
    togglePw.addEventListener('click', () => {
      const show = pw.type === 'password';
      pw.type = show ? 'text' : 'password';
      togglePw.setAttribute('aria-pressed', show ? 'true' : 'false');
      togglePw.setAttribute('aria-label', show ? 'Sembunyikan password' : 'Lihat password');
      togglePw.querySelector('.pw-label').textContent = show ? 'Tutup' : 'Lihat';
    });
  }

  const loginForm = document.getElementById('login-form');
  const loginBtn = document.getElementById('login-submit');
  if (loginForm && loginBtn) {
    loginForm.addEventListener('submit', () => {
      if (loginForm.checkValidity()) {
        loginBtn.disabled = true;
        loginBtn.textContent = 'Memproses...';
      }
    });
  }

  document.addEventListener('submit', (ev) => {
    const form = ev.target;
    const act = form.querySelector && form.querySelector('input[name="action"]');
    if (act && act.value.startsWith('check_')) {
      const btn = form.querySelector('button[type="submit"]');
      if (btn) {
        btn.disabled = true;
        btn.classList.add('is-loading');
        const lbl = btn.querySelector('.btn-label');
        if (lbl) lbl.textContent = 'Memeriksa...';
        else btn.textContent = 'Memeriksa...';
      }
    }
  });

  const announcer = document.createElement('div');
  announcer.setAttribute('aria-live', 'polite');
  announcer.className = 'visually-hidden';
  document.body.append(announcer);

  const linkError = (el, shown) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute('aria-describedby') || '').split(/\\s+/).filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) el.setAttribute('aria-describedby', ids.join(' '));
    else el.removeAttribute('aria-describedby');
  };

  const supportsUserInvalid = typeof CSS !== 'undefined' && CSS.supports && CSS.supports('selector(:user-invalid)');
  const dirty = new WeakSet();

  const syncField = (el, announce = false) => {
    if (!el.matches || !el.matches('input, select, textarea')) return;
    const isInvalid = supportsUserInvalid ? el.matches(':user-invalid') : (dirty.has(el) && !el.validity.valid);
    if (!supportsUserInvalid && dirty.has(el)) {
      el.classList.toggle('user-invalid-fallback', isInvalid);
      el.classList.toggle('user-valid-fallback', !isInvalid);
    }
    el.setAttribute('aria-invalid', isInvalid ? 'true' : 'false');
    linkError(el, isInvalid);
    if (announce && isInvalid && el.dataset.error) {
      const errNode = document.getElementById(el.dataset.error);
      if (errNode) announcer.textContent = errNode.textContent.trim();
    }
  };

  const initFields = (root = document) => {
    root.querySelectorAll('input, select, textarea').forEach((el) => {
      if (el.type !== 'hidden' && el.type !== 'checkbox') syncField(el);
    });
  };
  initFields(document);

  document.addEventListener('blur', (ev) => {
    if (ev.target.matches && ev.target.matches('input, select, textarea')) {
      dirty.add(ev.target);
      syncField(ev.target, true);
    }
  }, true);
  document.addEventListener('input', (ev) => {
    if (ev.target.hasAttribute && ev.target.hasAttribute('aria-invalid')) syncField(ev.target);
  });
  document.addEventListener('invalid', (ev) => {
    dirty.add(ev.target);
    syncField(ev.target);
  }, true);

  let supportsDisplayTransition;
  const canTransitionDisplay = () => {
    if (supportsDisplayTransition !== undefined) return supportsDisplayTransition;
    if (!window.CSS?.supports?.('transition-behavior', 'allow-discrete') || !document.body) return false;
    const probe = document.createElement('div');
    probe.style.cssText = 'transition: display 1s allow-discrete !important; display: block;';
    document.body.appendChild(probe);
    getComputedStyle(probe).display;
    probe.style.display = 'none';
    supportsDisplayTransition = getComputedStyle(probe).display === 'block';
    probe.remove();
    return supportsDisplayTransition;
  };
  const supportsTopLayerExit = () => window.CSS?.supports?.('overlay', 'auto') && canTransitionDisplay();

  const closeTopLayer = async (dialog) => {
    if (!dialog || !dialog.open) return;
    if (!supportsTopLayerExit()) {
      dialog.setAttribute('data-closing', '');
      const anims = dialog.getAnimations ? dialog.getAnimations({ subtree: true }) : [];
      if (anims.length > 0) {
        await Promise.race([
          Promise.allSettled(anims.map((a) => a.finished)),
          new Promise((r) => setTimeout(r, 400)),
        ]);
      }
      if (!dialog.hasAttribute('data-closing')) return;
      dialog.removeAttribute('data-closing');
    }
    dialog.close();
  };

  document.querySelectorAll('dialog.mac-dialog').forEach((dialog) => {
    dialog.removeAttribute('data-closing');
    dialog.addEventListener('cancel', (ev) => {
      ev.preventDefault();
      closeTopLayer(dialog);
    });
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      dialog.addEventListener('click', (ev) => {
        if (ev.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        const inside = rect.top <= ev.clientY && ev.clientY <= rect.top + rect.height &&
                       rect.left <= ev.clientX && ev.clientX <= rect.left + rect.width;
        if (!inside) closeTopLayer(dialog);
      });
    }
  });

  const quickDialog = document.getElementById('quick-menu-dialog');
  const editorDialog = document.getElementById('editor-dialog');
  const editorBody = document.getElementById('editor-dialog-body');

  document.querySelectorAll('[data-open-quick-menu]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (win && win.classList.contains('drawer-open')) win.classList.remove('drawer-open');
      if (quickDialog && typeof quickDialog.showModal === 'function') {
        quickDialog.removeAttribute('data-closing');
        quickDialog.showModal();
      }
    });
  });

  document.addEventListener('click', async (ev) => {
    const closeBtn = ev.target.closest && ev.target.closest('[data-close-dialog]');
    if (closeBtn) {
      const dlg = closeBtn.closest('dialog');
      if (dlg) closeTopLayer(dlg);
      return;
    }

    const trigger = ev.target.closest && ev.target.closest('[data-modal-url]');
    if (!trigger) return;
    if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
    if (!editorDialog || !editorBody || typeof editorDialog.showModal !== 'function') return;

    ev.preventDefault();
    if (quickDialog && quickDialog.open) quickDialog.close();
    if (win && win.classList.contains('drawer-open')) win.classList.remove('drawer-open');

    const url = trigger.getAttribute('data-modal-url');
    editorBody.innerHTML =
      '<div class="mac-dialog-head"><h2 id="editor-dialog-title">Memuat...</h2>' +
      '<button type="button" class="mac-btn mac-btn-ghost icon-btn" data-close-dialog aria-label="Tutup popup">×</button></div>' +
      '<div class="mac-dialog-body"><p class="modal-state">Memuat formulir...</p></div>';
    editorDialog.removeAttribute('data-closing');
    editorDialog.showModal();

    try {
      const sep = url.includes('?') ? '&' : '?';
      const res = await fetch(url + sep + 'modal=1', { credentials: 'same-origin' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      editorBody.innerHTML = await res.text();
      initFields(editorBody);
      const firstInput = editorBody.querySelector('input:not([type="hidden"]), select, textarea');
      if (firstInput) firstInput.focus();
    } catch (err) {
      editorBody.innerHTML =
        '<div class="mac-dialog-head"><h2 id="editor-dialog-title">Gagal Memuat Formulir</h2>' +
        '<button type="button" class="mac-btn mac-btn-ghost icon-btn" data-close-dialog aria-label="Tutup popup">×</button></div>' +
        '<div class="mac-dialog-body"><p class="modal-state">Terjadi kesalahan saat membuka formulir. Coba lagi atau muat ulang halaman.</p>' +
        '<button type="button" class="mac-btn mac-btn-secondary" data-close-dialog>Tutup</button></div>';
    }
  });
})();
</script>
"""


def e(value):
    return escape(str(value if value is not None else ""))


def url_for(**query):
    clean = {k: v for k, v in query.items() if v is not None and v != ""}
    return ROOT + ("?" + urlencode(clean) if clean else "")


def link(label, cls="", modal_url=None, **query):
    cls_attr = f' class="{e(cls)}"' if cls else ""
    modal_attr = f' data-modal-url="{e(modal_url)}"' if modal_url else ""
    return f'<a href="{e(url_for(**query))}"{cls_attr}{modal_attr}>{e(label)}</a>'


def expected_username():
    return os.getenv("MONITOR_USERNAME", "admin")


def _b64u_encode(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text):
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + pad)


def sign_session(username, password, exp):
    payload = _b64u_encode(f"{username}|{exp}".encode("utf-8"))
    sig = hmac.new(password.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_session(cookie_val, password):
    if not cookie_val or "." not in cookie_val or not password:
        return None
    payload, sig = cookie_val.split(".", 1)
    expected_sig = hmac.new(password.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        decoded = _b64u_decode(payload).decode("utf-8")
        username, exp_str = decoded.split("|", 1)
        exp = int(exp_str)
    except (ValueError, UnicodeDecodeError):
        return None
    if exp < int(time.time()):
        return None
    if not hmac.compare_digest(username, expected_username()):
        return None
    return username


def is_https(env):
    return (
        env.get("HTTP_X_FORWARDED_PROTO", "").split(",")[0].strip().lower() == "https"
        or env.get("wsgi.url_scheme", "").lower() == "https"
    )


def cookie_header(value, max_age, https):
    parts = [f"{SESSION_COOKIE}={value}", f"Path={ROOT}", f"Max-Age={max_age}", "HttpOnly", "SameSite=Lax"]
    if https:
        parts.append("Secure")
    return "; ".join(parts)


def get_auth_session(env, password):
    raw_cookie = env.get("HTTP_COOKIE", "")
    if raw_cookie:
        jar = SimpleCookie()
        try:
            jar.load(raw_cookie)
        except Exception:
            jar = None
        if jar and SESSION_COOKIE in jar:
            cookie_val = jar[SESSION_COOKIE].value
            user = verify_session(cookie_val, password)
            if user:
                return user, cookie_val
    auth = env.get("HTTP_AUTHORIZATION", "")
    expected_basic = "Basic " + base64.b64encode(f"{expected_username()}:{password}".encode("utf-8")).decode("ascii")
    if auth and hmac.compare_digest(auth.encode("utf-8"), expected_basic.encode("utf-8")):
        return expected_username(), "basic:" + expected_username()
    return None, None


def csrf_token(session_secret, password):
    return hmac.new(
        password.encode("utf-8"),
        (session_secret + "|nataseo-monitor-csrf-v2").encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def theme_toggle_button(extra_cls=""):
    cls = f"mac-btn mac-btn-ghost icon-btn theme-toggle {extra_cls}".strip()
    return (
        f'<button type="button" class="{e(cls)}" '
        'aria-label="Ganti tema tampilan" title="Ganti tema terang / gelap">'
        f'<span class="icon-sun">{ICONS["sun"]}</span>'
        f'<span class="icon-moon">{ICONS["moon"]}</span>'
        '<span class="visually-hidden">Ganti tema tampilan</span>'
        "</button>"
    )


def html_doc(title, body, include_script=False):
    script = THEME_AND_UI_SCRIPT if include_script else ""
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        '<script>try{var c=localStorage.getItem("color-scheme");'
        'if(c==="light"||c==="dark")document.querySelector(\'meta[name="color-scheme"]\').content=c;'
        "}catch(e){}</script>"
        f"<title>{e(title)}</title><style>{CSS}</style></head>"
        f"<body>{body}{script}</body></html>"
    )


def login_page(error_code="", msg_code=""):
    banner = ""
    if error_code == "auth":
        banner = f'<div class="banner banner-alert" role="alert">{ICONS["alert"]}<span>Username atau password salah. Periksa kembali kredensial Anda.</span></div>'
    elif error_code == "session":
        banner = f'<div class="banner banner-warn" role="alert">{ICONS["alert"]}<span>Sesi berakhir. Silakan login kembali.</span></div>'
    elif msg_code == "logout":
        banner = f'<div class="banner banner-status" role="status">{ICONS["check"]}<span>Anda telah keluar dari Control Panel.</span></div>'

    body = f"""
    <header class="mac-menubar">
      <div class="menubar-left">
        <span class="window-dots" aria-hidden="true"><span class="dot-red"></span><span class="dot-amber"></span><span class="dot-green"></span></span>
        <span>NataSEO Monitor</span>
      </div>
      <div class="menubar-right">
        <a href="/" class="mac-btn mac-btn-ghost mac-btn-compact">{ICONS["globe_ext"]}<span>Website Utama</span></a>
        {theme_toggle_button()}
      </div>
    </header>
    <main class="mac-login-wrap">
      <section class="mac-login-sheet" aria-labelledby="login-title">
        <div class="login-header">
          <div class="app-squircle app-squircle-lg">{ICONS["logo_lg"]}</div>
          <h1 id="login-title">NataSEO Control Panel</h1>
          <p>Masuk untuk memantau kesehatan VPS, project, dan jadwal perpanjangan.</p>
        </div>
        {banner}
        <form method="post" action="{ROOT}" id="login-form">
          <input type="hidden" name="action" value="login">
          <div class="field">
            <label for="username">Username</label>
            <span id="username-hint" class="hint">Default administrator: admin</span>
            <input
              type="text"
              id="username"
              name="username"
              autocomplete="username"
              spellcheck="false"
              autocorrect="off"
              autocapitalize="none"
              enterkeyhint="next"
              required
              aria-describedby="username-hint"
              data-error="username-error"
            >
            <div id="username-error" class="error-msg">Error: Username wajib diisi.</div>
          </div>
          <div class="field">
            <label for="password">Password</label>
            <span id="password-hint" class="hint">Sesuai konfigurasi MONITOR_PASSWORD</span>
            <div class="pw-row">
              <input
                type="password"
                id="password"
                name="password"
                autocomplete="current-password"
                enterkeyhint="done"
                required
                aria-describedby="password-hint"
                data-error="password-error"
              >
              <button type="button" id="toggle-pw" class="mac-btn mac-btn-secondary" aria-pressed="false" aria-controls="password" aria-label="Lihat password">
                {ICONS["eye"]}<span class="pw-label">Lihat</span>
              </button>
            </div>
            <div id="password-error" class="error-msg">Error: Password wajib diisi.</div>
          </div>
          <button type="submit" id="login-submit" class="login-submit">Masuk ke Control Panel</button>
        </form>
      </section>
    </main>
    """
    return html_doc("Login · NataSEO Project Monitor", body, include_script=True)


def status_badge(status, failures=0, has_target=True):
    if not has_target:
        return '<span class="badge idle">Tanpa target</span>'
    if not status:
        return '<span class="badge idle">Menunggu cek</span>'
    if status == "Online":
        return '<span class="badge ok">Online</span>'
    if status.startswith("HTTP ") and (failures or 0) < 3:
        return f'<span class="badge warn">{e(status)}</span>'
    label = f"{status} ({failures}x)" if (failures or 0) > 1 else status
    return f'<span class="badge down">{e(label)}</span>'


def ssl_badge(ssl_days):
    if ssl_days is None:
        return '<span class="muted">-</span>'
    if ssl_days < 0:
        return '<span class="badge down">SSL expired</span>'
    if ssl_days <= 14:
        return f'<span class="badge warn">{ssl_days}h</span>'
    return f'<span class="mono">{ssl_days}h</span>'


def history_bars(db, target_type, target_id):
    logs = db.execute(
        "SELECT status, ms, checked_at FROM check_logs WHERE target_type=? AND target_id=? ORDER BY id DESC LIMIT 10",
        (target_type, target_id),
    ).fetchall()
    if not logs:
        return '<span class="muted">Belum ada</span>'
    bars = []
    for row in reversed(logs):
        st = row["status"]
        cls = "bar-ok" if st == "Online" else ("bar-warn" if st.startswith("HTTP ") else "bar-down")
        ms_txt = f" ({row['ms']} ms)" if row["ms"] is not None else ""
        bars.append(f'<span class="{cls}" title="{e(row["checked_at"])}: {e(st)}{e(ms_txt)}"></span>')
    return f'<div class="history-bars" aria-label="Riwayat {len(logs)} cek terakhir">{"".join(bars)}</div>'


def related(db, asset, project_id):
    return db.execute(
        f"SELECT a.* FROM {asset} a JOIN project_{asset} l ON l.asset=a.id WHERE l.project=? ORDER BY a.name",
        (project_id,),
    ).fetchall()


def due_renewals(db):
    today = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    due = []
    for asset in ("domains", "hosts"):
        for r in db.execute(f"SELECT * FROM {asset} WHERE renewal != '' AND renewal IS NOT NULL"):
            days = (date.fromisoformat(r["renewal"]) - today).days
            if days <= 30:
                due.append((days, asset, r))
    due.sort(key=lambda item: (item[0], item[2]["name"].casefold()))
    return due


def check_button(action_name, target_id, return_tab, token):
    return (
        f'<form method="post" action="{ROOT}">'
        f'<input type="hidden" name="csrf" value="{e(token)}">'
        f'<input type="hidden" name="action" value="{e(action_name)}">'
        f'<input type="hidden" name="id" value="{e(target_id)}">'
        f'<input type="hidden" name="return_tab" value="{e(return_tab)}">'
        '<button type="submit" class="mac-btn mac-btn-secondary mac-btn-compact">Cek</button>'
        "</form>"
    )


def _radial_gauge(label, data):
    if not data:
        return (
            '<div class="gauge-card">'
            '<div class="gauge-ring"><div class="gauge-center muted">-</div></div>'
            f'<div class="gauge-label">{e(label)}</div>'
            '<div class="gauge-sub">Tidak tersedia</div></div>'
        )
    pct = max(0, min(100, int(data["pct"])))
    circumference = 213.63
    dash_offset = round(circumference * (1 - pct / 100), 2)
    cls = "gauge-progress danger" if pct >= 90 else ("gauge-progress warn" if pct >= 75 else "gauge-progress")
    return (
        '<div class="gauge-card">'
        f'<div class="gauge-ring" role="progressbar" aria-label="{e(label)}" aria-valuenow="{pct}" aria-valuemin="0" aria-valuemax="100">'
        '<svg viewBox="0 0 88 88" aria-hidden="true">'
        '<circle class="gauge-track" cx="44" cy="44" r="34"></circle>'
        f'<circle class="{cls}" cx="44" cy="44" r="34" stroke-dasharray="{circumference}" stroke-dashoffset="{dash_offset}"></circle>'
        "</svg>"
        f'<div class="gauge-center">{pct}%</div></div>'
        f'<div class="gauge-label">{e(label)}</div>'
        f'<div class="gauge-sub mono">{data["used_gb"]} / {data["total_gb"]} GB</div></div>'
    )


def _system_health_card(sys_info):
    load_txt = ", ".join(f"{v:.2f}" for v in sys_info["load"]) if sys_info["load"] else "-"
    cpu_txt = f"{sys_info['cpu_count']} core" if sys_info["cpu_count"] else "-"
    uptime_txt = sys_info["uptime"] or "-"
    return (
        '<section class="inset-card" aria-labelledby="sys-health-title">'
        '<div class="card-head"><h2 id="sys-health-title">Kesehatan Server Monitor</h2></div>'
        '<div class="gauge-grid">'
        f'{_radial_gauge("Memori", sys_info["memory"])}'
        f'{_radial_gauge("Disk (/)", sys_info["disk"])}'
        "</div>"
        '<div class="sys-kv">'
        f'<div><div class="sys-k">Hostname</div><div class="sys-v mono">{e(sys_info["hostname"])}</div></div>'
        f'<div><div class="sys-k">Sistem</div><div class="sys-v">{e(sys_info["os"])} ({e(cpu_txt)})</div></div>'
        f'<div><div class="sys-k">Uptime</div><div class="sys-v">{e(uptime_txt)}</div></div>'
        f'<div><div class="sys-k">Load Average</div><div class="sys-v mono">{e(load_txt)}</div></div>'
        "</div>"
        "</section>"
    )


def _modal_href(table, key, return_tab):
    return url_for(tab=table, edit=key, return_tab=return_tab)


def _projects_table(db, projects, token, return_tab):
    if not projects:
        murl = _modal_href("projects", "", return_tab)
        return (
            '<div class="empty-box">'
            "<p>Belum ada project yang cocok atau terdaftar.</p>"
            f'<a href="{e(murl)}" data-modal-url="{e(murl)}" class="mac-btn mac-btn-compact">{ICONS["plus"]}<span>Tambah Project</span></a>'
            "</div>"
        )
    rows_html = []
    for p in projects:
        hosts = related(db, "hosts", p["id"])
        host_links = ", ".join(
            link(h["name"], modal_url=_modal_href("hosts", h["id"], return_tab), tab="hosts", edit=h["id"], return_tab=return_tab)
            for h in hosts
        ) or '<span class="muted">Belum ditautkan</span>'
        has_url = bool((p["url"] or "").strip())
        badge = status_badge(p["status"], p["failures"], has_target=has_url)
        url_sub = f'<div class="muted mono">{e(p["url"])}</div>' if has_url else '<div class="muted">URL belum diisi</div>'
        http_txt = f'<span class="mono">HTTP {p["http_code"]}</span>' if p["http_code"] else '<span class="muted">-</span>'
        ssl_txt = ssl_badge(p["ssl_days"])
        ms_txt = f'<span class="mono">{p["ms"]} ms</span>' if p["ms"] is not None else '<span class="muted">-</span>'
        checked_txt = f'<span class="mono">{e(p["checked"])}</span>' if p["checked"] else '<span class="muted">-</span>'
        hist = history_bars(db, "project", p["id"])
        edit_url = _modal_href("projects", p["id"], return_tab)
        actions = (
            f'<div class="cell-actions">'
            f'{check_button("check_project", p["id"], return_tab, token) if has_url else ""}'
            f'{link("Edit", cls="mac-btn mac-btn-secondary mac-btn-compact", modal_url=edit_url, tab="projects", edit=p["id"], return_tab=return_tab)}'
            "</div>"
        )
        rows_html.append(
            "<tr>"
            f'<td class="row-primary" data-label="Project">{link(p["name"], modal_url=edit_url, tab="projects", edit=p["id"], return_tab=return_tab)}{url_sub}</td>'
            f'<td data-label="Status">{badge}</td>'
            f'<td data-label="VPS / Hosting">{host_links}</td>'
            f'<td data-label="HTTP / SSL">{http_txt} / {ssl_txt}</td>'
            f'<td data-label="Respons">{ms_txt}</td>'
            f'<td data-label="Riwayat">{hist}</td>'
            f'<td data-label="Terakhir Dicek">{checked_txt}</td>'
            f'<td data-label="Aksi">{actions}</td>'
            "</tr>"
        )
    return (
        '<div tabindex="0" role="region" aria-labelledby="proj-table-title" class="table-wrapper">'
        "<table><thead><tr>"
        "<th>Project</th><th>Status</th><th>VPS / Hosting</th><th>HTTP / SSL</th>"
        "<th>Respons</th><th>Riwayat</th><th>Terakhir Dicek</th><th>Aksi</th>"
        f'</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def _hosts_table(db, hosts, token, return_tab):
    if not hosts:
        murl = _modal_href("hosts", "", return_tab)
        return (
            '<div class="empty-box">'
            "<p>Belum ada VPS atau hosting yang cocok atau terdaftar.</p>"
            f'<a href="{e(murl)}" data-modal-url="{e(murl)}" class="mac-btn mac-btn-compact">{ICONS["plus"]}<span>Tambah VPS / Hosting</span></a>'
            "</div>"
        )
    rows_html = []
    for h in hosts:
        has_target = bool((h["health_url"] or "").strip() or (h["host_address"] or "").strip())
        badge = status_badge(h["status"], h["failures"], has_target=has_target)
        addr = (h["health_url"] or h["host_address"] or "").strip()
        addr_html = f'<div class="mono">{e(addr)}</div>' if addr else '<div class="muted">Target ping belum diisi</div>'
        meta_parts = [part for part in (h["provider"], h["region"], h["spec"]) if part]
        meta_html = f'<div class="muted">{e(" · ".join(meta_parts))}</div>' if meta_parts else ""
        ms_txt = f'<span class="mono">{h["ms"]} ms</span>' if h["ms"] is not None else '<span class="muted">-</span>'
        projects = db.execute(
            "SELECT p.id, p.name FROM projects p JOIN project_hosts l ON l.project=p.id WHERE l.asset=? ORDER BY p.name",
            (h["id"],),
        ).fetchall()
        proj_links = ", ".join(
            link(p["name"], modal_url=_modal_href("projects", p["id"], return_tab), tab="projects", edit=p["id"], return_tab=return_tab)
            for p in projects
        ) or '<span class="muted">-</span>'
        renewal_txt = f'<span class="mono">{e(h["renewal"])}</span>' if h["renewal"] else '<span class="muted">-</span>'
        edit_url = _modal_href("hosts", h["id"], return_tab)
        actions = (
            f'<div class="cell-actions">'
            f'{check_button("check_host", h["id"], return_tab, token) if has_target else ""}'
            f'{link("Edit", cls="mac-btn mac-btn-secondary mac-btn-compact", modal_url=edit_url, tab="hosts", edit=h["id"], return_tab=return_tab)}'
            "</div>"
        )
        rows_html.append(
            "<tr>"
            f'<td class="row-primary" data-label="VPS / Hosting">{link(h["name"], modal_url=edit_url, tab="hosts", edit=h["id"], return_tab=return_tab)}'
            f'<div class="muted">{e(h["kind"])}</div></td>'
            f'<td data-label="Alamat & Info">{addr_html}{meta_html}</td>'
            f'<td data-label="Status">{badge}</td>'
            f'<td data-label="Respons">{ms_txt}</td>'
            f'<td data-label="Project Terkait">{proj_links}</td>'
            f'<td data-label="Perpanjangan">{renewal_txt}</td>'
            f'<td data-label="Aksi">{actions}</td>'
            "</tr>"
        )
    return (
        '<div tabindex="0" role="region" aria-labelledby="host-table-title" class="table-wrapper">'
        "<table><thead><tr>"
        "<th>VPS / Hosting</th><th>Alamat & Info</th><th>Status</th><th>Respons</th>"
        "<th>Project Terkait</th><th>Perpanjangan</th><th>Aksi</th>"
        f'</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def _domains_table(db, domains, return_tab):
    if not domains:
        murl = _modal_href("domains", "", return_tab)
        return (
            '<div class="empty-box">'
            "<p>Belum ada domain yang cocok atau terdaftar.</p>"
            f'<a href="{e(murl)}" data-modal-url="{e(murl)}" class="mac-btn mac-btn-compact">{ICONS["plus"]}<span>Tambah Domain</span></a>'
            "</div>"
        )
    rows_html = []
    for d in domains:
        projects = db.execute(
            "SELECT p.id, p.name FROM projects p JOIN project_domains l ON l.project=p.id WHERE l.asset=? ORDER BY p.name",
            (d["id"],),
        ).fetchall()
        proj_links = ", ".join(
            link(p["name"], modal_url=_modal_href("projects", p["id"], return_tab), tab="projects", edit=p["id"], return_tab=return_tab)
            for p in projects
        ) or '<span class="muted">-</span>'
        edit_url = _modal_href("domains", d["id"], return_tab)
        rows_html.append(
            "<tr>"
            f'<td class="row-primary" data-label="Domain">{link(d["name"], modal_url=edit_url, tab="domains", edit=d["id"], return_tab=return_tab)}</td>'
            f'<td data-label="Registrar">{e(d["registrar"]) or "-"}</td>'
            f'<td data-label="Tanggal Perpanjangan"><span class="mono">{e(d["renewal"]) or "-"}</span></td>'
            f'<td data-label="Project Terkait">{proj_links}</td>'
            f'<td data-label="Aksi">{link("Edit", cls="mac-btn mac-btn-secondary mac-btn-compact", modal_url=edit_url, tab="domains", edit=d["id"], return_tab=return_tab)}</td>'
            "</tr>"
        )
    return (
        '<div tabindex="0" role="region" aria-labelledby="domain-table-title" class="table-wrapper">'
        "<table><thead><tr>"
        "<th>Domain</th><th>Registrar</th><th>Tanggal Perpanjangan</th><th>Project Terkait</th><th>Aksi</th>"
        f'</tr></thead><tbody>{"".join(rows_html)}</tbody></table></div>'
    )


def _matches_filter(row, q, status_filter, search_values, has_target):
    if q and not any(q.casefold() in str(val or "").casefold() for val in search_values):
        return False
    if status_filter == "online":
        return row["status"] == "Online"
    if status_filter == "issue":
        return bool(row["status"] and row["status"] != "Online")
    if status_filter == "unchecked":
        return has_target and not row["status"]
    return True


def _flash_banner(params):
    msg = params.get("msg", [""])[0]
    err = params.get("error", [""])[0]
    if err:
        return f'<div class="banner banner-alert" role="alert">{ICONS["alert"]}<span>Terjadi kesalahan saat memproses permintaan. Periksa data yang dimasukkan.</span></div>'
    if msg == "checked_all":
        count = params.get("n", ["0"])[0]
        return f'<div class="banner banner-status" role="status">{ICONS["check"]}<span>Pemeriksaan selesai untuk {e(count)} target (project & VPS/hosting).</span></div>'
    if msg == "checked_one":
        return f'<div class="banner banner-status" role="status">{ICONS["check"]}<span>Pemeriksaan status target selesai diperbarui.</span></div>'
    if msg == "saved":
        return f'<div class="banner banner-status" role="status">{ICONS["check"]}<span>Data berhasil disimpan.</span></div>'
    if msg == "deleted":
        return f'<div class="banner banner-status" role="status">{ICONS["check"]}<span>Data berhasil dihapus.</span></div>'
    return ""


def overview_view(db, token, params, sys_info):
    projects = db.execute("SELECT * FROM projects ORDER BY name").fetchall()
    hosts = db.execute("SELECT * FROM hosts ORDER BY name").fetchall()
    domain_count = db.execute("SELECT COUNT(*) FROM domains").fetchone()[0]
    due = due_renewals(db)

    proj_monitored = sum(1 for p in projects if (p["url"] or "").strip())
    proj_ok = sum(1 for p in projects if p["status"] == "Online")
    proj_issues = [p["name"] for p in projects if p["status"] and p["status"] != "Online"]
    proj_pct = round((proj_ok / proj_monitored) * 100) if proj_monitored else 0

    host_monitored = sum(1 for h in hosts if (h["health_url"] or "").strip() or (h["host_address"] or "").strip())
    host_ok = sum(1 for h in hosts if h["status"] == "Online")
    host_issues = [h["name"] for h in hosts if h["status"] and h["status"] != "Online"]
    host_pct = round((host_ok / host_monitored) * 100) if host_monitored else 0

    total_issues = len(proj_issues) + len(host_issues)
    urgent_due = [item for item in due if item[0] <= 7]

    if len(projects) == 0 and len(hosts) == 0:
        hero_desc = "Belum ada project atau VPS terdaftar. Buka Quick Menu untuk mulai menambahkan aset dan memantau kesehatannya."
    elif total_issues > 0:
        affected = ", ".join([*proj_issues, *host_issues][:3])
        hero_desc = f"Ada {total_issues} target bermasalah ({affected}). {proj_ok}/{proj_monitored} project online dan {host_ok}/{host_monitored} VPS terjangkau."
    else:
        hero_desc = f"{proj_ok} dari {proj_monitored} project online, {host_ok} dari {host_monitored} VPS terjangkau, dan {domain_count} domain terpantau aktif."

    ram_chip = f'{sys_info["memory"]["pct"]}%' if sys_info["memory"] else "-"
    disk_chip = f'{sys_info["disk"]["pct"]}%' if sys_info["disk"] else "-"
    add_proj_url = _modal_href("projects", "", "overview")

    hero_html = (
        '<section class="hero-summary" aria-label="Ringkasan Utama">'
        '<div class="hero-top">'
        '<div>'
        '<div class="hero-eyebrow">RINGKASAN INFRASTRUKTUR NATASEO</div>'
        f'<div class="hero-metric">{len(projects)} Total Project</div>'
        f'<p class="hero-summary-text">{e(hero_desc)}</p>'
        '</div>'
        '<div class="hero-actions">'
        f'<a href="{e(add_proj_url)}" data-modal-url="{e(add_proj_url)}" class="mac-btn hero-btn-light">{ICONS["plus"]}<span>Tambah Project</span></a>'
        f'<button type="button" class="mac-btn hero-btn-light" data-open-quick-menu>{ICONS["menu_grid"]}<span>Quick Menu</span></button>'
        '</div>'
        '</div>'
        '<div class="hero-chips">'
        f'<span class="hero-chip">Project Online <strong>{proj_ok}/{proj_monitored}</strong></span>'
        f'<span class="hero-chip">VPS / Hosting <strong>{host_ok}/{host_monitored}</strong></span>'
        f'<span class="hero-chip">Domain <strong>{domain_count}</strong></span>'
        f'<span class="hero-chip">Jatuh Tempo &lt;=30h <strong>{len(due)}</strong></span>'
        f'<span class="hero-chip mono">Host RAM {e(ram_chip)} · Disk {e(disk_chip)}</span>'
        '</div>'
        '</section>'
    )

    alerts_html = _flash_banner(params)
    if total_issues > 0:
        names = ", ".join([*proj_issues, *host_issues][:5])
        alerts_html += (
            f'<div class="banner banner-alert" role="alert">{ICONS["alert"]}'
            f'<span>Insiden aktif terdeteksi pada {total_issues} target: {e(names)}.</span></div>'
        )
    elif urgent_due:
        alerts_html += (
            f'<div class="banner banner-warn" role="status">{ICONS["alert"]}'
            f'<span>Ada {len(urgent_due)} aset dengan perpanjangan dalam 7 hari atau sudah lewat jatuh tempo.</span></div>'
        )

    kpi_html = (
        '<section class="kpi-grid" aria-label="Ringkasan Kesehatan">'
        f'<div class="kpi-tile"><div class="kpi-label">Project Online</div>'
        f'<div class="kpi-value">{proj_ok} / {proj_monitored}</div>'
        f'<div class="kpi-sub">{len(projects)} project terdaftar</div>'
        f'<div class="ratio-track"><div class="ratio-fill" style="width:{proj_pct}%"></div></div></div>'
        f'<div class="kpi-tile"><div class="kpi-label">VPS & Hosting Terjangkau</div>'
        f'<div class="kpi-value">{host_ok} / {host_monitored}</div>'
        f'<div class="kpi-sub">{len(hosts)} server terdaftar</div>'
        f'<div class="ratio-track"><div class="ratio-fill" style="width:{host_pct}%"></div></div></div>'
        f'<div class="kpi-tile"><div class="kpi-label">Insiden Aktif</div>'
        f'<div class="kpi-value">{total_issues}</div>'
        f'<div class="kpi-sub">{"Semua target sehat" if total_issues == 0 else "Perlu pemeriksaan segera"}</div></div>'
        f'<div class="kpi-tile"><div class="kpi-label">Perpanjangan &lt;= 30 Hari</div>'
        f'<div class="kpi-value">{len(due)}</div>'
        f'<div class="kpi-sub">{"Tidak ada jatuh tempo" if not due else "Domain & VPS/hosting"}</div></div>'
        "</section>"
    )

    add_host_url = _modal_href("hosts", "", "overview")
    proj_section = (
        '<section class="inset-card">'
        '<div class="card-head"><h2 id="proj-table-title">Kesehatan Project</h2>'
        f'<a href="{e(add_proj_url)}" data-modal-url="{e(add_proj_url)}" class="mac-btn mac-btn-secondary mac-btn-compact">{ICONS["plus"]}<span>Tambah</span></a></div>'
        f'{_projects_table(db, projects, token, "overview")}'
        "</section>"
    )

    host_section = (
        '<section class="inset-card">'
        '<div class="card-head"><h2 id="host-table-title">Kesehatan VPS & Hosting</h2>'
        f'<a href="{e(add_host_url)}" data-modal-url="{e(add_host_url)}" class="mac-btn mac-btn-secondary mac-btn-compact">{ICONS["plus"]}<span>Tambah</span></a></div>'
        f'{_hosts_table(db, hosts, token, "overview")}'
        "</section>"
    )

    due_items = []
    for days, asset, r in due:
        if days < 0:
            badge = f'<span class="badge down">Lewat {abs(days)}h</span>'
        elif days == 0:
            badge = '<span class="badge down">Hari ini</span>'
        elif days <= 7:
            badge = f'<span class="badge warn">H-{days}</span>'
        else:
            badge = f'<span class="badge idle">H-{days}</span>'
        edit_url = _modal_href(asset, r["id"], "overview")
        due_items.append(
            f'<li><div>{link(r["name"], modal_url=edit_url, tab=asset, edit=r["id"], return_tab="overview")}'
            f'<div class="muted">{e(LABEL[asset])} · <span class="mono">{e(r["renewal"])}</span></div></div>{badge}</li>'
        )
    due_card = (
        '<section class="inset-card" aria-labelledby="due-title">'
        '<div class="card-head"><h2 id="due-title">Jadwal Perpanjangan (&lt;= 30 Hari)</h2></div>'
        f'{"<ul class=\"console-list\">" + "".join(due_items) + "</ul>" if due_items else "<p class=\"muted\">Belum ada jadwal jatuh tempo dalam 30 hari ke depan.</p>"}'
        "</section>"
    )

    recent_logs = db.execute(
        "SELECT target_type, target_name, status, ms, checked_at FROM check_logs ORDER BY id DESC LIMIT 10"
    ).fetchall()
    log_items = []
    for row in recent_logs:
        kind_label = "Project" if row["target_type"] == "project" else "VPS/Host"
        ms_txt = f" · {row['ms']} ms" if row["ms"] is not None else ""
        log_items.append(
            f'<li><div><strong>{e(row["target_name"])}</strong>'
            f'<div class="muted">{kind_label} · <span class="mono">{e(row["checked_at"])}{e(ms_txt)}</span></div></div>'
            f'{status_badge(row["status"])}</li>'
        )
    log_card = (
        '<section class="inset-card" aria-labelledby="logs-title">'
        '<div class="card-head"><h2 id="logs-title">Log Pemeriksaan Terbaru</h2></div>'
        f'{"<ul class=\"console-list\">" + "".join(log_items) + "</ul>" if log_items else "<p class=\"muted\">Belum ada riwayat cek. Klik Cek Semua untuk memulai pemeriksaan.</p>"}'
        "</section>"
    )

    return (
        alerts_html
        + hero_html
        + kpi_html
        + '<div class="overview-grid">'
        + f"<div>{proj_section}{host_section}</div>"
        + f"<div>{_system_health_card(sys_info)}{due_card}{log_card}</div>"
        + "</div>"
    )


def list_view(db, table, token, params):
    q = params.get("q", [""])[0].strip()
    status_filter = params.get("status", ["all"])[0]
    if status_filter not in ("all", "online", "issue", "unchecked"):
        status_filter = "all"

    alerts = _flash_banner(params)
    title_id = {"projects": "proj-table-title", "hosts": "host-table-title", "domains": "domain-table-title"}[table]

    segmented_html = ""
    if table in ("projects", "hosts"):
        opts = [
            ("all", "Semua"),
            ("online", "Online"),
            ("issue", "Bermasalah"),
            ("unchecked", "Menunggu"),
        ]
        seg_links = "".join(
            f'<a href="{e(url_for(tab=table, status=val, q=q))}" '
            f'{"aria-current=\"true\"" if status_filter == val else ""}>{e(lbl)}</a>'
            for val, lbl in opts
        )
        segmented_html = f'<nav class="segmented-control" aria-label="Filter status">{seg_links}</nav>'

    search_inline = (
        f'<form class="search-inline" method="get" action="{ROOT}">'
        f'<input type="hidden" name="tab" value="{e(table)}">'
        f'<input type="hidden" name="status" value="{e(status_filter)}">'
        f'<input type="search" name="q" aria-label="Cari {e(LABEL[table])}" placeholder="Filter kata kunci..." value="{e(q)}">'
        '<button type="submit" class="mac-btn mac-btn-secondary">Cari</button>'
        + (link("Reset", cls="mac-btn mac-btn-ghost", tab=table) if (q or status_filter != "all") else "")
        + "</form>"
    )

    if table == "projects":
        all_rows = db.execute("SELECT * FROM projects ORDER BY name").fetchall()
        filtered = []
        for p in all_rows:
            hosts = related(db, "hosts", p["id"])
            domains = related(db, "domains", p["id"])
            search_vals = [p["name"], p["url"], p["repo"], p["notes"], *(h["name"] for h in hosts), *(d["name"] for d in domains)]
            if _matches_filter(p, q, status_filter, search_vals, bool((p["url"] or "").strip())):
                filtered.append(p)
        table_html = _projects_table(db, filtered, token, table)
    elif table == "hosts":
        all_rows = db.execute("SELECT * FROM hosts ORDER BY name").fetchall()
        filtered = []
        for h in all_rows:
            projs = db.execute(
                "SELECT p.name FROM projects p JOIN project_hosts l ON l.project=p.id WHERE l.asset=?",
                (h["id"],),
            ).fetchall()
            search_vals = [h["name"], h["kind"], h["host_address"], h["health_url"], h["provider"], h["region"], h["spec"], *(p["name"] for p in projs)]
            has_t = bool((h["health_url"] or "").strip() or (h["host_address"] or "").strip())
            if _matches_filter(h, q, status_filter, search_vals, has_t):
                filtered.append(h)
        table_html = _hosts_table(db, filtered, token, table)
    else:
        all_rows = db.execute("SELECT * FROM domains ORDER BY name").fetchall()
        filtered = []
        for d in all_rows:
            projs = db.execute(
                "SELECT p.name FROM projects p JOIN project_domains l ON l.project=p.id WHERE l.asset=?",
                (d["id"],),
            ).fetchall()
            search_vals = [d["name"], d["registrar"], d["renewal"], *(p["name"] for p in projs)]
            if not q or any(q.casefold() in str(v or "").casefold() for v in search_vals):
                filtered.append(d)
        table_html = _domains_table(db, filtered, table)

    add_url = _modal_href(table, "", table)
    return (
        alerts
        + '<section class="inset-card">'
        + f'<div class="card-head"><h2 id="{title_id}">Daftar {e(LABEL[table])} ({len(filtered)})</h2>'
        + f'<a href="{e(add_url)}" data-modal-url="{e(add_url)}" class="mac-btn mac-btn-compact">{ICONS["plus"]}<span>Tambah {e(LABEL[table])}</span></a></div>'
        + f'<div class="toolbar-row">{segmented_html}{search_inline}</div>'
        + table_html
        + "</section>"
    )


def edit_view(db, table, key, token, return_tab=None, is_modal=False):
    row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone() if key else {}
    if row is None:
        raise ValueError("Data tidak ditemukan.")

    ret_tab = return_tab if return_tab in ("overview", "projects", "hosts", "domains") else table

    hints = {
        "host_address": "Contoh: 103.150.10.20 atau vps1.nataseo.asia (bisa tambahkan :port 22/80/443/8080/8443)",
        "health_url": "Opsional. Jika diisi, pemeriksaan menggunakan HTTP/HTTPS endpoint ini.",
        "url": "URL HTTP/HTTPS publik, misalnya https://nataseo.asia",
        "renewal": "Format YYYY-MM-DD",
    }

    fields_html = [
        f'<input type="hidden" name="csrf" value="{e(token)}">',
        f'<input type="hidden" name="table" value="{e(table)}">',
        f'<input type="hidden" name="id" value="{e(key)}">',
        f'<input type="hidden" name="return_tab" value="{e(ret_tab)}">',
    ]
    for field, label in FIELDS[table].items():
        val = row[field] if row else ""
        fid = f"f-{field}"
        hint = hints.get(field)
        hint_html = f'<span id="{fid}-hint" class="hint">{e(hint)}</span>' if hint else ""
        desc_attr = f' aria-describedby="{fid}-hint"' if hint else ""

        if field == "kind":
            opts = "".join(
                f'<option value="{opt}" {"selected" if val == opt else ""}>{opt}</option>'
                for opt in ("VPS", "Shared hosting")
            )
            control = f'<select id="{fid}" name="kind" required>{opts}</select>'
        elif field == "notes":
            control = f'<textarea id="{fid}" name="notes"{desc_attr}>{e(val)}</textarea>'
        else:
            typ = {"renewal": "date", "url": "url", "health_url": "url"}.get(field, "text")
            req_attr = " required" if field == "name" else ""
            err_attr = f' data-error="{fid}-error"' if field == "name" or typ == "url" else ""
            control = f'<input id="{fid}" type="{typ}" name="{field}" value="{e(val)}"{req_attr}{desc_attr}{err_attr}>'

        err_msg = ""
        if field == "name":
            err_msg = f'<div id="{fid}-error" class="error-msg">Error: {e(label)} wajib diisi.</div>'
        elif field in ("url", "health_url"):
            err_msg = f'<div id="{fid}-error" class="error-msg">Error: Masukkan URL lengkap diawali http:// atau https://.</div>'

        fields_html.append(f'<div class="field"><label for="{fid}">{e(label)}</label>{hint_html}{control}{err_msg}</div>')

    if table == "projects":
        for asset in ("hosts", "domains"):
            selected = {r["id"] for r in related(db, asset, key)} if key else set()
            options = "".join(
                f'<label class="pill-check"><input type="checkbox" name="{asset}" value="{r["id"]}" {"checked" if r["id"] in selected else ""}>'
                f'<span>{e(r["name"])}</span></label>'
                for r in db.execute(f"SELECT * FROM {asset} ORDER BY name")
            )
            fields_html.append(
                f'<fieldset><legend>{e(LABEL[asset])}</legend>'
                f'<div class="check-grid">{options or "<span class=\"muted\">Belum ada data.</span>"}</div></fieldset>'
            )

    delete_block = ""
    if key:
        delete_block = (
            '<details class="danger-zone"><summary>Hapus data</summary>'
            '<p class="muted">Relasi data ini dengan project dan riwayat pengecekan terkait akan ikut dilepas.</p>'
            '<button type="submit" formnovalidate name="action" value="delete" class="mac-btn mac-btn-danger">Konfirmasi hapus</button>'
            "</details>"
        )

    title_prefix = "Edit" if key else "Tambah"
    heading_txt = f"{title_prefix} {LABEL[table]}"

    if is_modal:
        return (
            '<div class="mac-dialog-head">'
            f'<h2 id="editor-dialog-title">{e(heading_txt)}</h2>'
            f'<button type="button" class="mac-btn mac-btn-ghost icon-btn" data-close-dialog aria-label="Tutup popup">{ICONS["close"]}</button>'
            '</div>'
            '<div class="mac-dialog-body">'
            f'<form method="post" action="{ROOT}" class="modal-form">'
            f'{"".join(fields_html)}'
            '<div class="form-actions"><button type="submit" name="action" value="save">Simpan Perubahan</button>'
            '<button type="button" class="mac-btn mac-btn-secondary" data-close-dialog>Batal</button></div>'
            f'{delete_block}</form></div>'
        )

    return (
        f'<div class="toolbar-row"><h2 style="margin:0">{e(heading_txt)}</h2>'
        f'<a href="{e(url_for(tab=ret_tab))}" class="mac-btn mac-btn-secondary mac-btn-compact">{ICONS["back"]}<span>Kembali</span></a></div>'
        f'<form method="post" action="{ROOT}" class="settings-form">'
        f'{"".join(fields_html)}'
        '<div class="form-actions"><button type="submit" name="action" value="save">Simpan Perubahan</button>'
        f'{link("Batal", cls="mac-btn mac-btn-secondary", tab=ret_tab)}</div>'
        f"{delete_block}</form>"
    )


def shell_page(db, tab, page_title, content, token, sys_info, q=""):
    proj_count = db.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    host_count = db.execute("SELECT COUNT(*) FROM hosts").fetchone()[0]
    domain_count = db.execute("SELECT COUNT(*) FROM domains").fetchone()[0]
    issue_count = (
        db.execute("SELECT COUNT(*) FROM projects WHERE status IS NOT NULL AND status != 'Online'").fetchone()[0]
        + db.execute("SELECT COUNT(*) FROM hosts WHERE status IS NOT NULL AND status != 'Online'").fetchone()[0]
    )

    counts = {
        "overview": f'<span class="count-pill alert">{issue_count}</span>' if issue_count > 0 else "",
        "projects": f'<span class="count-pill">{proj_count}</span>',
        "hosts": f'<span class="count-pill">{host_count}</span>',
        "domains": f'<span class="count-pill">{domain_count}</span>',
    }

    nav_items = "".join(
        f'<a href="{e(url_for(tab=t))}" class="sidebar-item" {"aria-current=\"page\"" if tab == t else ""}>'
        f'<span class="sidebar-item-left">{ICONS[icon]}<span>{e(lbl)}</span></span>{counts[t]}</a>'
        for t, lbl, icon in NAV_TABS
    )

    add_proj_url = _modal_href("projects", "", tab)
    add_host_url = _modal_href("hosts", "", tab)
    add_dom_url = _modal_href("domains", "", tab)

    quick_items = (
        f'<a href="{e(add_proj_url)}" data-modal-url="{e(add_proj_url)}" class="sidebar-item"><span class="sidebar-item-left">{ICONS["plus"]}<span>Tambah Project</span></span></a>'
        f'<a href="{e(add_host_url)}" data-modal-url="{e(add_host_url)}" class="sidebar-item"><span class="sidebar-item-left">{ICONS["plus"]}<span>Tambah VPS / Hosting</span></span></a>'
        f'<a href="{e(add_dom_url)}" data-modal-url="{e(add_dom_url)}" class="sidebar-item"><span class="sidebar-item-left">{ICONS["plus"]}<span>Tambah Domain</span></span></a>'
        f'<a href="/" class="sidebar-item"><span class="sidebar-item-left">{ICONS["globe_ext"]}<span>Website Utama</span></span></a>'
    )

    mem_txt = f'RAM {sys_info["memory"]["pct"]}%' if sys_info["memory"] else "RAM -"
    disk_txt = f'Disk {sys_info["disk"]["pct"]}%' if sys_info["disk"] else "Disk -"
    search_tab = tab if tab in ("projects", "hosts", "domains") else "projects"

    sidebar_html = (
        '<aside class="mac-sidebar" aria-label="Navigasi Control Panel">'
        "<div>"
        '<div class="sidebar-chrome">'
        '<span class="window-dots" aria-hidden="true"><span class="dot-red"></span><span class="dot-amber"></span><span class="dot-green"></span></span>'
        f'<button type="button" id="sidebar-collapse-btn" class="mac-btn mac-btn-ghost icon-btn sidebar-collapse-btn" aria-label="Sembunyikan sidebar" title="Sembunyikan sidebar">{ICONS["sidebar"]}</button>'
        "</div>"
        f'<a href="{e(url_for(tab="overview"))}" class="sidebar-brand">'
        f'<span class="app-squircle">{ICONS["logo"]}</span>'
        '<span><div class="sidebar-brand-title">NataSEO Monitor</div><div class="sidebar-brand-sub">Control Panel</div></span>'
        "</a>"
        '<div class="sidebar-group"><div class="sidebar-label">MONITORING</div>'
        f'<nav class="sidebar-nav" aria-label="Menu utama">{nav_items}</nav></div>'
        '<div class="sidebar-group"><div class="sidebar-label">AKSI CEPAT</div>'
        f'<div class="sidebar-nav">{quick_items}</div></div>'
        "</div>"
        '<div class="host-dock">'
        f'<div class="host-dock-head"><span class="mono">{e(sys_info["hostname"])}</span><span class="badge ok">Aktif</span></div>'
        f'<div class="host-dock-stats mono"><span>{e(mem_txt)}</span><span>{e(disk_txt)}</span></div>'
        "</div>"
        "</aside>"
    )

    titlebar_html = (
        '<header class="mac-titlebar">'
        '<div class="titlebar-left">'
        f'<button type="button" id="mobile-drawer-btn" class="mac-btn mac-btn-ghost icon-btn mobile-menu-btn" aria-label="Buka menu" aria-expanded="false">{ICONS["sidebar"]}</button>'
        f'<button type="button" id="sidebar-restore-btn" class="mac-btn mac-btn-ghost icon-btn desktop-restore-btn" aria-label="Tampilkan sidebar" title="Tampilkan sidebar">{ICONS["sidebar"]}</button>'
        f'<a href="{e(url_for(tab="overview"))}" class="app-squircle mobile-brand-mark" aria-label="Ringkasan NataSEO Monitor">{ICONS["logo"]}</a>'
        '<div class="titlebar-title-group">'
        '<span class="mobile-title-eyebrow">NataSEO Monitor</span>'
        f'<h1 class="titlebar-heading">{e(page_title)}</h1>'
        '</div>'
        "</div>"
        '<div class="titlebar-right">'
        f'<form class="mac-search desktop-only" method="get" action="{ROOT}" role="search">'
        f'<input type="hidden" name="tab" value="{e(search_tab)}">'
        f'{ICONS["search"]}'
        f'<input id="titlebar-search" type="search" name="q" aria-label="Cari asset" placeholder="Cari project, VPS, domain" value="{e(q)}">'
        '<span class="kbd-hint" aria-hidden="true">⌘K</span>'
        "</form>"
        f'<button type="button" class="mac-btn mac-btn-secondary mac-btn-compact desktop-only" data-open-quick-menu>{ICONS["menu_grid"]}<span>Quick Menu</span></button>'
        f"{theme_toggle_button()}"
        f'<form method="post" action="{ROOT}" style="margin:0">'
        f'<input type="hidden" name="csrf" value="{e(token)}">'
        '<input type="hidden" name="action" value="check_all">'
        f'<input type="hidden" name="return_tab" value="{e(tab)}">'
        f'<button type="submit" class="mac-btn mac-btn-compact titlebar-check-btn" aria-label="Cek Semua" title="Cek Semua">{ICONS["refresh"]}<span class="btn-label">Cek Semua</span></button></form>'
        f'<form method="post" action="{ROOT}" class="desktop-only" style="margin:0">'
        f'<input type="hidden" name="csrf" value="{e(token)}">'
        '<input type="hidden" name="action" value="logout">'
        f'<button type="submit" class="mac-btn mac-btn-ghost mac-btn-compact" title="Keluar">{ICONS["logout"]}<span>Keluar</span></button></form>'
        "</div>"
        "</header>"
    )

    dock_alert = '<span class="dock-alert-dot" aria-hidden="true"></span>' if issue_count > 0 else ""
    mobile_dock = (
        '<nav class="mobile-dock" aria-label="Navigasi bawah">'
        f'<a href="{e(url_for(tab="overview"))}" class="dock-item" {"aria-current=\"page\"" if tab == "overview" else ""}>{ICONS["overview"]}<span>Ringkasan</span>{dock_alert}</a>'
        f'<a href="{e(url_for(tab="projects"))}" class="dock-item" {"aria-current=\"page\"" if tab == "projects" else ""}>{ICONS["projects"]}<span>Project</span></a>'
        f'<a href="{e(url_for(tab="hosts"))}" class="dock-item" {"aria-current=\"page\"" if tab == "hosts" else ""}>{ICONS["hosts"]}<span>VPS</span></a>'
        f'<a href="{e(url_for(tab="domains"))}" class="dock-item" {"aria-current=\"page\"" if tab == "domains" else ""}>{ICONS["domains"]}<span>Domain</span></a>'
        f'<button type="button" class="dock-item" data-open-quick-menu>{ICONS["menu_grid"]}<span>Menu</span></button>'
        "</nav>"
    )

    quick_menu_dialog = (
        '<dialog id="quick-menu-dialog" class="mac-dialog mac-sheet" closedby="any" aria-labelledby="quick-menu-title">'
        '<div class="mac-dialog-head">'
        '<h2 id="quick-menu-title">Quick Menu</h2>'
        f'<button type="button" class="mac-btn mac-btn-ghost icon-btn" data-close-dialog aria-label="Tutup Quick Menu">{ICONS["close"]}</button>'
        "</div>"
        '<div class="mac-dialog-body">'
        '<div class="quick-section-label">TAMBAH DATA CEPAT (POPUP)</div>'
        '<div class="quick-menu-grid">'
        f'<a href="{e(add_proj_url)}" data-modal-url="{e(add_proj_url)}" class="quick-tile"><span class="quick-tile-icon">{ICONS["plus"]}</span><span>Tambah Project</span></a>'
        f'<a href="{e(add_host_url)}" data-modal-url="{e(add_host_url)}" class="quick-tile"><span class="quick-tile-icon">{ICONS["plus"]}</span><span>Tambah VPS / Hosting</span></a>'
        f'<a href="{e(add_dom_url)}" data-modal-url="{e(add_dom_url)}" class="quick-tile"><span class="quick-tile-icon">{ICONS["plus"]}</span><span>Tambah Domain</span></a>'
        f'<form method="post" action="{ROOT}">'
        f'<input type="hidden" name="csrf" value="{e(token)}">'
        '<input type="hidden" name="action" value="check_all">'
        f'<input type="hidden" name="return_tab" value="{e(tab)}">'
        f'<button type="submit" class="quick-tile"><span class="quick-tile-icon">{ICONS["refresh"]}</span><span>Cek Semua Sekarang</span></button>'
        "</form>"
        "</div>"
        '<div class="quick-section-label">PINTASAN & AKUN</div>'
        '<div class="quick-menu-grid">'
        f'<a href="{e(url_for(tab="overview"))}" class="quick-tile"><span class="quick-tile-icon">{ICONS["overview"]}</span><span>Ringkasan</span></a>'
        f'<a href="{e(url_for(tab="projects"))}" class="quick-tile"><span class="quick-tile-icon">{ICONS["projects"]}</span><span>Project ({proj_count})</span></a>'
        f'<a href="{e(url_for(tab="hosts"))}" class="quick-tile"><span class="quick-tile-icon">{ICONS["hosts"]}</span><span>VPS / Hosting ({host_count})</span></a>'
        f'<a href="{e(url_for(tab="domains"))}" class="quick-tile"><span class="quick-tile-icon">{ICONS["domains"]}</span><span>Domain ({domain_count})</span></a>'
        f'<button type="button" class="quick-tile theme-toggle"><span class="quick-tile-icon">{ICONS["moon"]}</span><span>Ganti Tema</span></button>'
        f'<a href="/" class="quick-tile"><span class="quick-tile-icon">{ICONS["globe_ext"]}</span><span>Website Utama</span></a>'
        f'<form method="post" action="{ROOT}">'
        f'<input type="hidden" name="csrf" value="{e(token)}">'
        '<input type="hidden" name="action" value="logout">'
        f'<button type="submit" class="quick-tile quick-tile-danger"><span class="quick-tile-icon">{ICONS["logout"]}</span><span>Keluar</span></button>'
        "</form>"
        "</div>"
        "</div>"
        "</dialog>"
    )

    editor_dialog = (
        '<dialog id="editor-dialog" class="mac-dialog mac-editor-dialog" closedby="any" aria-labelledby="editor-dialog-title">'
        '<div id="editor-dialog-body"></div>'
        "</dialog>"
    )

    body = (
        '<div class="mac-desktop">'
        '<div id="mac-window" class="mac-window">'
        '<div id="drawer-backdrop" class="drawer-backdrop" aria-hidden="true"></div>'
        f"{sidebar_html}"
        f'<div class="mac-main">{titlebar_html}<main class="mac-content">{content}</main></div>'
        "</div></div>"
        f"{mobile_dock}"
        f"{quick_menu_dialog}"
        f"{editor_dialog}"
    )
    return html_doc(f"{page_title} · NataSEO Monitor", body, include_script=True)


def app(env, respond):
    def reply(status, body="", headers=()):
        respond(
            status,
            [
                ("Content-Type", "text/html; charset=utf-8"),
                ("Cache-Control", "no-store"),
                ("X-Robots-Tag", "noindex, nofollow"),
                *headers,
            ],
        )
        return [body.encode("utf-8")]

    path_info = env.get("PATH_INFO", "")
    if path_info == ROOT + "/":
        qs = env.get("QUERY_STRING", "")
        dest = ROOT + ("?" + qs if qs else "")
        return reply("302 Found", headers=[("Location", dest)])
    if path_info != ROOT:
        return reply("404 Not Found", "Halaman tidak ditemukan.")

    password = os.getenv("MONITOR_PASSWORD", "")
    if not password:
        return reply("500 Internal Server Error", "MONITOR_PASSWORD belum diatur.")

    https = is_https(env)
    method = env.get("REQUEST_METHOD", "GET")
    params = parse_qs(env.get("QUERY_STRING", ""), keep_blank_values=True)

    if method == "POST":
        try:
            length = int(env.get("CONTENT_LENGTH") or 0)
        except ValueError:
            return reply("400 Bad Request", "Content-Length tidak valid.")
        if not 0 < length <= 65536:
            return reply("413 Payload Too Large", "Ukuran payload melebihi batas.")
        data = parse_qs(env["wsgi.input"].read(length).decode("utf-8"), keep_blank_values=True)
        action = data.get("action", ["save"])[0]

        if action == "login":
            user_in = data.get("username", [""])[0]
            pass_in = data.get("password", [""])[0]
            if hmac.compare_digest(user_in, expected_username()) and hmac.compare_digest(pass_in, password):
                exp = int(time.time()) + SESSION_TTL
                sess_val = sign_session(user_in, password, exp)
                return reply(
                    "303 See Other",
                    headers=[
                        ("Set-Cookie", cookie_header(sess_val, SESSION_TTL, https)),
                        ("Location", ROOT),
                    ],
                )
            time.sleep(0.4)
            return reply("303 See Other", headers=[("Location", url_for(error="auth"))])

        user, session_secret = get_auth_session(env, password)
        if not user:
            return reply("303 See Other", headers=[("Location", url_for(error="session"))])

        expected_csrf = csrf_token(session_secret, password)
        if not hmac.compare_digest(data.get("csrf", [""])[0].encode("utf-8"), expected_csrf.encode("utf-8")):
            return reply("403 Forbidden", "Token CSRF tidak valid.")

        if action == "logout":
            return reply(
                "303 See Other",
                headers=[
                    ("Set-Cookie", cookie_header("", 0, https)),
                    ("Location", url_for(msg="logout")),
                ],
            )

        return_tab = data.get("return_tab", ["overview"])[0]
        if return_tab not in ("overview", "projects", "hosts", "domains"):
            return_tab = "overview"

        with closing(connect()) as db:
            try:
                if action == "check_all":
                    count = run_checks(db, notify=True)
                    return reply("303 See Other", headers=[("Location", url_for(tab=return_tab, msg="checked_all", n=str(count)))])
                if action == "check_project":
                    check_project(db, data.get("id", [""])[0], notify=True)
                    return reply("303 See Other", headers=[("Location", url_for(tab=return_tab, msg="checked_one"))])
                if action == "check_host":
                    check_host(db, data.get("id", [""])[0], notify=True)
                    return reply("303 See Other", headers=[("Location", url_for(tab=return_tab, msg="checked_one"))])

                table = data.get("table", [""])[0]
                if table not in FIELDS:
                    raise ValueError("Kategori tidak dikenal.")
                dest_tab = data.get("return_tab", [table])[0]
                if dest_tab not in ("overview", "projects", "hosts", "domains"):
                    dest_tab = table
                with db:
                    if action == "delete":
                        delete_record(db, table, data["id"][0])
                        msg = "deleted"
                    else:
                        save(db, table, data)
                        msg = "saved"
                return reply("303 See Other", headers=[("Location", url_for(tab=dest_tab, msg=msg))])
            except (ValueError, KeyError, sqlite3.IntegrityError):
                return reply(
                    "400 Bad Request",
                    html_doc(
                        "Gagal Menyimpan · NataSEO Monitor",
                        '<main class="mac-login-wrap"><div class="mac-login-sheet"><h1>Gagal memproses data</h1>'
                        '<p class="muted">Periksa keunikan nama, format tanggal (YYYY-MM-DD), IP/hostname, atau URL publik HTTP/HTTPS.</p>'
                        f'<div style="margin-top:1rem">{link("Kembali ke Control Panel", cls="mac-btn", tab=return_tab)}</div></div></main>',
                    ),
                )

    if method != "GET":
        return reply("405 Method Not Allowed", "Metode tidak diizinkan.", headers=[("Allow", "GET, POST")])

    user, session_secret = get_auth_session(env, password)
    if not user:
        if params.get("modal", [""])[0] == "1":
            return reply("401 Unauthorized", "Sesi berakhir.")
        return reply(
            "200 OK",
            login_page(
                error_code=params.get("error", [""])[0],
                msg_code=params.get("msg", [""])[0],
            ),
        )

    token = csrf_token(session_secret, password)
    tab = params.get("tab", ["overview"])[0]
    if tab not in ("overview", "projects", "hosts", "domains"):
        tab = "overview"

    sys_info = system_health()
    q = params.get("q", [""])[0].strip()

    with closing(connect()) as db:
        try:
            if "edit" in params:
                edit_table = tab if tab in FIELDS else "projects"
                key = params["edit"][0]
                ret_tab = params.get("return_tab", [edit_table])[0]
                is_modal = params.get("modal", [""])[0] == "1"
                content = edit_view(db, edit_table, key, token, return_tab=ret_tab, is_modal=is_modal)
                if is_modal:
                    return reply("200 OK", content)
                active_tab = edit_table
                page_title = f'{"Edit" if key else "Tambah"} {LABEL[edit_table]}'
            elif tab == "overview":
                content = overview_view(db, token, params, sys_info)
                active_tab = "overview"
                page_title = "Ringkasan Kesehatan"
            else:
                content = list_view(db, tab, token, params)
                active_tab = tab
                page_title = LABEL[tab]
        except (ValueError, KeyError, sqlite3.IntegrityError):
            if params.get("modal", [""])[0] == "1":
                return reply(
                    "404 Not Found",
                    '<div class="mac-dialog-head"><h2 id="editor-dialog-title">Data Tidak Ditemukan</h2>'
                    f'<button type="button" class="mac-btn mac-btn-ghost icon-btn" data-close-dialog aria-label="Tutup">{ICONS["close"]}</button></div>'
                    '<div class="mac-dialog-body"><p class="modal-state">Data sudah dihapus atau tidak valid.</p>'
                    '<button type="button" class="mac-btn mac-btn-secondary" data-close-dialog>Tutup</button></div>',
                )
            return reply(
                "400 Bad Request",
                html_doc(
                    "Permintaan Tidak Valid · NataSEO Monitor",
                    '<main class="mac-login-wrap"><div class="mac-login-sheet"><h1>Data tidak ditemukan atau tidak valid</h1>'
                    f'<div style="margin-top:1rem">{link("Kembali ke Ringkasan", cls="mac-btn", tab="overview")}</div></div></main>',
                ),
            )

        html = shell_page(db, active_tab, page_title, content, token, sys_info, q=q)

    return reply("200 OK", html)


if __name__ == "__main__":
    if not os.getenv("MONITOR_PASSWORD"):
        raise SystemExit("Isi MONITOR_PASSWORD terlebih dahulu.")
    with make_server("127.0.0.1", 8765, app) as server:
        server.serve_forever()
