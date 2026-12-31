#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
abook NFO Generator
============================
Linux  |  Python 3.8+

Install:  run ./install.sh
Usage:    launch from the application menu, terminal, or file-manager right-click menu
"""

from __future__ import print_function, unicode_literals
import sys, os, re, json, threading, ssl, logging, subprocess, hashlib, tempfile, time, uuid, mimetypes
import glob
import shutil
import xml.etree.ElementTree as ET
from collections import deque
from functools import lru_cache
from logging.handlers import RotatingFileHandler
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from hmac import compare_digest
from secrets import token_urlsafe

# Shared display title for the main window and application header.
APP_TITLE = "Abook DNXS Upload Poster v2.01"
IS_WINDOWS = sys.platform == "win32"
try:
    import queue as queue_mod
except ImportError:
    import Queue as queue_mod

PY3 = sys.version_info[0] >= 3
if PY3:
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog, ttk
    from urllib.parse import quote, urlencode, unquote, urlsplit, parse_qs
    import urllib.request as urllib_req
    text_type = str
else:
    import Tkinter as tk
    import tkFileDialog as filedialog
    import tkMessageBox as messagebox
    import tkSimpleDialog as simpledialog
    import ttk
    from urllib import quote, urlencode, unquote
    from urlparse import urlsplit
    import urllib2 as urllib_req
    text_type = unicode  # noqa

# ── optional packages ──────────────────────────────────────────────────────
try:
    import requests
    try:
        from requests.packages.urllib3.exceptions import InsecureRequestWarning
        requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
    except Exception:
        pass
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

try:
    from mutagen import File as MutagenFile
    HAS_MUTAGEN = True
except ImportError:
    HAS_MUTAGEN = False

try:
    import selenium
    HAS_SELENIUM = True
except ImportError:
    HAS_SELENIUM = False

try:
    import webview
    HAS_WEBVIEW = True
except ImportError:
    HAS_WEBVIEW = False

try:
    from PIL import Image, ImageTk
    import io as _io
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ── optional theme engines ─────────────────────────────────────────────────
try:
    import ttkbootstrap
    HAS_TTKBOOTSTRAP = True
except ImportError:
    HAS_TTKBOOTSTRAP = False

try:
    import ttkthemes
    HAS_TTKTHEMES = True
except ImportError:
    HAS_TTKTHEMES = False

try:
    import sv_ttk
    HAS_SV_TTK = True
except ImportError:
    HAS_SV_TTK = False

# ── colours ────────────────────────────────────────────────────────────────
# These bindings are updated in place when the user selects a theme so all
# existing widget builders pick up the active palette without code changes.
DARK        = "#1a1a2e"
PANEL       = "#16213e"
ACCENT      = "#e94560"
ACCENT2     = "#0f3460"
FG          = "#eaeaea"
MUTED       = "#7a7ca0"
EBGC        = "#0d1b2a"
GREEN       = "#4ecca3"
WHITE       = "#ffffff"
YELLOW      = "#f0c040"
SUBTLE_BTN  = "#1a2a3e"
MUTED_BTN   = "#333355"
PRIMARY_BTN = "#1d3a5e"
COVER_BTN   = "#2a1a4e"
ERR         = "#cc4444"

DEFAULT_PALETTE = {
    "DARK": DARK, "PANEL": PANEL, "ACCENT": ACCENT, "ACCENT2": ACCENT2,
    "FG": FG, "MUTED": MUTED, "EBGC": EBGC, "GREEN": GREEN,
    "WHITE": WHITE, "YELLOW": YELLOW, "SUBTLE_BTN": SUBTLE_BTN,
    "MUTED_BTN": MUTED_BTN, "PRIMARY_BTN": PRIMARY_BTN,
    "COVER_BTN": COVER_BTN, "ERR": ERR,
}

AUDIO_EXTS = {".mp3",".m4b",".m4a",".aax",".aa",".flac",".ogg",".wav",".wma"}
MATCHING_NZB_DIR = os.path.expanduser("~/NZB")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 6.1; WOW64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/109.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# Linux-standard per-user data locations.
def _xdg_dir(env_name, fallback_parts):
    value = os.environ.get(env_name, "").strip()
    if value:
        return os.path.expanduser(value)
    return os.path.join(os.path.expanduser("~"), *fallback_parts)

if IS_WINDOWS:
    CONFIG_DIR = os.path.join(_xdg_dir("LOCALAPPDATA", ("AppData", "Local")), "AbookDNXS")
else:
    CONFIG_DIR = os.path.join(_xdg_dir("XDG_CONFIG_HOME", (".config",)), "abook")
API_UPLOAD_KEY_FILE = os.path.join(CONFIG_DIR, "api_upload_key")
API_BOARDS_FILE = os.path.join(CONFIG_DIR, "api-boards.json")
INITIAL_SETUP_FILE = os.path.join(CONFIG_DIR, "initial-setup.json")
LOG_DIR = os.path.join(CONFIG_DIR if IS_WINDOWS else os.path.dirname(os.path.abspath(__file__)), "log")
for _directory in (CONFIG_DIR, LOG_DIR):
    try:
        if not os.path.isdir(_directory):
            os.makedirs(_directory)
    except Exception:
        pass

LOG_FILE = os.path.join(LOG_DIR, "abook.log")
try:
    _log_handler = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024,
                                       backupCount=5, encoding="utf-8")
    os.chmod(LOG_FILE, 0o600)
    _log_handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(threadName)s] %(name)s %(filename)s:%(lineno)d %(message)s"))
    LOG = logging.getLogger("abook")
    LOG.setLevel(logging.DEBUG)
    LOG.addHandler(_log_handler)
    LOG.propagate = False
    LOG.info("Logging initialized: path=%s version=%s python=%s argv=%r",
             LOG_FILE, "1.3.11", sys.version.split()[0], sys.argv)
except Exception as _log_setup_error:
    logging.basicConfig(level=logging.DEBUG,
                        format="%(asctime)s %(levelname)s %(message)s")
    LOG = logging.getLogger("abook")
    LOG.exception("Could not initialize file logger at %s: %s", LOG_FILE, _log_setup_error)

CATBOX_API_URL = "https://catbox.moe/user/api.php"
CATBOX_USERHASH = os.environ.get("ABOOK_CATBOX_USERHASH", "").strip()


# ══════════════════════════════════════════════════════════════════════════
#  HTTP helpers
# ══════════════════════════════════════════════════════════════════════════
def _ssl(insecure=False):
    """Build a TLS context; insecure mode is a Windows 7 compatibility fallback."""
    if not insecure:
        try:
            return ssl.create_default_context()
        except AttributeError:
            pass
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS)
    except AttributeError:
        ctx = ssl.create_default_context()
    if insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        ctx.set_ciphers("DEFAULT:!aNULL:!eNULL")
    except Exception:
        pass
    return ctx


def _requests_call(method, url, **kwargs):
    """Use verified TLS first, then a logged legacy fallback for old Windows 7."""
    LOG.debug("HTTP request start: method=%s url=%s timeout=%s", getattr(method, "__name__", "request"), url, kwargs.get("timeout"))
    try:
        response = method(url, verify=True, **kwargs)
        LOG.debug("HTTP response: method=%s url=%s status=%s bytes=%s", getattr(method, "__name__", "request"), url, getattr(response, "status_code", "?"), len(getattr(response, "content", b"")))
        return response
    except Exception as e:
        ssl_error = False
        try:
            ssl_error = isinstance(e, requests.exceptions.SSLError)
        except Exception:
            pass
        if not ssl_error:
            raise
        LOG.warning("Verified TLS failed for %s; using Windows 7 fallback: %s", url, e)
        return method(url, verify=False, **kwargs)


def _urllib_open(req, timeout):
    """Open with certificate verification, retrying insecurely only for TLS errors."""
    last_error = None
    for insecure in (False, True):
        try:
            ctx = _ssl(insecure=insecure)
            if insecure:
                LOG.warning("Using Windows 7 TLS fallback for %s", getattr(req, "full_url", req))
            if PY3:
                opener = urllib_req.build_opener(urllib_req.HTTPSHandler(context=ctx))
                return opener.open(req, timeout=timeout)
            return urllib_req.urlopen(req, timeout=timeout, context=ctx)
        except Exception as e:
            last_error = e
            if insecure:
                break
            # Retry only errors likely caused by certificate/TLS support.
            text = text_type(e).lower()
            if not any(x in text for x in ("ssl", "certificate", "tls", "handshake")):
                break
    raise last_error


def http_get(url, timeout=20, extra_headers=None):
    """Return (text, error)."""
    LOG.debug("http_get start: url=%s timeout=%s", url, timeout)
    hdrs = dict(HEADERS)
    if extra_headers:
        hdrs.update(extra_headers)
    if HAS_REQUESTS:
        try:
            r = _requests_call(requests.get, url, headers=hdrs, timeout=timeout,
                               allow_redirects=True)
            r.encoding = r.apparent_encoding or "utf-8"
            if r.status_code == 200:
                LOG.debug("http_get success: url=%s chars=%s", url, len(r.text))
                return r.text, ""
            LOG.warning("http_get HTTP error: url=%s status=%s", url, r.status_code)
            return "", "HTTP {0}: {1}".format(r.status_code, r.text[:120])
        except Exception as e:
            LOG.exception("GET failed: %s", url)
            return "", "requests: " + text_type(e)
    try:
        req = urllib_req.Request(url)
        for k, v in hdrs.items():
            req.add_header(k, v)
        r = _urllib_open(req, timeout)
        try:
            raw = r.read()
        finally:
            try: r.close()
            except Exception: pass
        try:
            return raw.decode("utf-8"), ""
        except Exception:
            return raw.decode("latin-1", "replace"), ""
    except Exception as e:
        LOG.exception("urllib GET failed: %s", url)
        return "", text_type(e)


def http_get_bytes(url, timeout=15):
    """Return (bytes, error)."""
    LOG.debug("http_get_bytes start: url=%s timeout=%s", url, timeout)
    if HAS_REQUESTS:
        try:
            r = _requests_call(requests.get, url, headers=HEADERS, timeout=timeout,
                               allow_redirects=True)
            if r.status_code != 200:
                return b"", "HTTP {0}".format(r.status_code)
            return r.content, ""
        except Exception as e:
            LOG.exception("Binary GET failed: %s", url)
            return b"", text_type(e)
    try:
        req = urllib_req.Request(url)
        for k, v in HEADERS.items():
            req.add_header(k, v)
        r = _urllib_open(req, timeout)
        try:
            return r.read(), ""
        finally:
            try: r.close()
            except Exception: pass
    except Exception as e:
        LOG.exception("urllib binary GET failed: %s", url)
        return b"", text_type(e)


def http_post_json(url, payload_dict, extra_headers=None, timeout=20, json_body=False):
    """POST form or JSON data and return response text plus a safe error.

    Args:
        url: HTTP endpoint receiving the request.
        payload_dict: Form fields or JSON-compatible request body.
        extra_headers: Optional request headers that override shared defaults.
        timeout: Maximum request duration in seconds.
        json_body: Encode payload as JSON instead of URL-encoded form data.

    Returns:
        A pair of (response text, error message).
    """
    LOG.debug("http_post_json start: url=%s timeout=%s fields=%s", url, timeout, sorted(payload_dict.keys()))
    hdrs = dict(HEADERS)
    if extra_headers:
        hdrs.update(extra_headers)
    if HAS_REQUESTS:
        try:
            post_kwargs = {"json": payload_dict} if json_body else {"data": payload_dict}
            r = _requests_call(requests.post, url, headers=hdrs, timeout=timeout,
                               allow_redirects=True, **post_kwargs)
            if r.status_code < 200 or r.status_code >= 300:
                return "", "HTTP {0}: {1}".format(r.status_code, r.text[:120])
            return r.text, ""
        except Exception as e:
            LOG.exception("POST failed: %s", url)
            return "", text_type(e)
    try:
        if json_body:
            data = json.dumps(payload_dict).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        elif PY3:
            data = urlencode(payload_dict).encode("utf-8")
        else:
            data = urlencode({k: v.encode("utf-8") if isinstance(v, text_type) else v
                              for k, v in payload_dict.items()})
        req = urllib_req.Request(url, data=data)
        for k, v in hdrs.items():
            req.add_header(k, v)
        r = _urllib_open(req, timeout)
        try:
            raw = r.read()
        finally:
            try: r.close()
            except Exception: pass
        return raw.decode("utf-8", "replace"), ""
    except Exception as e:
        LOG.exception("urllib POST failed: %s", url)
        return "", text_type(e)


# ══════════════════════════════════════════════════════════════════════════
#  Catbox image upload
# ══════════════════════════════════════════════════════════════════════════
def catbox_upload_bytes(image_bytes, filename="cover-image"):
    """Upload image bytes to Catbox and return its direct public URL.

    Args:
        image_bytes: Image file contents to upload.
        filename: Original image name used to preserve its file extension.

    Returns:
        A pair of (Catbox URL, safe error message).
    """
    if not image_bytes:
        return "", "No image data was available to upload"
    clean_name = os.path.basename(filename or "cover-image").replace('"', "_")
    clean_name = re.sub(r"[\r\n]", "_", clean_name) or "cover-image"
    content_type = mimetypes.guess_type(clean_name)[0]
    if content_type is None and HAS_PIL:
        # Providers such as Google Books serve images from extensionless URLs.
        try:
            with Image.open(_io.BytesIO(image_bytes)) as image:
                content_type = Image.MIME.get(image.format)
        except OSError:
            pass
        extension = mimetypes.guess_extension(content_type) if content_type else None
        if extension:
            clean_name += extension
    content_type = content_type or "application/octet-stream"
    fields = {"reqtype": "fileupload"}
    if CATBOX_USERHASH:
        fields["userhash"] = CATBOX_USERHASH
    LOG.info("Catbox upload started: filename=%s bytes=%s", clean_name, len(image_bytes))
    if HAS_REQUESTS:
        try:
            response = _requests_call(
                requests.post, CATBOX_API_URL, data=fields,
                files={"fileToUpload": (clean_name, image_bytes, content_type)},
                headers={"User-Agent": HEADERS["User-Agent"]}, timeout=120,
                allow_redirects=True)
            if response.status_code != 200:
                return "", "HTTP {0}: {1}".format(response.status_code, response.text[:300])
            result = response.text.strip()
        except Exception as exc:
            LOG.exception("Catbox upload request failed")
            return "", text_type(exc)
    else:
        # Keep multipart uploads available when optional requests is absent.
        boundary = "----AbookCatbox" + uuid.uuid4().hex
        chunks = []
        for key, value in fields.items():
            chunks.extend([
                ("--" + boundary + "\r\n").encode("ascii"),
                ('Content-Disposition: form-data; name="{0}"\r\n\r\n'.format(key)).encode("ascii"),
                text_type(value).encode("utf-8"), b"\r\n",
            ])
        chunks.extend([
            ("--" + boundary + "\r\n").encode("ascii"),
            ('Content-Disposition: form-data; name="fileToUpload"; filename="{0}"\r\n'.format(clean_name)).encode("utf-8"),
            ("Content-Type: {0}\r\n\r\n".format(content_type)).encode("ascii"),
            image_bytes, b"\r\n", ("--" + boundary + "--\r\n").encode("ascii"),
        ])
        request = urllib_req.Request(CATBOX_API_URL, data=b"".join(chunks))
        request.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
        request.add_header("User-Agent", HEADERS["User-Agent"])
        try:
            connection = _urllib_open(request, 120)
            try:
                result = connection.read().decode("utf-8", "replace").strip()
            finally:
                connection.close()
        except Exception as exc:
            LOG.exception("Catbox upload request failed")
            return "", text_type(exc)
    if re.match(r"^https://files\.catbox\.moe/[A-Za-z0-9._-]+$", result):
        LOG.info("Catbox upload succeeded: url=%s", result)
        return result, ""
    LOG.warning("Catbox rejected upload or returned invalid URL: response=%s", result[:300])
    return "", "Catbox returned: " + (result[:300] or "empty response")




# ═══════════════════════════════════════════════════════════════════════════
#  SMF forum posting (abook.link)
# ═══════════════════════════════════════════════════════════════════════════
FORUM_HOME = "https://abook.link/"
FORUM_API_TOKEN_URL = FORUM_HOME + "api/token"
FORUM_API_FORMAT_URL = FORUM_HOME + "api/abook/releases/format"
_FORUM_API_TOKEN_CACHE = {"token": "", "username": "", "last_used": 0.0}
_FORUM_API_TOKEN_LOCK = threading.Lock()
_FORUM_API_PENDING_KEYS = {}
_FORUM_API_PENDING_LOCK = threading.Lock()
SMF_BASE = "https://abook.link/book/index.php"  # Legacy-only helpers; new posting uses the SPA.

# Legacy SMF board IDs now resolve to the forum's current /t/{slug} routes.
LEGACY_BOARD_SLUGS = {
    4: "fantasy-paranormal-urban-fantasy-4",
    7: "science-fiction-7",
    8: "horror-8",
    9: "crime-mystery-thriller-9",
    10: "classics-10",
    11: "historical-fiction-11",
    12: "kids-children-12",
    13: "general-fiction-13",
    14: "non-fiction-14",
    15: "erotic-15",
    18: "test-area-18",
    19: "humor-comedy-19",
    20: "romance-20",
    21: "requests-21",
    22: "foreign-22",
    23: "westerns-23",
    26: "religion-26",
    27: "the-great-courses-education-27",
    28: "self-help-28",
    29: "nature-science-29",
    30: "sports-games-30",
    31: "technology-31",
    32: "biography-memoir-32",
    33: "current-affairs-politics-33",
    34: "history-34",
    35: "true-crime-35",
    36: "philosophy-36",
    37: "business-finance-37",
    38: "arts-music-literature-38",
    42: "steampunk-dystopian-post-apocalyptic-42",
    43: "action-adventure-43",
    44: "drama-44",
    45: "megaposts-45",
    47: "other-stuff-47",
    49: "chick-lit-49",
    50: "seriescollections-50",
    64: "pseudosciencemetaphysicalconspiracyunexplained-64",
}

def _smf_error_text(html):
    """Extract the human-readable error message SMF rendered in a page, or None.

    SMF 2.0 shows login failures inside ``#fatal_error`` / ``.windowbg``
    containers; the dsv1 theme prints credential errors as
    ``<p class="error">Password incorrect</p>``. The login-security mod
    prints its flood message in those containers too.
    Returns the first non-empty text found, with markup stripped."""
    if not html:
        return None
    for pattern in (r'<div id="fatal_error"[^>]*>(.*?)</div>',
                    r'<p class="error"[^>]*>(.*?)</p>',
                    r'<(?:div|span|p|td)\s+class="[^"]*\berror\b[^"]*"[^>]*>(.*?)</(?:div|span|p|td)>',
                    r'<div class="windowbg"[^>]*>(.*?)</div>',
                    r'<div class="error"[^>]*>(.*?)</div>'):
        m = re.search(pattern, html, re.S | re.I)
        if m:
            text = re.sub(r"<[^>]+>", " ", m.group(1))
            text = re.sub(r"&\w+;", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                return text
    return None


def _smf_login(username, password):
    """Login to SMF forum. Returns (requests.Session, error_str).

    The error string carries the forum's own message (e.g. the
    login-security flood notice) when SMF renders one, instead of raw HTML."""
    LOG.info("SMF login starting: username=%s requests_available=%s", username, HAS_REQUESTS)
    if not HAS_REQUESTS:
        LOG.error("SMF login aborted: requests library unavailable")
        return None, "requests library not available"
    s = requests.Session()
    s.headers.update({"User-Agent": HEADERS["User-Agent"]})
    try:
        r = s.get(SMF_BASE + "?action=login", timeout=20)
    except Exception as e:
        LOG.exception("SMF login page request failed")
        return None, "GET login page failed: " + text_type(e)
    salt = ""
    m = re.search(r"hashLoginPassword\(this, '([0-9a-f]{32})'\)", r.text)
    if m:
        salt = m.group(1)
    else:
        LOG.error("SMF login page did not contain expected hash salt: status=%s url=%s", r.status_code, r.url)
        return None, "Could not extract login salt"
    tok_name = ""
    m2 = re.search(r'<input type="hidden" name="([a-f0-9]+)" value="([0-9a-f]{32})"', r.text)
    if m2:
        tok_name = m2.group(1)
    inner = hashlib.sha1((username.lower() + password).encode("utf-8")).hexdigest()
    hp = hashlib.sha1((inner + salt).encode("utf-8")).hexdigest()
    data = {"user": username, "passwrd": "", "cookielength": "60", "hash_passwrd": hp, tok_name: salt}
    try:
        r2 = s.post(SMF_BASE + "?action=login2", data=data, timeout=20, allow_redirects=False)
    except Exception as e:
        LOG.exception("SMF login submission failed")
        return None, "POST login2 failed: " + text_type(e)
    loc = r2.headers.get("Location")
    if not loc:
        msg = _smf_error_text(r2.text)
        if msg:
            LOG.warning("SMF rejected login: status=%s message=%s", r2.status_code, msg)
            return None, "SMF login rejected: " + msg
        LOG.warning("SMF login response had no redirect: status=%s response_chars=%s", r2.status_code, len(r2.text))
        return None, "Login failed (no redirect): " + r2.text[:200]
    try:
        s.get(loc if loc.startswith("http") else SMF_BASE + loc, timeout=20)
    except Exception as e:
        LOG.exception("SMF login redirect request failed")
        return None, "Login redirect failed: " + text_type(e)
    # Verify login
    try:
        r3 = s.get(SMF_BASE, timeout=20)
        if "action=logout" not in r3.text:
            msg = _smf_error_text(r3.text)
            if msg:
                LOG.warning("SMF login verification rejected session: message=%s", msg)
                return None, "SMF login rejected: " + msg
            LOG.warning("SMF login verification did not find logout link: status=%s", r3.status_code)
            return None, "Login verification failed"
    except Exception:
        LOG.exception("SMF login verification request failed; retaining redirect session")
    LOG.info("SMF login succeeded: username=%s cookie_count=%s", username, len(s.cookies))
    return s, ""


def _cookies_path():
    """Path of the cached SMF session cookie jar (Netscape format)."""
    return os.path.join(CONFIG_DIR, "session_cookies.txt")


def _save_session_cookies(session, username):
    """Persist an authenticated SMF session's cookies to disk with 0600 perms.

    Stored per-username in a Netscape-format jar so later clicks can reuse
    the session without another login2 POST. The username is recorded as a
    comment line so a cached session is never replayed for a different
    account."""
    if not HAS_REQUESTS:
        return
    try:
        import http.cookiejar as cookiejar_mod
    except ImportError:
        import cookielib as cookiejar_mod
    try:
        jar = cookiejar_mod.MozillaCookieJar(_cookies_path())
        for cookie in session.cookies:
            jar.set_cookie(cookie)
        jar.save(ignore_discard=True, ignore_expires=True)
        # The username tag must trail the Netscape magic header, so append it.
        with open(_cookies_path(), "a") as fh:
            fh.write("# Username: " + username + "\n")
        os.chmod(_cookies_path(), 0o600)
    except Exception:
        LOG.exception("Could not save session cookies")


def _load_session_cookies(username):
    """Load a saved authenticated SMF session for the given user, or None.

    Returns a requests.Session pre-populated with the cached cookies when a
    jar exists for this exact username, otherwise None. Loading failures
    (missing file, corrupt jar, wrong account) all yield None so callers fall
    back to a fresh login."""
    if not HAS_REQUESTS:
        return None
    try:
        import http.cookiejar as cookiejar_mod
    except ImportError:
        import cookielib as cookiejar_mod
    path = _cookies_path()
    if not os.path.isfile(path):
        return None
    stored_user = ""
    try:
        with open(path) as fh:
            for line in fh:
                if line.startswith("# Username: "):
                    stored_user = line[len("# Username: "):].strip()
                    break
    except Exception:
        return None
    if stored_user != username:
        return None
    try:
        jar = cookiejar_mod.MozillaCookieJar(path)
        jar.load(ignore_discard=True, ignore_expires=True)
    except Exception:
        return None
    if not list(jar):
        return None
    s = requests.Session()
    s.headers.update(HEADERS)
    for cookie in jar:
        s.cookies.set_cookie(cookie)
    return s


def _get_or_create_session(username, password):
    """Return a working authenticated SMF session, reusing cached cookies.

    When a saved cookie jar still authenticates (GET shows the logout link)
    it is reused and no login2 POST happens. Otherwise a fresh ``_smf_login``
    runs and its cookies are persisted so subsequent clicks skip login
    entirely. Returns (session, error_str); error_str is empty on success."""
    LOG.debug("Resolving SMF session: username=%s", username)
    cached = _load_session_cookies(username)
    if cached is not None:
        valid = True
        try:
            r = cached.get(SMF_BASE, timeout=20)
            valid = "action=logout" in r.text
        except Exception:
            valid = True
        if valid:
            LOG.info("Using cached SMF session: username=%s", username)
            return cached, ""
        LOG.info("Cached SMF session expired or unauthenticated: username=%s", username)
    session, err = _smf_login(username, password)
    if not err:
        _save_session_cookies(session, username)
    else:
        LOG.warning("Could not create SMF session: %s", err)
    return session, err


def _browser_binary(kind):
    """Return path of the browser binary for a kind, or None if not found."""
    cands = {
        "chromium": ("/usr/bin/chromium", "/usr/bin/chromium-browser"),
        "chrome": ("/usr/bin/google-chrome", "/usr/bin/google-chrome-stable"),
        "firefox": ("/usr/bin/firefox", "/usr/bin/firefox-esr"),
        "edge": ("/usr/bin/microsoft-edge", "/opt/microsoft/msedge/microsoft-edge"),
        "brave": ("/usr/bin/brave-browser", "/usr/bin/brave"),
        "vivaldi": ("/usr/bin/vivaldi", "/usr/bin/vivaldi-stable"),
    }
    for c in cands.get(kind, ()):
        if os.path.exists(c):
            return c
    return None


def _desktop_id_to_kind(desktop_id):
    """Map an xdg .desktop id to a browser kind string, or None if unknown."""
    d = (desktop_id or "").lower()
    if "vivaldi" in d:
        return "vivaldi"
    if "firefox" in d:
        return "firefox"
    if "chromium" in d:
        return "chromium"
    if "google-chrome" in d or d.startswith("chrome"):
        return "chrome"
    if "edge" in d:
        return "edge"
    if "brave" in d:
        return "brave"
    return None


def _desktop_is_flatpak(desktop_id):
    """Return True if the default-browser .desktop launches via flatpak or snap."""
    desktop = os.path.join(os.environ.get("XDG_DATA_HOME",
                           os.path.expanduser("~/.local/share")), "applications", desktop_id)
    if not os.path.exists(desktop):
        for base in ("/usr/share/applications", "/usr/local/share/applications",
                     "/var/lib/flatpak/exports/share/applications"):
            cand = os.path.join(base, desktop_id)
            if os.path.exists(cand):
                desktop = cand
                break
    try:
        with open(desktop) as f:
            exec_line = "\n".join(l for l in f if l.startswith("Exec="))
        if "flatpak run" in exec_line or "snap run" in exec_line:
            return True
    except Exception:
        pass
    return False


def _detect_browser_kind(force="auto"):
    """Resolve which browser engine to use.

    ``force`` may be a kind from BROWSER_KINDS or "auto". Returns a dict
    with keys kind/flatpak/binary. Falls back to the embedded webview when
    the default browser is unknown, a flatpak/snap, or undetectable."""
    force = (force or "auto").strip().lower()
    if force == "pywebview":
        force = "webview"
    if force not in ("auto", "chromium", "chrome", "firefox", "edge",
                     "brave", "vivaldi", "webview", "clipboard"):
        force = "auto"
    if force != "auto":
        return {"kind": force, "flatpak": False, "binary": _browser_binary(force)}
    if IS_WINDOWS:
        return {"kind": "webview", "flatpak": False, "binary": None}
    # Auto-detect via xdg-settings
    try:
        out = subprocess.check_output(["xdg-settings", "get", "default-web-browser"],
                                      stderr=subprocess.DEVNULL, timeout=10).decode().strip()
    except Exception:
        out = ""
    kind = _desktop_id_to_kind(out)
    flatpak = _desktop_is_flatpak(out) if out else False
    if kind and not flatpak:
        return {"kind": kind, "flatpak": False, "binary": _browser_binary(kind)}
    if kind and flatpak:
        # Flatpak/snap browsers can't be driven by Selenium; use embedded webview.
        return {"kind": "webview", "flatpak": True, "binary": None}
    return {"kind": "webview", "flatpak": False, "binary": None}


def _webview_available():
    """Check for the embedded browser package and the Windows WebView2 runtime."""
    if not HAS_WEBVIEW or not IS_WINDOWS:
        return HAS_WEBVIEW
    import winreg

    path = r"Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for hive, access in ((winreg.HKEY_CURRENT_USER, winreg.KEY_READ),
                         (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_READ | winreg.KEY_WOW64_32KEY)):
        try:
            with winreg.OpenKey(hive, path, 0, access) as key:
                version, _ = winreg.QueryValueEx(key, "pv")
                if version and version != "0.0.0.0":
                    return True
        except OSError:
            continue
    return False


def _resolve_browser_choice(choice):
    """Resolve a configured browser value to an effective engine choice.

    Accepts ``pywebview`` as an alias for ``webview`` (common misconfig).
    A configured "webview" downgrades to "auto" when the embedded browser's
    runtime (pywebview / WebKitGTK) is unavailable, so the real-browser
    engine or clipboard fallback is used instead of failing outright."""
    choice = (choice or "auto").strip().lower()
    if choice == "pywebview":
        choice = "webview"
    if choice == "webview" and not HAS_WEBVIEW:
        return "auto"
    return choice


def _inject_cookies_and_fill(driver, session, compose_url, subject, body):
    """Load the compose page with the session cookies and pre-fill the fields."""
    driver.get(SMF_BASE)
    for c in session.cookies:
        cookie = {"name": c.name, "value": c.value,
                  "domain": c.domain or "abook.link",
                  "path": c.path or "/"}
        driver.add_cookie(cookie)
    driver.get(compose_url)
    wait = WebDriverWait(driver, 30)
    subj = wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, "input[name=subject]")))
    msg = driver.find_element(By.CSS_SELECTOR, "textarea[name=message]")
    driver.execute_script("arguments[0].value = arguments[1]", subj, subject)
    driver.execute_script("arguments[0].value = arguments[1]", msg, body)
    driver.execute_script("arguments[0].focus()", subj)


def _open_compose_browser(kind, session, board_url, subject, body):
    """Open the SMF compose page in the user's real browser, logged in.

    ``kind`` is a Selenium-capable browser kind. Injects session cookies,
    navigates to the new-topic form for ``board_url``, pre-fills subject and
    message, then stops so the user can use SMF's Preview/Post buttons.
    Returns (driver, error_str); the driver is left running."""
    LOG.info("Opening compose page with Selenium: browser=%s board=%s subject_chars=%s body_chars=%s", kind, board_url, len(subject), len(body))
    if not HAS_SELENIUM:
        LOG.error("Selenium compose unavailable: selenium package missing")
        return None, "selenium is not installed (pip install selenium)"
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    m = re.search(r"[?&;]board=(\d+)\.0", board_url)
    if not m:
        return None, "Could not extract board number from URL: " + board_url
    compose_url = SMF_BASE + "?action=post;board=" + m.group(1) + ".0"
    driver = None
    try:
        if kind == "firefox":
            from selenium.webdriver.firefox.options import Options as FFOptions
            driver = webdriver.Firefox(options=FFOptions())
        elif kind == "edge":
            from selenium.webdriver.edge.options import Options as EDOptions
            opts = EDOptions()
            binary = _browser_binary("edge")
            if binary:
                opts.binary_location = binary
            driver = webdriver.Edge(options=opts)
        else:
            opts = Options()
            binary = _browser_binary(kind)
            if binary:
                opts.binary_location = binary
            if kind in ("brave", "vivaldi"):
                opts.add_argument("--no-sandbox")
            driver = webdriver.Chrome(options=opts)
        _inject_cookies_and_fill(driver, session, compose_url, subject, body)
        return driver, ""
    except Exception as e:
        LOG.exception("Selenium compose flow failed: browser=%s board=%s", kind, board_url)
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass
        return None, "Could not open compose page in browser: " + text_type(e)


def _compose_url_for_board(board_url):
    """Resolve a configured board URL to the current board page route.

    Args:
        board_url: Current forum route or a legacy SMF board URL.

    Returns:
        The current ``/t/{slug}`` page URL, or None for unknown boards.
    """
    if not board_url:
        return None
    current_route = re.match(
        r"^(?:https?://(?:www\.)?abook\.link)?(/t/[a-z0-9-]+)/?$",
        board_url.strip(), re.I)
    if current_route:
        return FORUM_HOME.rstrip("/") + current_route.group(1)
    m = re.search(r"[?&;]board=(\d+)\.0", board_url)
    if not m:
        return None
    slug = LEGACY_BOARD_SLUGS.get(int(m.group(1)))
    if not slug:
        return None
    return FORUM_HOME + "t/" + slug


def _open_compose_webview(board_url, subject, body, username, password):
    """Open the compose page in an embedded pywebview mini-browser.

    Runs as a subprocess so pywebview's own GUI loop doesn't clash with Tk.
    The webview opens the current abook.link app, signs in with the given
    credentials, and prefills the modern new-topic composer.
    Returns (True, "") on spawn, or (False, error)."""
    LOG.info("Opening embedded compose browser: board=%s subject_chars=%s body_chars=%s", board_url, len(subject), len(body))
    if not HAS_WEBVIEW:
        LOG.error("Embedded compose browser unavailable: pywebview package missing")
        return False, "pywebview is not installed (pip install pywebview)"
    compose_url = _compose_url_for_board(board_url)
    if not compose_url:
        return False, "Could not extract board number from URL: " + board_url
    cfg = {"login_url": FORUM_HOME, "compose_url": compose_url,
           "subject": subject, "body": body, "username": username,
           "password": password}
    fd, path = tempfile.mkstemp(prefix="abook_webview_", suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(cfg, f)
        devnull = os.open(os.devnull, os.O_RDWR)
        try:
            command = [sys.executable]
            if IS_WINDOWS:
                command.append("-I")
            command.extend((os.path.abspath(__file__), "--compose-webview", path))
            subprocess.Popen(command, stdin=devnull, stdout=devnull, stderr=devnull,
                             start_new_session=not IS_WINDOWS, close_fds=True)
        finally:
            os.close(devnull)
    except Exception as e:
        LOG.exception("Could not launch embedded compose browser")
        try:
            os.remove(path)
        except Exception:
            pass
        return False, "Could not launch embedded browser: " + text_type(e)
    return True, ""


def _run_compose_webview(cfg_path):
    """Open modern forum UI, sign in, and prefill its new-topic composer.

    The current site uses a JavaScript login dialog and a modal composer. The
    function leaves the final Post Discussion action for the user to review.
    """
    LOG.info("Embedded browser subprocess starting: config=%s", cfg_path)
    import webview as _wv
    with open(cfg_path) as f:
        cfg = json.load(f)
    try:
        os.remove(cfg_path)
    except Exception:
        LOG.exception("Could not remove temporary compose config")
    username = cfg.get("username", "")
    password = cfg.get("password", "")
    login_url = cfg.get("login_url", FORUM_HOME)
    compose_url = cfg.get("compose_url", FORUM_HOME)
    subject = cfg.get("subject", "")
    body = cfg.get("body", "")
    state = {"login_started": False, "compose_started": False}
    state_lock = threading.Lock()
    flow_id = uuid.uuid4().hex[:10]
    LOG.info("WebView login diagnostics enabled: flow=%s pid=%s pywebview=%s username_set=%s password_set=%s",
             flow_id, os.getpid(), getattr(_wv, "__version__", "unknown"),
             bool(username), bool(password))

    def js(value):
        """JSON-encode a value for safe embedding in a JavaScript literal."""
        return json.dumps(value)

    class WebViewLogBridge(object):
        """Receive completion and failure events from injected page scripts."""

        def report(self, event, detail=""):
            """Write a browser workflow event to the project debug log."""
            if event.endswith("_failed"):
                LOG.error("Embedded browser flow=%s %s: %s", flow_id, event, detail)
            else:
                LOG.info("Embedded browser flow=%s %s: %s", flow_id, event, detail)

    bridge = WebViewLogBridge()

    def start_login(window):
        """Open current login modal and submit configured account credentials once."""
        with state_lock:
            if state["login_started"]:
                return
            state["login_started"] = True
        LOG.info("Starting modern forum sign-in: flow=%s username_set=%s password_set=%s",
                 flow_id, bool(username), bool(password))
        script = """
        (function() {
          var destination = __ABOOK_DESTINATION__;
          var attempts = 0;
          var loginDialogRequested = false;
          var report = function(event, detail) {
            if (event === 'login_succeeded' || event === 'login_reused') {
              try { sessionStorage.setItem('abookLoginReady', '1'); } catch (e) {}
            }
            if (window.pywebview && window.pywebview.api && window.pywebview.api.report) {
              window.pywebview.api.report(event, detail || '');
            }
          };
          function signedIn() {
            return !!document.querySelector('button.Button--user img.Avatar');
          }
          function loginDiagnostics() {
            var inputs = Array.from(document.querySelectorAll('input')).slice(0, 30).map(function(el) {
              return {
                name: el.name || '', id: el.id || '', type: el.type || '',
                autocomplete: el.autocomplete || '', placeholder: el.placeholder || '',
                ariaLabel: el.getAttribute('aria-label') || '',
                visible: !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length)
              };
            });
            var checkboxes = Array.from(document.querySelectorAll('input[type="checkbox"]')).map(function(el) {
              return {name: el.name || '', checked: !!el.checked,
                      label: el.labels && el.labels.length ? el.labels[0].innerText.trim() : ''};
            });
            var cookieNames = [];
            try {
              cookieNames = document.cookie.split(';').map(function(c) {
                return c.split('=')[0].trim();
              }).filter(Boolean);
            } catch (e) {}
            var localStorageCount = null;
            var sessionStorageCount = null;
            try { localStorageCount = localStorage.length; } catch (e) {}
            try { sessionStorageCount = sessionStorage.length; } catch (e) {}
            return JSON.stringify({
              url: location.href, readyState: document.readyState,
              signedInIndicator: signedIn(), inputs: inputs, checkboxes: checkboxes,
              iframeCount: document.querySelectorAll('iframe').length,
              dialogCount: document.querySelectorAll('[role="dialog"], .Modal').length,
              loginButtonCount: Array.from(document.querySelectorAll('button, [role="button"]')).filter(function(b) {
                return /^(log\\s*in|login|sign\\s*in)$/i.test((b.innerText || b.getAttribute('aria-label') || '').trim());
              }).length,
              visibleCookieNames: cookieNames, localStorageCount: localStorageCount,
              sessionStorageCount: sessionStorageCount
            });
          }
          function readSession(key) {
            try { return sessionStorage.getItem(key); } catch (e) { return null; }
          }
          function removeSession(key) {
            try { sessionStorage.removeItem(key); } catch (e) {}
          }
          function setValue(el, value) {
            var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            var setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(el, value);
            el.dispatchEvent(new Event('input', {bubbles:true}));
            el.dispatchEvent(new Event('change', {bubbles:true}));
          }
          function begin() {
            if (readSession('abookLoginPending') === '1') {
              var loginFields = document.querySelector(
                'input[name="identification"], input[name="username"], input[name="email"], input[name="password"], input[type="password"]');
              if (!loginFields) {
                removeSession('abookLoginPending');
                report('login_succeeded', 'Forum returned to home after credential submission.');
                window.location.href = destination;
                return;
              }
              removeSession('abookLoginPending');
              report('login_failed', 'Login form remained visible after credential submission.');
              return;
            }
            if (signedIn()) {
              report('login_reused', 'Existing forum session detected; ' + loginDiagnostics());
              window.location.href = destination;
              return;
            }
            var user = document.querySelector(
              'input[name="identification"], input[name="username"], input[name="email"], input[autocomplete="username"], input[type="email"]');
            var pass = document.querySelector(
              'input[name="password"], input[autocomplete="current-password"], input[type="password"]');
            if (!user || !pass) {
              if (attempts === 0) {
                report('login_initial_state', loginDiagnostics());
              } else if (attempts % 8 === 0) {
                report('login_field_probe', 'attempt=' + attempts + ' ' + loginDiagnostics());
              }
              if (!loginDialogRequested || attempts % 8 === 0) {
                // Match common wording variants because the forum login UI can change labels.
                var loginButton = Array.from(document.querySelectorAll('button, [role="button"]')).find(function(b) {
                  return /^(log\\s*in|login|sign\\s*in)$/i.test((b.innerText || b.getAttribute('aria-label') || '').trim());
                });
                if (loginButton) {
                  loginDialogRequested = true;
                  loginButton.click();
                }
              }
              if (++attempts < 40) { setTimeout(begin, 250); return; }
              report('login_failed', 'Login dialog fields did not appear after ' + attempts + ' probes; ' + loginDiagnostics());
              return;
            }
            setValue(user, __ABOOK_USERNAME__);
            setValue(pass, __ABOOK_PASSWORD__);
            var modal = user.closest('.Modal') || user.closest('[role="dialog"]') || document;
            var submit = Array.from(modal.querySelectorAll('button, [role="button"]')).find(function(b) {
              return /^(log\\s*in|login|sign\\s*in)$/i.test((b.innerText || b.getAttribute('aria-label') || '').trim());
            });
            if (!submit) {
              report('login_failed', 'Login dialog submit button was not found.');
              return;
            }
            try { sessionStorage.setItem('abookLoginPending', '1'); } catch (e) {}
            submit.click();
            report('login_submitted', 'Credentials submitted; ' + loginDiagnostics());
            var checks = 0;
            var timer = setInterval(function() {
              checks++;
              if (signedIn()) {
                clearInterval(timer);
                try { sessionStorage.removeItem('abookLoginPending'); } catch (e) {}
                report('login_succeeded', 'Signed-in account menu appeared; ' + loginDiagnostics());
                window.location.href = destination;
                return;
              }
              var alert = document.querySelector('.Modal .Alert, .Modal .Form-group-error, .Modal .helpText');
              if (alert && alert.innerText.trim()) {
                clearInterval(timer);
                report('login_failed', alert.innerText.trim().slice(0, 240));
                return;
              }
              if (checks >= 80) {
                clearInterval(timer);
                report('login_failed', 'No signed-in account indicator appeared within 20 seconds.');
              }
            }, 250);
          }
          report('login_context', loginDiagnostics());
          begin();
        })();
        """.replace("__ABOOK_DESTINATION__", js(compose_url)).replace(
            "__ABOOK_USERNAME__", js(username)).replace("__ABOOK_PASSWORD__", js(password))
        window.evaluate_js(script)

    def open_composer(window):
        """Select Discussion mode and fill title and message in new-topic modal.

        Args:
            window: Active pywebview window showing the target board.

        Returns:
            None.
        """
        with state_lock:
            if state["compose_started"]:
                return
            state["compose_started"] = True
        LOG.info("Opening modern forum composer: board=%s subject_chars=%s body_chars=%s", compose_url, len(subject), len(body))
        script = """
        (function() {
          var desiredSubject = __ABOOK_SUBJECT__;
          var desiredBody = __ABOOK_BODY__;
          var attempts = 0;
          var opened = false;
          var discussionModeSelected = false;
          var submitAttempts = 0;
          function report(event, detail) {
            if (window.pywebview && window.pywebview.api && window.pywebview.api.report) {
              window.pywebview.api.report(event, detail || '');
            }
          }
          var timer = setInterval(function() {
            attempts++;
            var loginReady = window.__abookLoginReady === true;
            try { loginReady = loginReady || sessionStorage.getItem('abookLoginReady') === '1'; } catch (e) {}
            if (!loginReady) {
              if (attempts >= 120) {
                clearInterval(timer);
                report('composer_failed', 'Sign-in did not complete.');
              }
              return;
            }
            if (!discussionModeSelected) {
              var buttons = Array.from(document.querySelectorAll('button, [role="tab"]'));
              var bookTab = buttons.find(function(b) {
                return b.innerText.trim().toLowerCase() === 'book post';
              });
              if (bookTab) {
                var tabRoot = bookTab.parentElement;
                var discussionTab = Array.from(tabRoot.querySelectorAll('button, [role="tab"]')).find(function(b) {
                  return b.innerText.trim().toLowerCase() === 'discussion';
                });
                if (discussionTab) {
                  discussionTab.click();
                  discussionModeSelected = true;
                  report('composer_mode_selected', 'Switched from Book post to Discussion composer.');
                  return;
                }
              }
            }
            function setValue(el, value) {
              var proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
              Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, value);
              el.dispatchEvent(new Event('input', {bubbles:true}));
              el.dispatchEvent(new Event('change', {bubbles:true}));
            }
            var title = document.querySelector('input.DiscussionComposer-title');
            var message = document.querySelector('textarea.TextEditor-editor');
            if (title && message) {
              if (!title.value || title.value !== desiredSubject) {
                setValue(title, desiredSubject);
              }
              if (!message.value || message.value !== desiredBody) {
                setValue(message, desiredBody);
              }
              title.focus();
              var postButton = Array.from(document.querySelectorAll('button, [role="button"]')).find(function(b) {
                return (b.innerText || b.getAttribute('aria-label') || '').trim().toLowerCase() === 'post discussion';
              });
              if (postButton && !postButton.disabled && postButton.getAttribute('aria-disabled') !== 'true') {
                clearInterval(timer);
                report('composer_filled', 'Current release title and message filled.');
                // The user's Post to Forum click authorizes submitting this generated discussion.
                setTimeout(function() {
                  postButton.click();
                  report('post_submitted', 'Post Discussion submitted automatically.');
                }, 500);
                return;
              }
              if (++submitAttempts >= 40) {
                clearInterval(timer);
                report('composer_failed', 'Post Discussion button was unavailable or disabled; draft remains open.');
              }
              return;
            }
            if (!opened) {
              var button = Array.from(document.querySelectorAll('button')).find(function(b) {
                return b.innerText.trim().toLowerCase() === 'new topic';
              });
              if (button) {
                button.click();
                opened = true;
                report('composer_opened', 'New topic modal opened.');
              }
            }
            if (attempts >= 120) {
              clearInterval(timer);
              report('composer_failed', opened ? 'Composer fields did not appear.' : 'New topic button did not appear.');
            }
          }, 250);
        })();
        """.replace("__ABOOK_SUBJECT__", js(subject)).replace("__ABOOK_BODY__", js(body))
        window.evaluate_js(script)

    def on_loaded(window):
        """Run the login or composer flow after each page navigation."""
        try:
            url = window.get_current_url() or ""
        except Exception:
            LOG.exception("Could not read embedded browser URL")
            url = ""
        LOG.debug("Embedded browser page loaded: url=%s", url)
        if "/t/" in url:
            start_login(window)
            open_composer(window)
        elif url.rstrip("/") == FORUM_HOME.rstrip("/"):
            with state_lock:
                state["login_started"] = False
            start_login(window)
        else:
            LOG.warning("Embedded browser reached unexpected forum route: %s", url)

    window = _wv.create_window("abook — Compose Post", login_url,
                               width=1000, height=760, resizable=True,
                               js_api=bridge)
    window.events.loaded += lambda: on_loaded(window)
    engine = "edgechromium" if IS_WINDOWS else "gtk"
    LOG.info("Starting pywebview event loop: engine=%s url=%s", engine, login_url)
    try:
        _wv.start(gui=engine)
    except Exception:
        LOG.exception("Embedded browser event loop failed")
        raise


def _clipboard_and_open(text, url):
    """Copy text to the system clipboard and open a URL in the default browser."""
    LOG.info("Clipboard fallback started: url=%s text_chars=%s", url, len(text))
    root = tk.Tk()
    root.withdraw()
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()
    root.destroy()
    import webbrowser
    webbrowser.open(url)
    LOG.info("Clipboard fallback opened browser: url=%s", url)


# ═══════════════════════════════════════════════════════════════════════════
#  Linux desktop and file-manager integration
# ═══════════════════════════════════════════════════════════════════════════
def _linux_app_dir():
    return os.path.join(os.path.expanduser("~"), ".local", "share", "abook-nfo")


def _write_text_file(path, content, executable=False):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w") as fh:
        fh.write(content)
    if executable:
        os.chmod(path, 0o755)


def install_context_menu():
    if not sys.platform.startswith("linux"):
        print("Linux integration is only available on Linux.")
        return False
    try:
        app_dir = _linux_app_dir()
        if not os.path.isdir(app_dir): os.makedirs(app_dir)
        script_src = os.path.abspath(__file__)
        script_dst = os.path.join(app_dir, "abook.py")
        if script_src != script_dst:
            import shutil
            shutil.copy2(script_src, script_dst)
        launcher = os.path.join(app_dir, "abook-nfo")
        venv_py = os.path.join(app_dir, "venv", "bin", "python")
        py = venv_py if os.path.isfile(venv_py) else "python3"
        _write_text_file(launcher, '#!/bin/sh\nexec "{0}" "{1}" "$@"\n'.format(py, script_dst), True)
        desktop = os.path.join(os.path.expanduser("~"), ".local", "share", "applications", "abook-nfo.desktop")
        desktop_text = '[Desktop Entry]\nType=Application\nName=abook NFO Generator\nComment=Generate audiobook NFO and BBCode metadata\nExec={0} %f\nTerminal=false\nCategories=AudioVideo;Utility;\nMimeType=audio/mpeg;audio/mp4;audio/x-m4a;application/x-nzb;inode/directory;\n'.format(launcher)
        _write_text_file(desktop, desktop_text)
        nautilus = os.path.join(os.path.expanduser("~"), ".local", "share", "nautilus", "scripts", "Generate abook NFO")
        nautilus_text = '#!/bin/sh\nuri=$(printf \"%s\" \"$NAUTILUS_SCRIPT_SELECTED_URIS\" | head -n 1)\npath=$(python3 -c \"import sys,urllib.parse; print(urllib.parse.unquote(sys.argv[1]).replace(\\\"file://\\\", \\\"\\\", 1))\" \"$uri\")\n"{0}" \"$path\" >/dev/null 2>&1 &\n'.format(launcher)
        _write_text_file(nautilus, nautilus_text, True)
        dolphin = os.path.join(os.path.expanduser("~"), ".local", "share", "kservices5", "ServiceMenus", "abook-nfo.desktop")
        dolphin_text = '[Desktop Entry]\nType=Service\nServiceTypes=KonqPopupMenu/Plugin\nMimeType=audio/mpeg;audio/mp4;audio/x-m4a;application/x-nzb;inode/directory;\nActions=abookNFO;\nX-KDE-Priority=TopLevel\n\n[Desktop Action abookNFO]\nName=Generate abook NFO\nExec={0} %f\n'.format(launcher)
        _write_text_file(dolphin, dolphin_text)
        try:
            subprocess.call(["update-desktop-database", os.path.dirname(desktop)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        print("Linux integration installed.")
        return True
    except Exception as e:
        LOG.exception("Linux integration install failed")
        print("Install error: " + text_type(e))
        return False


def uninstall_context_menu():
    if not sys.platform.startswith("linux"):
        return False
    targets = [
        os.path.join(os.path.expanduser("~"), ".local", "share", "applications", "abook-nfo.desktop"),
        os.path.join(os.path.expanduser("~"), ".local", "share", "nautilus", "scripts", "Generate abook NFO"),
        os.path.join(os.path.expanduser("~"), ".local", "share", "kservices5", "ServiceMenus", "abook-nfo.desktop")]
    try:
        import shutil
        for target in targets:
            try:
                if os.path.exists(target): os.remove(target)
            except Exception: pass
        app_dir = _linux_app_dir()
        if os.path.isdir(app_dir): shutil.rmtree(app_dir)
        print("Linux integration removed.")
        return True
    except Exception:
        LOG.exception("Linux integration removal failed")
        return False


# ══════════════════════════════════════════════════════════════════════════
#  File analysis
# ══════════════════════════════════════════════════════════════════════════
def seconds_to_hm(s):
    s=int(s); h,m=s//3600,(s%3600)//60
    if h: return "{0}h{1:02d}m".format(h,m) if m else "{0}h".format(h)
    return "{0}m".format(m)


def _split_series_position(series_name):
    """Separate trailing numeric book position from a series name.

    Accepts bare numbers, hash-prefixed numbers, decimal positions, and
    ``Book`` or ``Bk`` labels, such as ``Series 2``, ``Series #2``,
    ``Series 2.5``, and ``Series Book 2``.

    Args:
        series_name: Series component taken from a folder or filename.

    Returns:
        A tuple containing the cleaned series name and numeric position. The
        position is empty when no recognized trailing number exists.
    """
    match = re.match(
        r"^(?P<series>.+?)\s+(?:(?:book|bk)\s*)?#?\s*(?P<number>\d+(?:\.\d+)?)$",
        series_name.strip(), re.IGNORECASE)
    if match:
        return match.group("series").strip(), match.group("number")
    return series_name.strip(), ""


def _parse_media_name(name):
    """Extract author, series, and title guesses from a media folder name.

    Args:
        name: Folder name or media filename stem following Author - Series - Title.

    Returns:
        A dictionary containing title, author, and series guesses; absent parts
        are empty strings.
    """
    parts = [part.strip() for part in re.split(r"\s+[-\u2013\u2014]\s+", name.strip())]
    guesses = {"author_guess": "", "series_guess": "", "book_number_guess": "",
               "title_guess": ""}
    if len(parts) == 1:
        legacy = re.match(r"^(.+?)\s*[-\u2013\u2014]\s*(.+?)(?:\s*\(\d{4}\))?$", name.strip())
        if legacy:
            parts = [legacy.group(1).strip(), legacy.group(2).strip()]
    if len(parts) >= 3:
        series, position = _split_series_position(parts[1])
        guesses.update(author_guess=parts[0], series_guess=series,
                       book_number_guess=position, title_guess=" - ".join(parts[2:]))
    elif len(parts) == 2:
        guesses.update(author_guess=parts[0], title_guess=parts[1])
    elif parts and parts[0]:
        guesses["title_guess"] = parts[0]
    return guesses


def extract_embedded_cover(path):
    """Read front-cover bytes from an audio file or the first tagged file in a folder.

    Args:
        path: Audio file or folder selected in abook.

    Returns:
        Embedded image bytes, or empty bytes when no readable cover is present.
    """
    if os.path.isdir(path):
        files = []
        for root, dirs, names in os.walk(path):
            dirs.sort()
            files.extend(os.path.join(root, name) for name in sorted(names)
                         if os.path.splitext(name)[1].lower() in AUDIO_EXTS)
    elif os.path.isfile(path) and os.path.splitext(path)[1].lower() in AUDIO_EXTS:
        files = [path]
    else:
        return b""
    for file_path in files:
        try:
            audio = MutagenFile(file_path)
            if audio is None:
                continue
            tags = audio.tags or {}
            covers = tags.get("covr", [])
            if covers:
                return bytes(covers[0])
            pictures = list(getattr(audio, "pictures", []))
            if hasattr(tags, "getall"):
                pictures.extend(tags.getall("APIC"))
            if pictures:
                front = next((picture for picture in pictures if picture.type == 3), pictures[0])
                return bytes(front.data)
        except Exception:
            # Continue past unreadable tracks when the user selects a folder.
            LOG.debug("Could not read embedded cover: %s", file_path, exc_info=True)
    return b""


def _resolve_media_path(value):
    """Preserve existing paths verbatim and normalize pasted path text as a fallback."""
    expanded = os.path.expanduser(value)
    if os.path.exists(expanded):
        return expanded
    return os.path.expanduser(value.strip().strip('"'))


def get_file_info(path_str):
    """Collect aggregate audio details and naming guesses for one file or folder.

    Args:
        path_str: A supported audio file path or folder containing audio files.

    Returns:
        Audio format, count, combined size and duration, encoding details, and
        author/series/title guesses derived from the selected name.
    """
    info = {"format":"","total_files":0,"total_size_bytes":0,"total_size_mb":"",
            "bitrate":"","sample_rate":"","channels":"","encoded_at":"",
            "duration_seconds":0,"duration_str":"","title_guess":"","author_guess":"",
            "series_guess":""}
    path = _resolve_media_path(path_str)

    if os.path.isdir(path):
        files = []
        for root, dirs, fnames in os.walk(path):
            dirs.sort()
            for fn in sorted(fnames):
                if os.path.splitext(fn)[1].lower() in AUDIO_EXTS:
                    files.append(os.path.join(root,fn))
        folder = os.path.basename(path.rstrip("/\\"))
    elif os.path.isfile(path):
        files  = [path]
        folder = os.path.splitext(os.path.basename(path))[0]
    else:
        return info

    if not files: return info
    info["total_files"] = len(files)
    info["format"] = os.path.splitext(files[0])[1].lower().lstrip(".")
    total = sum(os.path.getsize(f) for f in files)
    info["total_size_bytes"] = total
    info["total_size_mb"]    = ("{0:.2f} GB".format(total/1073741824.0) if total >= 1073741824 else "{0:.0f} MB".format(total/1048576.0))

    info.update(_parse_media_name(folder))

    if HAS_MUTAGEN: _mutagen(files[0], files, info)
    elif info["format"]=="mp3": _mp3(files[0], files, info)
    return info


def _mutagen(first, files, info):
    """Read encoding and duration data, using tags only when names lack guesses.

    Args:
        first: First audio path used to sample bitrate and channel properties.
        files: All audio paths whose durations should be combined.
        info: Mutable result dictionary populated with measured media details.
    """
    try:
        audio = MutagenFile(first, easy=False)
        if audio is None: return
        dur = 0.0
        for f in files:
            try:
                a = MutagenFile(f, easy=False)
                if a and hasattr(a.info,"length"): dur += a.info.length
            except: pass
        info["duration_seconds"] = int(dur)
        info["duration_str"]     = seconds_to_hm(int(dur))
        ai = audio.info
        if hasattr(ai,"bitrate") and ai.bitrate:
            info["bitrate"] = "{0} kbps".format(ai.bitrate//1000)
        if hasattr(ai,"sample_rate") and ai.sample_rate:
            info["sample_rate"] = "{0:.1f} kHz".format(ai.sample_rate/1000.0)
        if hasattr(ai,"channels"):
            ch=ai.channels
            info["channels"] = "Stereo" if ch==2 else ("Mono" if ch==1 else "{0}ch".format(ch))
        info["encoded_at"] = " ".join(x for x in [info["bitrate"],info["sample_rate"],info["channels"]] if x)
        tags = audio.tags
        if tags:
            # Keep explicit folder naming conventions ahead of embedded tags.
            for k in ["TIT2","\xa9nam","TITLE","title"]:
                if not info.get("title_guess") and k in tags:
                    v=tags[k]; info["title_guess"]=text_type(v[0] if isinstance(v,list) else v).strip(); break
            for k in ["TPE1","\xa9ART","ARTIST","artist"]:
                if not info.get("author_guess") and k in tags:
                    v=tags[k]; info["author_guess"]=text_type(v[0] if isinstance(v,list) else v).strip(); break
    except: pass


def _mp3(first, files, info):
    try:
        with open(first,"rb") as f: data=f.read(min(65536,os.path.getsize(first)))
        off=0
        if data[:3]==b"ID3":
            sz=((data[6]&0x7F)<<21|(data[7]&0x7F)<<14|(data[8]&0x7F)<<7|(data[9]&0x7F))
            off=sz+10
        BRT=[0,32,40,48,56,64,80,96,112,128,160,192,224,256,320,0]
        SRT=[44100,48000,32000,0]
        for i in range(off, min(off+8192,len(data)-4)):
            b=data[i:i+4]
            if b[0]==0xFF and (b[1]&0xE0)==0xE0:
                br=BRT[(b[2]>>4)&0xF]; sr=SRT[(b[2]>>2)&0x3]; ch=(b[3]>>6)&0x3
                if br>0 and sr>0:
                    info["bitrate"]="{0} kbps".format(br)
                    info["sample_rate"]="{0:.1f} kHz".format(sr/1000.0)
                    info["channels"]="Stereo" if ch in (0,1) else "Mono"
                    info["encoded_at"]="{0} kbps {1:.1f} kHz {2}".format(br,sr/1000.0,info["channels"])
                    tot=sum(os.path.getsize(f) for f in files)
                    info["duration_seconds"]=int(tot*8/(br*1000.0))
                    info["duration_str"]=seconds_to_hm(info["duration_seconds"])
                    break
    except: pass


# ══════════════════════════════════════════════════════════════════════════
#  Metadata sources
# ══════════════════════════════════════════════════════════════════════════
def _empty():
    return {"title":"","author":"","narrator":"","publisher":"",
            "series":"","book_number":"",
            "copyright":"","audio_copyright":"","release_date":"",
            "chapters":"","duration":"","cover_url":"",
            "description":"","asin":"","audible_url":""}


# ── helpers ────────────────────────────────────────────────────────────────
def _parse_duration(txt):
    m = re.search(r"(\d+)\s*hr[s.]?\s*(?:and\s*)?(\d*)\s*min",txt,re.I)
    if m:
        h,mn=int(m.group(1)),int(m.group(2) or 0)
        return "{0}h{1:02d}m".format(h,mn) if mn else "{0}h".format(h)
    m2 = re.search(r"(\d+)\s*min",txt,re.I)
    if m2: return "{0}m".format(m2.group(1))
    return ""


def _strip_tags(html_str):
    return re.sub(r"<[^>]+>","",html_str).strip()


def _year(s):
    m = re.search(r"(\d{4})",s)
    return m.group(1) if m else ""


def _extract_series_info(data):
    """Return (series name, sequence) from Audible/Audnex product JSON."""
    series_name = ""
    sequence = ""
    candidates = []
    if isinstance(data, dict):
        for key in ("series", "series_info", "seriesInfo"):
            value = data.get(key)
            if value:
                candidates = value if isinstance(value, list) else [value]
                break
    for item in candidates:
        if isinstance(item, dict):
            name = (item.get("title") or item.get("name") or
                    item.get("series_name") or item.get("seriesName") or "")
            seq = (item.get("sequence") or item.get("sequence_number") or
                   item.get("sequenceNumber") or item.get("book_number") or "")
            if name and not series_name:
                series_name = text_type(name).strip()
            if seq not in (None, "") and not sequence:
                sequence = text_type(seq).strip()
        elif item and not series_name:
            series_name = text_type(item).strip()
    return series_name, sequence


def _extract_chapter_count(data):
    """Return a useful chapter count from varied Audible/Audnex JSON shapes."""
    best = 0

    def walk(obj, parent_key=""):
        nonlocal_best = [0]
        def inner(value, key=""):
            if isinstance(value, dict):
                for k, v in value.items():
                    kl = text_type(k).lower()
                    if kl in ("chapter_count", "chaptercount", "numberofchapters", "num_chapters"):
                        try:
                            n = int(v)
                            if n > nonlocal_best[0]: nonlocal_best[0] = n
                        except Exception:
                            pass
                    elif kl in ("chapters", "chapter_info", "chapterinfo", "content_metadata"):
                        if isinstance(v, list) and len(v) > nonlocal_best[0]:
                            nonlocal_best[0] = len(v)
                        inner(v, kl)
                    else:
                        inner(v, kl)
            elif isinstance(value, list):
                if key == "chapters" and len(value) > nonlocal_best[0]:
                    nonlocal_best[0] = len(value)
                for item in value:
                    inner(item, key)
        inner(obj, parent_key)
        return nonlocal_best[0]

    try:
        best = walk(data)
    except Exception:
        best = 0
    return text_type(best) if best > 0 else ""


def _audible_chapter_count(asin):
    """Try all known chapter endpoints; return (count, error)."""
    endpoints = [
        ("https://api.audible.com/1.0/content/{0}/metadata?response_groups=chapter_info&chapter_titles_type=Flat&quality=High".format(asin), AUDIBLE_API_HDRS),
        ("https://api.audible.com/1.0/catalog/products/{0}?response_groups=chapter_info".format(asin), AUDIBLE_API_HDRS),
        ("https://api.audnex.us/books/{0}/chapters".format(asin), AUDNEX_HDRS),
    ]
    errors = []
    for url, headers in endpoints:
        text, err = http_get(url, extra_headers=headers)
        if not text:
            if err: errors.append(err)
            continue
        try:
            count = _extract_chapter_count(json.loads(text))
            if count:
                return count, ""
        except Exception as e:
            errors.append(text_type(e))
    return "", "; ".join(errors[-3:])


# ── Audible product page  ──────────────────────────────────────────────────
def fetch_audible_detail(url):
    """
    Fetch full metadata for one Audible title.
    Strategy:
      1. Audible catalogue API by ASIN  (clean JSON - all fields including chapters/description)
      2. JSON-LD in page HTML
      3. BS4 HTML parse
      4. Regex last resort
    """
    meta = _empty()

    # Extract ASIN from URL  (10-char alphanumeric, e.g. B00EXAMPLE)
    asin = ""
    m0 = re.search(r"/([A-Z0-9]{10})(?:[/?]|$)", url)
    if m0: asin = m0.group(1)

    # ── 1. Audible public API (best source) ────────────────────────────────
    if asin:
        api_meta, _api_err = _audible_api_detail(asin)
        if api_meta.get("title"):
            return api_meta, ""

    # ── fallback: scrape HTML page ─────────────────────────────────────────
    html, err = http_get(url)
    if not html: return meta, err

    if asin:
        meta["asin"] = asin
        meta["audible_url"] = "https://www.audible.com/pd/" + asin

    # ── 1. JSON-LD ─────────────────────────────────────────────────────────
    for ld in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                           html, re.S|re.I):
        try:
            data = json.loads(ld.group(1))
            if isinstance(data,list): data=data[0]
            if not isinstance(data,dict): continue

            _jld_fill(data, meta)
            # If we got the key fields, stop
            if meta["title"] and meta["author"]: break
        except: continue

    # ── 2. Audible embedded JS state  ──────────────────────────────────────
    # Audible often has:  {"product":{"title":"...","authors":[...],...}}
    for js in re.finditer(r'<script[^>]*>(.*?)</script>', html, re.S|re.I):
        blob = js.group(1)
        if '"authors"' not in blob and '"title"' not in blob: continue
        # Try to find a JSON object with product info
        for attempt in re.finditer(r'(\{[^<]{50,}\})', blob, re.S):
            try:
                d = json.loads(attempt.group(1))
                if isinstance(d,dict):
                    _jld_fill(d, meta)
                    # Also look inside nested keys
                    for key in ["product","content","audiobook","data"]:
                        if key in d and isinstance(d[key],dict):
                            _jld_fill(d[key], meta)
            except: pass

    # ── 3. BS4 HTML ────────────────────────────────────────────────────────
    if HAS_BS4:
        soup = BeautifulSoup(html, "html.parser")
        _bs4_fill(soup, meta)

    # ── 4. Regex fallbacks ─────────────────────────────────────────────────
    _regex_fill(html, meta)

    # ── post-process ────────────────────────────────────────────────────────
    if meta["title"]:
        meta["title"] = re.sub(r"\s*\(Unabridged\)\s*$","",meta["title"],flags=re.I).strip()

    # audio_copyright:  prefer release_date year, then copyright year
    if not meta["audio_copyright"]:
        meta["audio_copyright"] = _year(meta["release_date"]) or meta["copyright"]

    # clean description without truncating it
    if meta["description"]:
        meta["description"] = re.sub(r"\s+"," ",_strip_tags(meta["description"])).strip()

    return meta, ""


def _jld_fill(data, meta):
    """Fill meta from a JSON-LD or similar dict."""
    if not meta["title"]:
        meta["title"] = data.get("name","") or data.get("title","")

    # author
    if not meta["author"]:
        for k in ["author","creator","writtenBy"]:
            au = data.get(k)
            if not au: continue
            if isinstance(au,list) and au:
                a0=au[0]
                meta["author"] = a0.get("name","") if isinstance(a0,dict) else text_type(a0)
            elif isinstance(au,dict): meta["author"] = au.get("name","")
            elif isinstance(au,str): meta["author"] = au
            if meta["author"]: break

    # narrator
    if not meta["narrator"]:
        for k in ["readBy","narrator","performedBy"]:
            nb = data.get(k)
            if not nb: continue
            if isinstance(nb,list) and nb:
                n0=nb[0]
                meta["narrator"] = n0.get("name","") if isinstance(n0,dict) else text_type(n0)
            elif isinstance(nb,dict): meta["narrator"] = nb.get("name","")
            elif isinstance(nb,str): meta["narrator"] = nb
            if meta["narrator"]: break

    # publisher
    if not meta["publisher"]:
        pub = data.get("publisher",data.get("publisherName",""))
        if isinstance(pub,dict): meta["publisher"] = pub.get("name","")
        elif isinstance(pub,str): meta["publisher"] = pub

    # cover
    if not meta["cover_url"]:
        img = data.get("image","") or data.get("thumbnailUrl","") or data.get("cover","")
        if isinstance(img,list) and img: img=img[0]
        if isinstance(img,dict): img=img.get("url","")
        meta["cover_url"] = text_type(img) if img else ""

    # copyright / release
    if not meta["copyright"]:
        cy = data.get("copyrightYear","") or data.get("copyright","")
        meta["copyright"] = text_type(cy) if cy else ""
    if not meta["release_date"]:
        for k in ["datePublished","releaseDate","publicationDate"]:
            v = data.get(k,"")
            if v: meta["release_date"] = text_type(v)[:10]; break
    if not meta["audio_copyright"]:
        meta["audio_copyright"] = _year(meta.get("release_date","")) or meta["copyright"]

    # duration (ISO 8601 PTxHxM)
    if not meta["duration"]:
        dur = data.get("duration","") or data.get("timeRequired","")
        if dur:
            dm = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", text_type(dur))
            if dm:
                h=int(dm.group(1) or 0); mn=int(dm.group(2) or 0)
                meta["duration"] = "{0}h{1:02d}m".format(h,mn) if h else "{0}m".format(mn)

    # description
    if not meta["description"]:
        desc = data.get("description","") or data.get("summary","") or data.get("abstract","")
        meta["description"] = _strip_tags(text_type(desc)) if desc else ""

    # chapters (if JSON has a chapterCount or numberOfPages)
    if not meta["chapters"]:
        ch = data.get("chapterCount","") or data.get("numberOfChapters","")
        if ch: meta["chapters"] = text_type(ch)


def _bs4_fill(soup, meta):
    """Fill meta from BeautifulSoup-parsed HTML."""

    # Title
    if not meta["title"]:
        h1 = soup.select_one("h1.bc-heading") or soup.select_one("h1")
        if h1: meta["title"] = h1.get_text(strip=True)

    # Cover – try to get the highest-res version
    if not meta["cover_url"]:
        for sel in ["img.hero-content","div.hero-content img",
                    "img[id*='main-image']","img[class*='product-image']",
                    "img[data-a-image-name*='main']"]:
            img = soup.select_one(sel)
            if img:
                src = img.get("src","") or img.get("data-src","")
                # Strip Amazon resize params like ._SX500_
                src = re.sub(r"\._[A-Z0-9,_]+_\.", ".", src)
                if src: meta["cover_url"] = src; break

    # Info list items  (Audible uses <li class="bc-list-item"> for all metadata rows)
    for li in soup.select("li.bc-list-item, li[class*='bc-list']"):
        txt  = li.get_text(" ", strip=True)
        tl   = txt.lower()

        def lv(pat):
            a = li.select_one("a")
            v = a.get_text(strip=True) if a else txt
            return re.sub(pat,"",v,flags=re.I).strip(" :")

        if not meta["author"] and re.search(r"written by|^by:",tl):
            meta["author"] = lv(r"written by|by:")
        elif not meta["narrator"] and re.search(r"narrated by|read by",tl):
            meta["narrator"] = lv(r"narrated by|read by")
        elif not meta["publisher"] and "publisher" in tl:
            meta["publisher"] = lv(r"publisher:")
        elif not meta["release_date"] and "release date" in tl:
            meta["release_date"] = lv(r"release date:")
        elif not meta["duration"] and re.search(r"listening length|runtime|length:",tl):
            d = _parse_duration(txt)
            if d: meta["duration"] = d
        elif not meta["copyright"] and re.search(r"\u00a9\s*\d{4}",txt):
            cy = re.search(r"\u00a9\s*(\d{4})",txt)
            if cy: meta["copyright"] = cy.group(1)

    # Publisher from a separate "bc-pub-date" or similar block
    if not meta["publisher"]:
        for sel in ["span.bc-text.bc-pub-date","[class*='publisherLabel']",
                    "[class*='publisher']"]:
            el = soup.select_one(sel)
            if el:
                meta["publisher"] = re.sub(r"Publisher:?","",el.get_text(strip=True),flags=re.I).strip()
                break

    # Release date
    if not meta["release_date"]:
        for sel in ["[class*='releaseDateLabel']","[class*='release-date']"]:
            el = soup.select_one(sel)
            if el:
                meta["release_date"] = re.sub(r"Release date:?","",el.get_text(strip=True),flags=re.I).strip()
                break

    # Chapters – count the chapter rows in the TOC
    if not meta["chapters"]:
        toc_items = (soup.select("div[id*='toc'] li") or
                     soup.select("ul[class*='toc'] li") or
                     soup.select("[class*='chapterTitle']") or
                     soup.select("span[class*='chapter']"))
        if toc_items: meta["chapters"] = text_type(len(toc_items))

    # Description / summary
    if not meta["description"]:
        for sel in ["div[class*='productDescription']",
                    "div[class*='description']",
                    "div#center-1",
                    "div.bc-section span.bc-text"]:
            el = soup.select_one(sel)
            if el:
                txt2 = el.get_text(" ", strip=True)
                if len(txt2) > 80:
                    meta["description"] = txt2; break

    # audio_copyright  (Audible sometimes shows "©2013 Publisher" in the page)
    if not meta["audio_copyright"] and meta["release_date"]:
        meta["audio_copyright"] = _year(meta["release_date"])
    if not meta["audio_copyright"]:
        meta["audio_copyright"] = meta["copyright"]


def _regex_fill(html, meta):
    """Last-resort regex extraction."""
    def _re(pat, default=""):
        m=re.search(pat,html,re.I|re.S)
        return m.group(1).strip() if m else default

    if not meta["title"]:     meta["title"]    = _re(r'<h1[^>]*>([^<]{3,120})</h1>')
    if not meta["author"]:    meta["author"]   = _re(r'Written by[^>]*>[^<]*<[^>]*>([^<]+)<')
    if not meta["narrator"]:  meta["narrator"] = _re(r'Narrated by[^>]*>[^<]*<[^>]*>([^<]+)<')
    if not meta["publisher"]: meta["publisher"]= _re(r'Publisher:</span>\s*([^<]{2,80})<')
    if not meta["release_date"]:
        meta["release_date"] = _re(r'Release date:</span>\s*([^<]{4,30})<')
    if not meta["copyright"]:
        m = re.search(r"\xa9\s*(\d{4})", html)
        if m: meta["copyright"] = m.group(1)
    if not meta["cover_url"]:
        for pat in [r'https://m\.media-amazon\.com/images/[^\s"\']+\.jpg',
                    r'https://images-na\.ssl-images-amazon\.com/images/[^\s"\']+\.jpg']:
            m = re.search(pat, html)
            if m: meta["cover_url"] = m.group(0); break
    if not meta["description"]:
        meta["description"] = _re(r'"description"\s*:\s*"([^"]{80,})"')
        if meta["description"]:
            # unescape JSON string
            meta["description"] = meta["description"].replace("\\n"," ").replace('\\"','"')
    if not meta["duration"]:
        meta["duration"] = _parse_duration(html)


# ── Audible search ─────────────────────────────────────────────────────────
# Strategy:
#   1. Audible public catalogue API  (returns clean JSON, not blocked)
#   2. Audible search HTML page  (fallback)
# The catalogue API endpoint is publicly documented and used by the
# audible-api Python library / community projects.

AUDIBLE_API_HDRS = {
    "User-Agent": "Audible/671 CFNetwork/1240.0.4 Darwin/20.6.0",
    "Accept": "application/json",
    "Accept-Language": "en-US",
}

AUDNEX_HDRS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}

def _format_summary(html_text):
    """Convert HTML summary to plain text, preserving paragraph breaks."""
    text = re.sub(r"</p>", "\n", html_text, flags=re.I)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    lines = [l.strip() for l in text.splitlines()]
    # Remove duplicate blank lines
    out = []
    prev_blank = False
    for l in lines:
        if l == "":
            if not prev_blank:
                out.append("")
            prev_blank = True
        else:
            out.append(l)
            prev_blank = False
    return "\n".join(out).strip()


def _audnex_detail(asin):
    """
    Fetch full book data from api.audnex.us — returns complete summary
    and accurate chapter count via separate endpoint.
    """
    meta = _empty()

    # Book data
    url = "https://api.audnex.us/books/{0}".format(asin)
    text, err = http_get(url, extra_headers=AUDNEX_HDRS)
    if not text:
        meta["_audnex_keys"] = "HTTP_ERR:" + err[:100]
        return meta, "HTTP error: " + err
    try:
        b = json.loads(text)
    except Exception as e:
        meta["_audnex_keys"] = "JSON_ERR:" + text[:80]
        return meta, "JSON error: " + text_type(e)

    if not b:
        return meta, "Empty audnex response"

    # Log available keys for debugging
    meta["_audnex_keys"] = ",".join(sorted(b.keys()))[:200]

    meta["title"]    = b.get("title", "")
    meta["asin"] = asin
    meta["audible_url"] = "https://www.audible.com/pd/" + asin
    meta["author"]   = ", ".join(a.get("name","") for a in b.get("authors",   []) if a.get("name"))
    meta["narrator"] = ", ".join(a.get("name","") for a in b.get("narrators", []) if a.get("name"))
    meta["publisher"]= b.get("publisherName", "") or b.get("publisher_name", "")
    meta["series"], meta["book_number"] = _extract_series_info(b)

    # Cover
    cover = b.get("image","")
    if cover:
        meta["cover_url"] = re.sub(r"\._[A-Z0-9,_]+_\.", ".", cover)

    # Duration
    runtime_min = b.get("runtimeLengthMin", 0) or b.get("runtime_length_min", 0) or 0
    if runtime_min:
        h, m = runtime_min // 60, runtime_min % 60
        meta["duration"] = "{0}h{1:02d}m".format(h, m) if h else "{0}m".format(m)

    # Release date / copyright
    rel_date = (b.get("releaseDate","") or b.get("release_date",""))[:10]
    meta["release_date"]    = rel_date
    meta["audio_copyright"] = _year(rel_date)
    copy_raw = text_type(b.get("copyright","") or "")
    copy_yr  = copy_raw.strip()
    if copy_yr and not re.match(r"^\d{4}$", copy_yr):
        m2 = re.search(r"(\d{4})", copy_yr)
        copy_yr = m2.group(1) if m2 else ""
    if not copy_yr:
        copy_yr = meta["audio_copyright"]
    meta["copyright"] = copy_yr
    if not meta["audio_copyright"]:
        meta["audio_copyright"] = copy_yr

    # Full description from summary field (HTML → plain text)
    summary = b.get("summary", "") or b.get("publisher_summary", "")
    if summary:
        meta["description"] = _format_summary(summary)
    # Log for debugging — visible in status bar via _t_bg_detail
    meta["_desc_len"]    = text_type(len(meta.get("description", "")))
    meta["_audnex_keys"] = ",".join(sorted(b.keys()))[:200]

    # Chapters via Audible metadata/catalogue and Audnex fallbacks
    chapter_count, _chapter_err = _audible_chapter_count(asin)
    if chapter_count:
        meta["chapters"] = chapter_count

    return meta, ""


def _audible_api_search(title, author=""):
    """Search Audible's public catalogue API."""
    query = (title + " " + author).strip()
    if PY3:
        from urllib.parse import urlencode as _ue
    else:
        from urllib import urlencode as _ue

    rg = ("product_desc,contributors,product_attrs,"
          "media,product_details,category_ladders,series,rating")
    base = _ue({"keywords": query, "num_results": "10",
                "products_sort_by": "Relevance"})
    url = ("https://api.audible.com/1.0/catalog/products?"
           + base + "&response_groups=" + rg)

    text, err = http_get(url, extra_headers=AUDIBLE_API_HDRS)
    if not text:
        return [], err

    try:
        data = json.loads(text)
    except Exception as e:
        return [], "JSON: " + text_type(e)

    products = data.get("products", [])
    results = []
    for p in products:
        asin    = p.get("asin", "")
        title_v = p.get("title", "")
        subtitle = p.get("subtitle", "")
        if subtitle: title_v = title_v + ": " + subtitle
        if not asin or not title_v or title_v.lower() in ("audible", "audible.com", ""):
            continue

        authors   = [c.get("name","") for c in p.get("authors",  []) if c.get("name")]
        narrators = [c.get("name","") for c in p.get("narrators", []) if c.get("name")]

        cover = ""
        imgs = p.get("product_images", {})
        for sz in [2400, 1215, 500, 250]:
            k = text_type(sz)
            if k in imgs:
                cover = re.sub(r"\._[A-Z0-9,_]+_\.", ".", imgs[k])
                break

        runtime_min = p.get("runtime_length_min", 0) or 0
        if runtime_min:
            h, m = runtime_min // 60, runtime_min % 60
            dur = "{0}h{1:02d}m".format(h, m) if h else "{0}m".format(m)
        else:
            dur = ""

        rel_date = (p.get("release_date","") or p.get("issue_date","")
                    or p.get("publication_datetime","") or "")[:10]
        rel_year = _year(rel_date)

        copy_raw = text_type(p.get("copyright_year","") or p.get("copyright","") or "")
        copy_yr  = copy_raw.strip()
        if copy_yr and not re.match(r"^\d{4}$", copy_yr):
            m2 = re.search(r"(\d{4})", copy_yr)
            copy_yr = m2.group(1) if m2 else ""

        publisher = (p.get("publisher_name","") or p.get("publisher","")
                     or p.get("publishing_house",""))
        series_name, book_number = _extract_series_info(p)

        # Description from search result (may be truncated — audnex will give full)
        desc = _strip_tags(text_type(
            p.get("publisher_summary","") or
            p.get("merchandising_summary","") or ""))
        desc = re.sub(r"\s{2,}", " ", desc).strip()

        results.append({
            "title":           title_v,
            "author":          ", ".join(authors),
            "narrator":        ", ".join(narrators),
            "cover_url":       cover,
            "runtime":         dur,
            "url":             "https://www.audible.com/pd/" + asin if asin else "",
            "audible_url":     "https://www.audible.com/pd/" + asin if asin else "",
            "year":            rel_year,
            "asin":            asin,
            "publisher":       publisher,
            "series":          series_name,
            "book_number":     book_number,
            "copyright":       copy_yr,
            "audio_copyright": rel_year or copy_yr,
            "release_date":    rel_date,
            "chapters":        "",   # filled by audnex on double-click
            "duration":        dur,
            "description":     desc,
            "_source":         "audible_api",
        })
    return results, ""


def _audible_api_detail(asin):
    """
    Fetch full detail for one ASIN.
    Uses audnex.us as primary (full description + chapters),
    falls back to api.audible.com.
    """
    # ── 1. audnex.us (best source for description + chapters) ─────────────
    meta, err = _audnex_detail(asin)
    if meta.get("description") or meta.get("chapters"):
        return meta, ""

    # ── 2. Audible catalogue API fallback ─────────────────────────────────
    rg = ("product_desc,contributors,product_attrs,"
          "media,product_details,chapter_info,category_ladders,series,rating")
    url = ("https://api.audible.com/1.0/catalog/products/{0}?"
           "response_groups={1}").format(asin, rg)

    text, err2 = http_get(url, extra_headers=AUDIBLE_API_HDRS)
    meta = _empty()
    if not text:
        return meta, err2

    try:
        data = json.loads(text)
    except Exception:
        return meta, "JSON parse error"

    p = data.get("product", data)
    if not isinstance(p, dict):
        return meta, "Unexpected response"

    title_v  = p.get("title", "")
    subtitle = p.get("subtitle", "")
    if subtitle: title_v += ": " + subtitle
    if not title_v or title_v.lower() in ("audible", "audible.com"):
        return meta, "Bad title"
    meta["title"] = title_v
    meta["asin"] = asin
    meta["audible_url"] = "https://www.audible.com/pd/" + asin

    authors   = [c.get("name","") for c in p.get("authors",  []) if c.get("name")]
    narrators = [c.get("name","") for c in p.get("narrators", []) if c.get("name")]
    meta["author"]   = ", ".join(authors)
    meta["narrator"] = ", ".join(narrators)
    meta["publisher"] = (p.get("publisher_name","") or p.get("publisher",""))
    meta["series"], meta["book_number"] = _extract_series_info(p)

    imgs = p.get("product_images", {})
    for sz in [2400, 1215, 500, 250]:
        k = text_type(sz)
        if k in imgs:
            meta["cover_url"] = re.sub(r"\._[A-Z0-9,_]+_\.", ".", imgs[k])
            break

    runtime_min = p.get("runtime_length_min", 0) or 0
    if runtime_min:
        h, m = runtime_min // 60, runtime_min % 60
        meta["duration"] = "{0}h{1:02d}m".format(h, m) if h else "{0}m".format(m)

    rel_date = (p.get("release_date","") or p.get("issue_date",""))[:10]
    meta["release_date"]    = rel_date
    meta["audio_copyright"] = _year(rel_date)
    copy_raw = text_type(p.get("copyright_year","") or p.get("copyright","") or "")
    copy_yr  = copy_raw.strip()
    if copy_yr and not re.match(r"^\d{4}$", copy_yr):
        m2 = re.search(r"(\d{4})", copy_yr)
        copy_yr = m2.group(1) if m2 else ""
    meta["copyright"] = copy_yr
    if not meta["audio_copyright"]:
        meta["audio_copyright"] = copy_yr

    meta["chapters"] = _extract_chapter_count(p)
    if not meta["chapters"]:
        meta["chapters"], _ = _audible_chapter_count(asin)

    desc = _strip_tags(text_type(
        p.get("publisher_summary","") or p.get("merchandising_summary","") or ""))
    meta["description"] = re.sub(r"\s{2,}", " ", desc).strip()

    return meta, ""
    query = (title + " " + author).strip()
    if PY3:
        from urllib.parse import urlencode as _ue
    else:
        from urllib import urlencode as _ue

    # response_groups must be comma-separated, NOT url-encoded commas
    # editorial_reviews is NOT a valid group — description comes from product_desc
    rg = ("product_desc,contributors,product_attrs,"
          "media,product_details,category_ladders,series,rating")
    base = _ue({"keywords": query, "num_results": "10",
                "products_sort_by": "Relevance"})
    url = ("https://api.audible.com/1.0/catalog/products?"
           + base + "&response_groups=" + rg)

    text, err = http_get(url, extra_headers=AUDIBLE_API_HDRS)
    if not text:
        return [], err

    try:
        data = json.loads(text)
    except Exception as e:
        return [], "JSON: " + text_type(e)

    products = data.get("products", [])
    results = []
    for p in products:
        asin    = p.get("asin", "")
        title_v = p.get("title", "")
        subtitle = p.get("subtitle", "")
        if subtitle: title_v = title_v + ": " + subtitle
        if not asin or not title_v or title_v.lower() in ("audible", "audible.com", ""):
            continue

        authors   = [c.get("name","") for c in p.get("authors",  []) if c.get("name")]
        narrators = [c.get("name","") for c in p.get("narrators", []) if c.get("name")]

        # Cover
        cover = ""
        imgs = p.get("product_images", {})
        for sz in [2400, 1215, 500, 250]:
            k = text_type(sz)
            if k in imgs:
                cover = re.sub(r"\._[A-Z0-9,_]+_\.", ".", imgs[k])
                break

        # Duration
        runtime_min = p.get("runtime_length_min", 0) or 0
        if runtime_min:
            h, m = runtime_min // 60, runtime_min % 60
            dur = "{0}h{1:02d}m".format(h, m) if h else "{0}m".format(m)
        else:
            dur = ""

        # Release date
        rel_date = (p.get("release_date","") or p.get("issue_date","")
                    or p.get("publication_datetime","") or "")[:10]
        rel_year = _year(rel_date)

        # Copyright year
        copy_raw = text_type(p.get("copyright_year","") or p.get("copyright","") or "")
        copy_yr  = copy_raw.strip()
        if copy_yr and not re.match(r"^\d{4}$", copy_yr):
            m2 = re.search(r"(\d{4})", copy_yr)
            copy_yr = m2.group(1) if m2 else ""

        # Publisher / series
        publisher = (p.get("publisher_name","") or p.get("publisher","")
                     or p.get("publishing_house",""))
        series_name, book_number = _extract_series_info(p)

        # Chapters
        plan_chapters = p.get("plan_chapters", [])
        chapter_count = text_type(len(plan_chapters)) if plan_chapters else ""

        # Description — product_desc group returns publisher_summary
        desc = _strip_tags(text_type(
            p.get("publisher_summary","") or
            p.get("merchandising_summary","") or ""))
        desc = re.sub(r"\s{2,}", " ", desc).strip()

        results.append({
            "title":           title_v,
            "author":          ", ".join(authors),
            "narrator":        ", ".join(narrators),
            "cover_url":       cover,
            "runtime":         dur,
            "url":             "https://www.audible.com/pd/" + asin if asin else "",
            "audible_url":     "https://www.audible.com/pd/" + asin if asin else "",
            "year":            rel_year,
            "asin":            asin,
            "publisher":       publisher,
            "series":          series_name,
            "book_number":     book_number,
            "copyright":       copy_yr,
            "audio_copyright": rel_year or copy_yr,
            "release_date":    rel_date,
            "chapters":        chapter_count,
            "duration":        dur,
            "description":     desc,
            "_source":         "audible_api",
        })
    return results, ""


def scrape_audible_page(asin):
    """
    Scrape the Audible product page HTML directly to get:
    - Full description (not truncated)
    - Chapter count
    Returns (description, chapters) strings.
    """
    url = "https://www.audible.com/pd/" + asin
    html, err = http_get(url)
    if not html:
        return "", "", "HTTP error: " + err

    desc = ""
    chapters = ""

    if HAS_BS4:
        soup = BeautifulSoup(html, "html.parser")

        # Description — try multiple selectors in order of reliability
        for sel in [
            "div.bc-section div[class*='productPublisherSummary']",
            "div[class*='publisher-summary']",
            "div.bc-box div.bc-text span",
            "[data-module-id='product-description'] div.bc-box",
            "div[id*='product-description']",
            "div.bc-expander-content",
        ]:
            el = soup.select_one(sel)
            if el:
                # Preserve paragraph breaks
                for tag in el.find_all(["p","br"]):
                    tag.insert_after("\n")
                text = el.get_text(" ").strip()
                text = re.sub(r"\n{3,}", "\n\n", text)
                text = re.sub(r"[ \t]+", " ", text)
                if len(text) > 100:
                    desc = text
                    break

        # Also try JSON-LD which often has full description
        if not desc:
            for script in soup.select("script[type='application/ld+json']"):
                try:
                    data = json.loads(script.string or "")
                    if isinstance(data, list): data = data[0]
                    d = data.get("description","")
                    if d and len(d) > len(desc):
                        desc = re.sub(r"<[^>]+>","",d).strip()
                except Exception:
                    pass

        # Chapters — look for chapter list or TOC
        toc = (soup.select("li[class*='chapter']") or
               soup.select("div[class*='chapterRow']") or
               soup.select("span[class*='chapterTitle']") or
               soup.select("li.bc-list-item[class*='chapter']"))
        if toc:
            chapters = text_type(len(toc))

    else:
        # Regex fallback — find description in page source
        # Try common patterns used by Audible
        for pat in [
            r'class="[^"]*publisher-summary[^"]*"[^>]*>(.*?)</div>',
            r'"description"\s*:\s*"((?:[^"\\]|\\.){200,})"',
            r'<div[^>]+bc-expander-content[^>]*>(.*?)</div>',
        ]:
            m = re.search(pat, html, re.S | re.I)
            if m:
                candidate = re.sub(r"<[^>]+>", "", m.group(1)).strip()
                candidate = re.sub(r"\\n", "\n", candidate)
                candidate = re.sub(r"\\u003c[^\\]*\\u003e", "", candidate)
                if len(candidate) > 100:
                    desc = candidate
                    break

        # Chapters via regex
        ch_matches = re.findall(r'class="[^"]*chapter[^"]*"', html, re.I)
        if ch_matches:
            chapters = text_type(len(ch_matches))

    desc = desc.strip()
    return desc, chapters, ""


def search_audible(title, author=""):
    """Try Audible API first, fall back to HTML scrape."""
    # ── API approach (preferred) ──────────────────────────────────────────
    results, err = _audible_api_search(title, author)
    if results:
        return results, ""

    # ── HTML scrape fallback ──────────────────────────────────────────────
    q = (title+" "+author).strip()
    url = ("https://www.audible.com/search?keywords={0}"
           "&ipRedirectOverride=true&overrideBaseCountry=true").format(
        quote(q.encode("utf-8")))
    html,err2 = http_get(url)
    if not html: return [],"Audible API: "+err+"  HTML: "+err2

    results = []
    if HAS_BS4:
        soup = BeautifulSoup(html,"html.parser")
        items = (soup.select("li.bc-list-item.productListItem") or
                 soup.select("[data-asin]"))
        for item in items[:10]:
            try:
                r={"title":"","author":"","narrator":"","cover_url":"",
                   "runtime":"","url":"","year":"","asin":"",
                   "publisher":"","copyright":"","audio_copyright":"",
                   "release_date":"","chapters":"","duration":"","description":""}
                link=(item.select_one("h3 a") or item.select_one("a[href*='/pd/']"))
                if not link: continue
                r["title"]=link.get_text(strip=True)
                href=link.get("href","")
                if href.startswith("/"): href="https://www.audible.com"+href
                r["url"]=href.split("?")[0]
                m2=re.search(r"/([A-Z0-9]{10})(?:[/?]|$)",r["url"])
                if m2: r["asin"]=m2.group(1)
                for sel in ["li.authorLabel","[class*='authorLabel']"]:
                    el=item.select_one(sel)
                    if el:
                        a=el.select_one("a")
                        r["author"]=re.sub(r"^By:\s*","",(a or el).get_text(strip=True),flags=re.I); break
                for sel in ["li.narratorLabel","[class*='narratorLabel']"]:
                    el=item.select_one(sel)
                    if el:
                        a=el.select_one("a")
                        r["narrator"]=re.sub(r"^Narrated by:\s*","",(a or el).get_text(strip=True),flags=re.I); break
                img=(item.select_one("img.bc-image-inset-border") or
                     item.select_one("img[src*='m.media-amazon']"))
                if img: r["cover_url"]=img.get("src","")
                rt=item.select_one("li.runtimeLabel") or item.select_one("[class*='runtimeLabel']")
                if rt: r["runtime"]=re.sub(r"Length:\s*","",rt.get_text(strip=True),flags=re.I).strip()
                for sel in ["[class*='releaseDateLabel']","li.releaseDateLabel"]:
                    el=item.select_one(sel)
                    if el: r["year"]=_year(el.get_text()); r["audio_copyright"]=r["year"]; break
                if r["title"]: results.append(r)
            except: continue
    else:
        seen=set()
        for m in re.finditer(r'href="(/pd/([^"?]+))"[^>]*>\s*([^<]{4,120})\s*</a>',html):
            href,_,t=m.group(1),m.group(2),m.group(3).strip()
            full="https://www.audible.com"+href
            if full not in seen and len(t)>3:
                seen.add(full); results.append({
                    "title":t,"url":full,"author":"","narrator":"","cover_url":"",
                    "runtime":"","year":"","asin":"","publisher":"","copyright":"",
                    "audio_copyright":"","release_date":"","chapters":"",
                    "duration":"","description":"","_source":"audible_html"})
                if len(results)>=8: break
    return results,""


# ── Open Library ──────────────────────────────────────────────────────────
def search_open_library(title, author=""):
    q=(title+" "+author).strip()
    url="https://openlibrary.org/search.json?q={0}&limit=8".format(quote(q.encode("utf-8")))
    text,err=http_get(url)
    if not text: return [],err
    try: data=json.loads(text)
    except: return [],"JSON error"
    results=[]
    for doc in data.get("docs",[])[:8]:
        cid=doc.get("cover_i")
        cover="https://covers.openlibrary.org/b/id/{0}-L.jpg".format(cid) if cid else ""
        au=(doc.get("author_name") or [""])[0]
        yr=text_type(doc.get("first_publish_year",""))
        work_key = doc.get("key", "")
        work_url = "https://openlibrary.org" + work_key if work_key else ""
        results.append({"title":doc.get("title",""),"author":au,"narrator":"",
                         "cover_url":cover,"runtime":"","url":work_url,"publisher":"",
                         "year":yr,"description":"","work_key":work_key,
                         "_source":"openlibrary"})
    return results,""


def fetch_open_library_description(work_key):
    """Fetch a selected Open Library work description on demand."""
    if not work_key:
        return "", "No Open Library work key"
    text, err = http_get("https://openlibrary.org{0}.json".format(work_key), timeout=10)
    if not text:
        return "", err
    try:
        data = json.loads(text)
        desc = data.get("description", "")
        if isinstance(desc, dict):
            desc = desc.get("value", "")
        return text_type(desc).strip(), ""
    except Exception as e:
        LOG.exception("Open Library detail parse failed: %s", work_key)
        return "", "JSON error: " + text_type(e)


# ── Google Books ──────────────────────────────────────────────────────────
def search_google_books(title, author=""):
    q="intitle:{0}".format(title)+( "+inauthor:{0}".format(author) if author else "")
    url=("https://www.googleapis.com/books/v1/volumes?q={0}"
         "&maxResults=6&printType=books").format(quote(q.encode("utf-8")))
    text,err=http_get(url)
    if not text: return [],err
    try: data=json.loads(text)
    except: return [],"JSON error"
    results=[]
    for item in data.get("items",[])[:8]:
        vi=item.get("volumeInfo",{})
        cover=vi.get("imageLinks",{}).get("thumbnail","").replace("http://","https://")
        desc=re.sub(r"<[^>]+>","",vi.get("description","")).strip()[:500]
        yr=vi.get("publishedDate","")[:4]
        results.append({"title":vi.get("title",""),
                         "author":", ".join(vi.get("authors",[])),
                         "narrator":"","cover_url":cover,"runtime":"","url":"",
                         "publisher":vi.get("publisher",""),"year":yr,
                         "description":desc,"_source":"googlebooks"})
    return results,""


# ── Big Finish and Doctor Who reference sources ────────────────────────────
def _mediawiki_search(base_url, title, author, source_name):
    """Search a MediaWiki catalogue and return selectable article results.

    Args:
        base_url: Wiki origin, such as ``https://tardis.wiki``.
        title: Book or audio story title supplied by the user.
        author: Optional creator name used to narrow the search phrase.
        source_name: Result source tag identifying the wiki.

    Returns:
        A tuple containing result dictionaries and a safe error message.
    """
    query = (title + " " + author).strip()
    endpoint = base_url + "/api.php?action=query&list=search&format=json&srlimit=5&srsearch="
    text, error = http_get(endpoint + quote(query.encode("utf-8")), timeout=12)
    if not text and source_name == "tardis_wiki":
        # TARDIS Wiki blocks API requests for this client, while its normal
        # MediaWiki search page remains available.
        search_url = base_url + "/index.php?" + urlencode({"search": query, "fulltext": "Search"})
        text, error = http_get(search_url, timeout=12,
                               extra_headers={"User-Agent": "Mozilla/5.0"})
        if text:
            return _parse_mediawiki_search_results(text, base_url, source_name), ""
    if not text:
        LOG.info("Reference wiki search unavailable: source=%s error=%s", source_name, error)
        return [], error
    try:
        search_rows = json.loads(text).get("query", {}).get("search", [])
    except Exception:
        LOG.exception("Reference wiki search returned invalid JSON: source=%s", source_name)
        return [], "Invalid search response"

    results = []
    for row in search_rows[:5]:
        page_title = text_type(row.get("title") or "").strip()
        if not page_title:
            continue
        page_path = quote(page_title.replace(" ", "_"), safe="()_-")
        results.append({
            "title": page_title,
            "author": "",
            "url": base_url + "/wiki/" + page_path,
            "description": _strip_tags(row.get("snippet", "")),
            "_source": source_name,
        })
    return results, ""


def _parse_mediawiki_search_results(html, base_url, source_name):
    """Extract selectable article links from a MediaWiki full-text results page.

    Args:
        html: HTML returned by the wiki's native full-text search page.
        base_url: Wiki origin used to resolve relative article URLs.
        source_name: Provider identifier attached to each result.

    Returns:
        Up to five result dictionaries in the shared metadata-provider format.
    """
    if not HAS_BS4:
        LOG.warning("Cannot parse MediaWiki search results without BeautifulSoup: source=%s", source_name)
        return []
    soup = BeautifulSoup(html, "html.parser")
    result_nodes = soup.select(".mw-search-result")
    results = []
    seen = set()
    for node in result_nodes:
        link = node.select_one(".mw-search-result-heading a")
        if not link:
            continue
        page_title = link.get_text(" ", strip=True)
        href = link.get("href", "")
        if href.startswith("/"):
            full_url = base_url + href
        elif href.startswith("http://") or href.startswith("https://"):
            full_url = href
        else:
            continue
        if not page_title or full_url in seen:
            continue
        seen.add(full_url)
        snippet = node.select_one(".searchresult")
        results.append({
            "title": page_title,
            "author": "",
            "url": full_url,
            "description": snippet.get_text(" ", strip=True) if snippet else "",
            "_source": source_name,
        })
        if len(results) >= 5:
            break
    return results


def search_tardis_wiki(title, author=""):
    """Search the TARDIS Wiki for Doctor Who audio story records."""
    return _mediawiki_search("https://tardis.wiki", title, author, "tardis_wiki")


def search_tardis_fandom(title, author=""):
    """Search the TARDIS Fandom wiki for Doctor Who audio story records."""
    return _mediawiki_search("https://tardis.fandom.com", title, author, "tardis_fandom")


def search_big_finish(title, author=""):
    """Search Big Finish release pages and return official catalogue matches.

    Args:
        title: Release title entered in the app.
        author: Optional writer name included in the search query.

    Returns:
        A (result rows, error) tuple compatible with other search providers.
    """
    query = (title + " " + author).strip()
    # The site's search route returns static page furniture; autocomplete
    # results come from its JSON endpoint and must be queried directly.
    endpoint = "https://www.bigfinish.com/api/search"
    payload, request_error = http_post_json(
        endpoint, {"q": query}, timeout=15,
        extra_headers={"Accept": "application/json", "Content-Type": "application/json"},
        json_body=True)
    if not payload:
        LOG.info("Big Finish search API unavailable: %s", request_error)
        return [], request_error
    try:
        data = json.loads(payload)
    except Exception:
        LOG.exception("Big Finish search API returned invalid JSON")
        return [], "Invalid Big Finish search response"
    hits = [hit for hit in data.get("hits", [])
            if hit.get("indexUid") == "audiobook_models"]
    query_terms = [term.lower() for term in re.findall(r"[a-z0-9]+", query)]
    def relevance(hit):
        """Rank release hits by query-word coverage and exact title match."""
        name = text_type(hit.get("name") or "").lower()
        words = set(re.findall(r"[a-z0-9]+", name))
        overlap = sum(1 for term in query_terms if term in words)
        return (overlap, name == query.lower(), name.startswith(query.lower()))
    hits.sort(key=relevance, reverse=True)
    results = []
    for hit in hits:
        slug = text_type(hit.get("release_slug") or "").strip()
        release_title = text_type(hit.get("name") or "").strip()
        if not slug or not release_title:
            continue
        description = text_type(hit.get("description") or "").strip()
        results.append({"title": release_title, "author": "", "url":
                        "https://www.bigfinish.com/releases/v/" + slug,
                        "description": description,
                        "_source": "bigfinish"})
        if len(results) >= 5:
            break
    return results, ""


def _release_duration(value):
    """Normalize a duration string, including plain minute counts."""
    value = text_type(value or "").strip()
    hour_match = re.search(r"(\d+)\s*(?:hours?|hrs?|h)\b", value, re.IGNORECASE)
    minute_match = re.search(r"(\d+)\s*(?:minutes?|mins?|m)\b", value, re.IGNORECASE)
    if hour_match or minute_match:
        hours = int(hour_match.group(1)) if hour_match else 0
        minutes = int(minute_match.group(1)) if minute_match else 0
        hours += minutes // 60
        remaining = minutes % 60
        return "{0}h{1:02d}m".format(hours, remaining) if hours else "{0}m".format(remaining)
    return _parse_duration(value)


def _big_finish_release_data(soup):
    """Read Big Finish releaseData embedded in its Next.js page payload.

    Args:
        soup: Parsed Big Finish product page.

    Returns:
        The decoded releaseData mapping, or an empty mapping when unavailable.
    """
    for script in soup.find_all("script"):
        script_text = script.string or script.get_text()
        marker = "self.__next_f.push("
        marker_at = script_text.find(marker)
        if marker_at < 0:
            continue
        payload_start = marker_at + len(marker)
        payload_end = script_text.rfind(")")
        if payload_end <= payload_start:
            continue
        try:
            flight_payload = json.loads(script_text[payload_start:payload_end])
            flight_text = flight_payload[1]
            data_marker = '"releaseData":'
            data_at = flight_text.find(data_marker)
            if data_at < 0:
                continue
            data_start = flight_text.find("{", data_at)
            if data_start < 0:
                continue
            release_data, _ = json.JSONDecoder().raw_decode(flight_text[data_start:])
            if isinstance(release_data, dict):
                return release_data
        except (ValueError, TypeError, IndexError, KeyError):
            LOG.debug("Could not decode Big Finish embedded release data", exc_info=True)
    return {}


@lru_cache(maxsize=32)
def _fetch_source_page_html(url, source_name):
    """Capture selected source-page content once and cache it for this run.

    Wiki article HTML is requested through MediaWiki's parse API, which avoids
    Cloudflare-blocked page navigation while returning rendered section markup.
    Args:
        url: Canonical article URL selected in search results.
        source_name: Provider identifier used to determine the API host.

    Returns:
        A pair of (rendered article HTML, safe error message).
    """
    parsed_url = urlsplit(url)
    if source_name == "bigfinish":
        return http_get(url, timeout=15)
    page_marker = "/wiki/"
    if page_marker not in parsed_url.path:
        return "", "Selected result is not a wiki article URL"
    page_title = unquote(parsed_url.path.split(page_marker, 1)[1]).replace("_", " ")
    endpoint = "{0}://{1}/api.php?{2}".format(
        parsed_url.scheme, parsed_url.netloc,
        urlencode({"action": "parse", "page": page_title, "prop": "text", "format": "json"}))
    response, error = http_get(
        endpoint, timeout=15,
        extra_headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    if not response:
        return "", error
    try:
        parsed = json.loads(response).get("parse", {})
        content = parsed.get("text", "")
        if isinstance(content, dict):
            # Older MediaWiki versions wrap rendered HTML in a '*' field.
            content = content.get("*", "")
        if not content:
            LOG.info("Reference parse API returned no article HTML: source=%s", source_name)
            return "", "Article content unavailable"
        return text_type(content), ""
    except (ValueError, TypeError, AttributeError):
        LOG.exception("Reference parse API returned invalid data: source=%s", source_name)
        return "", "Invalid article response"


def _extract_wiki_section(soup, section_name):
    """Collect paragraph and list text under one wiki heading.

    Args:
        soup: Parsed TARDIS Wiki or Fandom article.
        section_name: Visible heading text to locate, such as Cast.

    Returns:
        Plain text contained in that heading's section, or an empty string.
    """
    root = soup.select_one(".mw-parser-output") or soup
    wanted = re.sub(r"[^a-z0-9]+", " ", section_name.lower()).strip()
    headings = root.find_all(["h2", "h3"])
    for heading in headings:
        label = re.sub(r"[^a-z0-9]+", " ", heading.get_text(" ", strip=True).lower()).strip()
        if not label.startswith(wanted):
            continue
        content = []
        for sibling in heading.find_next_siblings():
            if sibling.name in ("h2", "h3"):
                break
            if sibling.name in ("ul", "ol"):
                content.extend(item.get_text(" ", strip=True)
                               for item in sibling.find_all("li", recursive=False))
            elif sibling.name in ("p", "dl", "table"):
                text = sibling.get_text(" ", strip=True)
                if text:
                    content.append(text)
        return "\n".join(line for line in content if line)
    return ""


def _format_source_description(sections):
    """Join nonempty named metadata sections in a readable description.

    Args:
        sections: Ordered pairs of section heading and extracted plain text.

    Returns:
        Labeled sections separated by blank lines.
    """
    return "\n\n".join(
        heading + ":\n" + text.strip()
        for heading, text in sections if text and text.strip())


def fetch_big_finish_detail(url):
    """Extract supported book fields from one official Big Finish release.

    Args:
        url: Big Finish ``/releases/v/`` product page.

    Returns:
        A metadata dictionary using only fields supported by the app.
    """
    meta = _empty()
    html, error = _fetch_source_page_html(url, "bigfinish")
    if not html:
        LOG.info("Big Finish release detail unavailable: %s", error)
        return meta
    if not HAS_BS4:
        return meta
    soup = BeautifulSoup(html, "html.parser")
    release_data = _big_finish_release_data(soup)
    heading = soup.select_one("main h1") or soup.select_one("h1")
    page_title = text_type(release_data.get("title") or "").strip()
    if not page_title and heading:
        page_title = heading.get_text(" ", strip=True)
    release_number = text_type(release_data.get("release_number") or "").strip()
    number_match = re.search(r"\((\d+)\)\s*$", page_title)
    if number_match:
        meta["book_number"] = number_match.group(1)
        page_title = page_title[:number_match.start()].strip()
    elif release_number:
        meta["book_number"] = release_number
    if page_title:
        meta["title"] = page_title

    page_text = soup.get_text(" ", strip=True)
    writer_match = re.search(r"Written\s+By\s*:\s*(.+?)(?=\s+Starring\s*:|\s+Duration\s*:|$)",
                             page_text, re.IGNORECASE)
    duration_match = re.search(r"Duration\s*:\s*(\d+\s*(?:hours?|hrs?|minutes?|mins?)(?:\s*\d*\s*(?:minutes?|mins?))?)",
                               page_text, re.IGNORECASE)
    release_match = re.search(r"Released\s+([A-Za-z]+\s+\d{4}|\d{4}-\d{2}-\d{2})",
                              page_text, re.IGNORECASE)
    if writer_match:
        meta["author"] = writer_match.group(1).strip(" .")
    if duration_match:
        meta["duration"] = _release_duration(duration_match.group(1))
    production = release_data.get("production_credits", {})
    technical = production.get("technical_details", {}) if isinstance(production, dict) else {}
    recorded_on = text_type(technical.get("recorded_on") or "").strip()
    copyright_source_date = recorded_on or (release_match.group(1).strip() if release_match else "")
    if copyright_source_date:
        meta["copyright"] = _year(copyright_source_date)
    meta["publisher"] = "Big Finish Productions"

    for link in soup.select('a[href*="/ranges/"], a[href*="/collections/"]'):
        series = link.get_text(" ", strip=True)
        if series:
            meta["series"] = series
            break
    about = release_data.get("about", {})
    about_html = about.get("summary", "") if isinstance(about, dict) else ""
    about_text = BeautifulSoup(text_type(about_html or ""), "html.parser").get_text("\n", strip=True)
    cast = release_data.get("cast", [])
    cast_lines = []
    if isinstance(cast, list):
        for entry in cast:
            if not isinstance(entry, dict):
                continue
            performer = text_type(entry.get("display_name") or entry.get("name") or "").strip()
            role = text_type(entry.get("label") or "").strip()
            if performer:
                cast_lines.append("{0} ({1})".format(performer, role) if role else performer)
    meta["description"] = _format_source_description([
        ("About", about_text), ("Cast", "\n".join(cast_lines))])
    image = soup.select_one('meta[property="og:image"]')
    if image:
        meta["cover_url"] = (image.get("content") or "").strip()
    meta["audible_url"] = ""
    return meta


def fetch_reference_wiki_detail(url, source_name):
    """Extract selected release fields and description sections from a wiki.

    Args:
        url: Selected TARDIS Wiki or Fandom article URL.
        source_name: Source tag used to select the proper wiki domain.

    Returns:
        Metadata containing supported fields from the selected wiki article.
    """
    meta = _empty()
    html, error = _fetch_source_page_html(url, source_name)
    if not html:
        LOG.info("Reference article unavailable: source=%s error=%s", source_name, error)
        return meta
    if not HAS_BS4:
        return meta
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("#firstHeading") or soup.select_one("h1")
    if heading:
        meta["title"] = re.sub(r"\s*\((?:audio story|audio drama)\)\s*$", "",
                               heading.get_text(" ", strip=True), flags=re.IGNORECASE)

    def normalized_label(text):
        """Normalize infobox keys so minor wiki wording differences map alike."""
        return re.sub(r"[^a-z0-9]+", " ", text_type(text).lower()).strip()

    aliases = {
        "author": {"writer", "written by", "script by"},
        "narrator": {"narrator", "read by"},
        "series": {"series", "range", "audio range", "release range"},
        "book_number": {"release number", "range number", "story number"},
        "copyright": {"release date", "released"},
        "duration": {"duration", "running time"},
    }
    # Support legacy table infoboxes and newer PortableInfobox data blocks.
    rows = soup.select("table.infobox tr, table.wikitable tr, div.pi-item[data-source]")
    for row in rows:
        key_node = row.select_one(".pi-data-label") or row.find(["th", "td"])
        value_node = row.select_one(".pi-data-value") if key_node else None
        if key_node and not value_node:
            value_node = key_node.find_next_sibling(["td", "th"])
        if not key_node or not value_node:
            continue
        key = normalized_label(key_node.get_text(" ", strip=True))
        value = value_node.get_text(" ", strip=True)
        for field, names in aliases.items():
            if key in names and value and not meta.get(field):
                meta[field] = value

    if meta.get("duration"):
        meta["duration"] = _release_duration(meta["duration"])
    if meta.get("copyright"):
        meta["copyright"] = _year(meta["copyright"])
    if meta.get("book_number"):
        number_match = re.search(r"\d+(?:\.\d+)?", meta["book_number"])
        meta["book_number"] = number_match.group(0) if number_match else ""

    publisher_summary = _extract_wiki_section(soup, "Publisher's summary")
    cast_text = _extract_wiki_section(soup, "Cast")
    meta["description"] = _format_source_description([
        ("Publisher's summary", publisher_summary), ("Cast", cast_text)])
    return meta


# ── Combined search ────────────────────────────────────────────────────────
def search_book_cave(title, author=""):
    """Find selectable Book Cave listings by title or author.

    Args:
        title: Full or abbreviated book title.
        author: Author name, used as the query when no title was supplied.

    Returns:
        A pair of result rows and an error message.
    """
    if not HAS_BS4:
        return [], "Beautiful Soup is unavailable"
    query = title.strip() or author.strip()
    if not query:
        return [], ""
    base = "https://mybookcave.com"
    html, error = http_get(base + "/?" + urlencode({"s": query}), timeout=12)
    if not html:
        return [], error
    terms = set(re.findall(r"\w+", title.lower()))
    results = []
    soup = BeautifulSoup(html, "html.parser")
    for link in soup.select('article h2.title a[href*="/mybookratings/rated-book/"]'):
        parts = urlsplit(link["href"])
        match = re.fullmatch(r"/mybookratings/rated-book/([^/]+)/?", parts.path)
        if parts.netloc not in ("", "mybookcave.com") or not match:
            continue
        label = link.get_text(" ", strip=True)
        words = set(re.findall(r"\w+", (label + " " + unquote(match.group(1))).lower()))
        if not terms.issubset(words):
            continue
        url = base + parts.path.rstrip("/") + "/"
        results.append({"title": label, "url": url, "_source": "bookcave"})
    return results, ""


def fetch_book_cave_detail(url):
    """Extract book title, author, cover and description from a Book Cave listing.

    Args:
        url: Canonical Book Cave result URL.

    Returns:
        Form metadata with audiobook-specific fields left empty.
    """
    meta = _empty()
    html, error = http_get(url, timeout=15)
    if not html:
        LOG.info("Book Cave detail unavailable: %s", error)
        return meta
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one("h1.title")
    author = soup.select_one(".author .value")
    cover = soup.select_one('meta[property="og:image"]')
    description = soup.select(".description > p, .description > ul > li, .description > ol > li")
    if title:
        meta["title"] = title.get_text(" ", strip=True)
    if author:
        meta["author"] = author.get_text(" ", strip=True)
    if cover:
        meta["cover_url"] = cover.get("content", "")
    meta["description"] = "\n\n".join(node.get_text(" ", strip=True) for node in description)
    return meta


def search_all(title, author="", cb=None):
    """Search existing book catalogues and Doctor Who audio references together.

    Args:
        title: Title or series text entered in the search box.
        author: Optional author/contributor constraint.
        cb: Optional callback receiving progress messages.

    Returns:
        A tuple of (combined result rows, source summary, safe error text).
    """
    from concurrent.futures import ThreadPoolExecutor

    providers = [
        ("Audible", search_audible),
        ("Open Library", search_open_library),
        ("Google Books", search_google_books),
        ("Book Cave", search_book_cave),
        ("Big Finish", search_big_finish),
        ("TARDIS Wiki", search_tardis_wiki),
        ("TARDIS Fandom", search_tardis_fandom),
    ]
    if cb:
        cb("Searching Audible, book catalogues, Big Finish, and Doctor Who wikis ...")
    combined = []
    errors = []
    with ThreadPoolExecutor(max_workers=len(providers)) as executor:
        futures = [executor.submit(provider, title, author) for _, provider in providers]
        for (label, _), future in zip(providers, futures):
            try:
                rows, error = future.result()
                combined.extend(rows[:10])
                if error:
                    errors.append(label + ": " + error)
            except Exception as exc:
                LOG.exception("Metadata provider failed: %s", label)
                errors.append(label + ": " + text_type(exc))
    source_names = []
    for result in combined:
        source = result.get("_source", "")
        if source and source not in source_names:
            source_names.append(source)
    if not combined:
        return [], "none", "All sources failed. " + "; ".join(errors[:3])
    return combined, (source_names[0] if len(source_names) == 1 else "multiple"), ""


# ══════════════════════════════════════════════════════════════════════════
#  BBCode generation
# ══════════════════════════════════════════════════════════════════════════
def _strip_duplicate_series_suffix(title, series, book_number):
    """Remove a trailing title suffix that repeats the selected series and number.

    Args:
        title: Full title from the metadata provider.
        series: Selected series name, if available.
        book_number: Selected series number, if available.

    Returns:
        A clean title for the forum subject, preserving unrelated subtitles.
    """
    title = (title or "").strip() or "Unknown Title"
    series = (series or "").strip()
    book_number = (book_number or "").strip()
    number_match = re.search(r"\d+(?:\.\d+)?", book_number)
    title_parts = re.match(r"^(.*?)(?:\s*[:\u2013\u2014-]\s*)(.+)$", title)
    if series and number_match and title_parts:
        suffix = title_parts.group(2)
        series_pattern = r"(?<!\w){0}(?!\w)".format(re.escape(series))
        book_pattern = r"\bbook\s*#?\s*{0}\b".format(re.escape(number_match.group(0)))
        if (re.search(series_pattern, suffix, re.I) and
                re.search(book_pattern, suffix, re.I)):
            return title_parts.group(1).strip()
    return title


def format_post_subject(author, series, book_number, title):
    """Build the forum subject and remove duplicate Audible series suffixes.

    Format: ``Author - Series Book N - Title`` when series/book data exist.
    If Audible's title repeats the same series and book number after a colon,
    omit that redundant suffix from the subject while preserving full metadata.
    Falls back cleanly when fields are missing::

        Author - Series Book 1 - Title
        Author - Series - Title
        Author - Title
        Title

    Args:
        author: Author name(s), or empty.
        series: Series name, or empty.
        book_number: Book number within the series (e.g. ``1`` or ``Book 1``).
        title: Book title, possibly followed by a duplicate series subtitle.

    Returns:
        Subject string with `` - `` separators between present parts.
    """
    title = _strip_duplicate_series_suffix(title, series, book_number)
    author = (author or "").strip()
    series = (series or "").strip()
    book_number = (book_number or "").strip()

    mid = ""
    if series and book_number:
        # Avoid "Series Book Book 1" when book_number already has a label.
        if re.match(r"(?i)^(?:book\s*|#)", book_number):
            mid = series + " " + book_number
        else:
            mid = series + " Book " + book_number
    elif series:
        mid = series
    elif book_number:
        if re.match(r"(?i)^(?:book\s*|#)", book_number):
            mid = book_number
        else:
            mid = "Book " + book_number

    if author and mid:
        return "{0} - {1} - {2}".format(author, mid, title)
    if author:
        return "{0} - {1}".format(author, title)
    if mid:
        return "{0} - {1}".format(mid, title)
    return title


def _forum_api_session_token(username, password, force_refresh=False):
    """Get an in-memory abook.link session token without logging credentials.

    Args:
        username: Forum username or email used by the API login route.
        password: Forum password supplied by the existing app credential flow.
        force_refresh: Ignore cached token and request a fresh one.

    Returns:
        A tuple of (session token, error text); token is never written to disk.
    """
    if not HAS_REQUESTS:
        return "", "requests package is unavailable"
    now = time.monotonic()
    with _FORUM_API_TOKEN_LOCK:
        cached = _FORUM_API_TOKEN_CACHE
        if (not force_refresh and cached["token"] and
                cached["username"] == username and now - cached["last_used"] < 3500):
            cached["last_used"] = now
            return cached["token"], ""
        try:
            response = _requests_call(
                requests.post, FORUM_API_TOKEN_URL,
                json={"identification": username, "password": password},
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                timeout=15)
        except Exception as exc:
            LOG.exception("Forum API session-token request failed")
            return "", "API token request failed: " + text_type(exc)
        if response.status_code != 200:
            LOG.warning("Forum API token request rejected: status=%s", response.status_code)
            return "", "API token request returned HTTP {0}".format(response.status_code)
        try:
            token = response.json().get("token", "")
        except Exception:
            token = ""
        if not token:
            LOG.error("Forum API token response did not contain a token")
            return "", "API token response did not contain a token"
        cached.update(token=token, username=username, last_used=now)
        LOG.info("Forum API session token acquired and cached in memory")
        return token, ""


def _forum_format_release(payload, username, password):
    """Ask abook.link formatter for canonical subject and post body.

    Args:
        payload: Release fields supported by the forum format endpoint.
        username: Forum login identifier used to obtain a session token.
        password: Forum password used only for the token request.

    Returns:
        A tuple containing formatted result data and an error string.
    """
    if not HAS_REQUESTS:
        return None, "requests package is unavailable"
    for attempt in range(2):
        token, error = _forum_api_session_token(
            username, password, force_refresh=bool(attempt))
        if not token:
            return None, error
        try:
            response = _requests_call(
                requests.post, FORUM_API_FORMAT_URL, json=payload,
                headers={"Authorization": "Token " + token,
                         "Content-Type": "application/json",
                         "Accept": "application/json"}, timeout=20)
        except Exception as exc:
            LOG.exception("Forum API formatter request failed")
            return None, "API formatter request failed: " + text_type(exc)
        if response.status_code == 401 and attempt == 0:
            with _FORUM_API_TOKEN_LOCK:
                _FORUM_API_TOKEN_CACHE.update(token="", username="", last_used=0.0)
            LOG.info("Forum API session expired; refreshing token once")
            continue
        try:
            result = response.json()
        except Exception:
            result = {}
        if response.status_code < 200 or response.status_code >= 300:
            error_data = result.get("error", {}) if isinstance(result, dict) else {}
            error_code = error_data.get("code", "HTTP {0}".format(response.status_code))
            LOG.warning("Forum API formatter rejected fields: status=%s code=%s",
                        response.status_code, error_code)
            return None, "Forum formatter returned {0}".format(error_code)
        if not result.get("valid", True):
            LOG.warning("Forum API formatter validation failed")
            return None, "Forum formatter rejected the release fields"
        subject = result.get("subject", "").strip()
        body = (result.get("body") or result.get("bbcode") or
                result.get("formattedBody") or "").strip()
        if not subject or not body:
            LOG.error("Forum API formatter response omitted subject or body")
            return None, "Forum formatter response omitted subject or body"
        LOG.info("Forum API formatter succeeded: subject_chars=%s body_chars=%s",
                 len(subject), len(body))
        return {"subject": subject, "body": body}, ""
    return None, "Forum API session token was rejected"


def _valid_forum_upload_api_key(api_key):
    """Check key prefix and reject whitespace, controls, and non-ASCII text.

    Args:
        api_key: Candidate key read from config, environment, or user input.

    Returns:
        True when candidate is a single-line developer key token.
    """
    return (api_key.startswith("abook_") and len(api_key) > len("abook_") and
            not any(char.isspace() or ord(char) < 33 or ord(char) > 126
                    for char in api_key))


def _api_plain_notes(text):
    """Remove common BBCode tags before sending plain footer notes to the API.

    Args:
        text: User-selected footer that may contain BBCode tags.

    Returns:
        Footer wording with common formatting, visibility, and link tags removed.
    """
    tags = ("b|i|u|s|color|size|font|url|email|quote|code|list|li|center|left|right|"
            "table|tr|td|th|hide|spoiler|like")
    return re.sub(r"\[/?(?:" + tags + r")(?:\s+|=)[^\]]*\]|\[/?(?:" + tags + r")\]",
                  "", text or "", flags=re.IGNORECASE).strip()


def _forum_upload_api_key():
    """Read saved developer key first, then supported environment variables.

    Returns:
        A saved or environment-provided key, or an empty string when unavailable.
    """
    try:
        with open(API_UPLOAD_KEY_FILE, "r") as source:
            saved_key = source.read().strip()
        if _valid_forum_upload_api_key(saved_key):
            return saved_key
    except IOError:
        pass
    except Exception:
        LOG.exception("Could not read saved forum API key")
    names = ("abookapiuploadkey", "ABOOKAPIUPLOADKEY", "ABOOK_API_UPLOAD_KEY")
    for name in names:
        value = os.environ.get(name, "").strip()
        if _valid_forum_upload_api_key(value):
            return value
    return ""


def _save_forum_upload_api_key(api_key):
    """Save a developer publish key to a private per-user config file.

    Args:
        api_key: Developer API key supplied by the user.

    Returns:
        True when an owner-only key file was saved, otherwise False.
    """
    key = (api_key or "").strip()
    if not _valid_forum_upload_api_key(key):
        return False
    descriptor = None
    temporary = ""
    try:
        descriptor, temporary = tempfile.mkstemp(prefix=".api_upload_key.", dir=CONFIG_DIR)
        # Windows files inherit access control from the per-user settings folder.
        if not IS_WINDOWS:
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w") as target:
            descriptor = None
            target.write(key + "\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, API_UPLOAD_KEY_FILE)
        temporary = ""
        os.chmod(API_UPLOAD_KEY_FILE, 0o600)
        return True
    except Exception:
        LOG.exception("Could not save forum API key")
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
        try:
            if temporary:
                os.remove(temporary)
        except OSError:
            pass
        return False


def _discover_api_boards(api_key):
    """Fetch and normalize the destinations abook.link exposes for one key.

    Args:
        api_key: Developer key for the read-only capabilities request.

    Returns:
        A list of dropdown entries with board labels and URLs.

    Raises:
        ValueError: The request failed or its response was invalid.
    """
    if not HAS_REQUESTS:
        raise ValueError("Board discovery requires the requests package.")
    try:
        response = requests.get(
            FORUM_HOME + "api/abook/v1/capabilities",
            headers={"Authorization": "Bearer " + api_key, "Accept": "application/json"},
            timeout=(4, 10), allow_redirects=False)
    except requests.RequestException:
        raise ValueError("Could not reach abook.link to load boards.") from None
    if response.status_code != 200:
        raise ValueError("Could not load API boards (HTTP {}).".format(response.status_code))
    data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("boards"), list):
        raise ValueError("abook.link did not return a board list.")
    boards = {}
    labels = set()
    for board in data["boards"]:
        slug = board.get("slug") if isinstance(board, dict) else None
        if not isinstance(slug, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", slug):
            raise ValueError("abook.link returned an invalid board slug.")
        if slug in boards:
            continue
        label = " ".join(board["name"].split()) if isinstance(board.get("name"), str) else ""
        label = label or slug
        if label in labels:
            label += " ({})".format(slug)
        labels.add(label)
        boards[slug] = {"label": label, "url": FORUM_HOME + "t/" + slug}
    return list(boards.values())


def _api_board_cache_id(api_key):
    """Identify the key owning a board cache without storing the key in it."""
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def _forum_publish_release(payload, api_key):
    """Validate then publish a release with idempotent retry handling.

    Args:
        payload: API request containing destination board slug and release fields.
        api_key: Developer key with the releases:publish scope.

    Returns:
        A tuple of (publish receipt, error text). Pending idempotency keys remain
        in memory after an uncertain response so retrying identical payload is safe.
    """
    if not HAS_REQUESTS:
        return None, "requests package is unavailable"
    headers = {"Authorization": "Bearer " + api_key,
               "Content-Type": "application/json", "Accept": "application/json"}
    try:
        validation = _requests_call(
            requests.post, FORUM_HOME + "api/abook/v1/releases/validate",
            json=payload, headers=headers, timeout=20)
    except Exception as exc:
        LOG.exception("Direct forum API validation request failed")
        return None, "API validation request failed: " + text_type(exc)
    try:
        validation_data = validation.json()
    except Exception:
        validation_data = {}
    if validation.status_code < 200 or validation.status_code >= 300:
        error_data = validation_data.get("error", {}) if isinstance(validation_data, dict) else {}
        if not isinstance(error_data, dict):
            error_data = {}
        code = error_data.get("code", "HTTP {0}".format(validation.status_code))
        fields = error_data.get("fields", {})
        field_details = []
        if isinstance(fields, dict):
            for name, detail in fields.items():
                if isinstance(detail, (list, tuple)):
                    detail = "; ".join(text_type(item) for item in detail)
                elif isinstance(detail, dict):
                    detail = detail.get("message") or detail.get("error") or "invalid value"
                field_details.append("{0}: {1}".format(name, text_type(detail)))
        field_names = ",".join(text_type(name) for name in fields) if isinstance(fields, dict) else ""
        LOG.warning("Direct forum API validation refused: status=%s code=%s fields=%s",
                    validation.status_code, code, field_names or "none")
        message = error_data.get("message") or ""
        detail = "; ".join(field_details)
        reason = message or detail
        if message and detail:
            reason += " (" + detail + ")"
        return None, "API validation returned {0}".format(code) + (": " + reason if reason else "")
    if not validation_data.get("valid", False):
        LOG.warning("Direct forum API validation marked release invalid")
        return None, "Forum API rejected release fields; nothing was published"

    fingerprint = hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    with _FORUM_API_PENDING_LOCK:
        idempotency_key = _FORUM_API_PENDING_KEYS.setdefault(
            fingerprint, str(uuid.uuid4()))
    headers["Idempotency-Key"] = idempotency_key
    try:
        response = _requests_call(
            requests.post, FORUM_HOME + "api/abook/v1/releases",
            json=payload, headers=headers, timeout=30)
    except Exception as exc:
        LOG.exception("Direct forum API publish response was not received")
        return None, ("Publish result is unknown because API response was lost. "
                      "Retry same release in this app to safely retrieve its receipt.")
    try:
        receipt = response.json()
    except Exception:
        receipt = {}
    if response.status_code in (200, 201) and receipt.get("discussionId"):
        with _FORUM_API_PENDING_LOCK:
            _FORUM_API_PENDING_KEYS.pop(fingerprint, None)
        LOG.info("Direct forum API publish succeeded: status=%s moderation=%s",
                 response.status_code, receipt.get("moderation", "unknown"))
        return receipt, ""
    error_data = receipt.get("error", {}) if isinstance(receipt, dict) else {}
    code = error_data.get("code", "HTTP {0}".format(response.status_code))
    LOG.warning("Direct forum API publish returned: status=%s code=%s",
                response.status_code, code)
    return None, "API publish returned {0}; retry keeps the same idempotency key".format(code)


def _strip_archive_suffix(name):
    """Remove archive / recovery / multipart suffixes from a release name.

    Strips trailing ``.part01.rar``, ``.rar``, ``.7z.001``, ``.r00``,
    ``.par2``, ``.vol00+01.par2`` and similar until no known suffix remains,
    so NZB subjects yield a clean search code (e.g. ``6v6Um6PfZQFlWnJf9`` not
    ``6v6Um6PfZQFlWnJf9.par2``).
    """
    name = (name or "").strip()
    if not name:
        return ""
    while True:
        n2 = re.sub(
            r"(?i)(?:\.part\d+)?\.(?:7z|rar|zip|tar|gz|bz2|xz)(?:\.\d+)?$",
            "", name)
        n2 = re.sub(r"(?i)\.r\d{2}$", "", n2)
        n2 = re.sub(r"(?i)\.part\d+$", "", n2)
        # PAR recovery sets: .par2, .par, .vol123+45.par2
        n2 = re.sub(r"(?i)(?:\.vol\d+\+\d+)?\.par2?$", "", n2)
        if n2 == name:
            break
        name = n2
    return name.strip()


def _nzb_unescape(s):
    """Decode common HTML entities used inside NZB subject attributes."""
    if not s:
        return ""
    return (s.replace("&quot;", '"').replace("&#34;", '"')
             .replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
             .replace("&#39;", "'").replace("&apos;", "'"))


def parse_nzb_text(text):
    """Extract search code, password, and size estimate from NZB XML text.

    Supports both NZB 1.1 attribute subjects (``<file subject="...">``) and
    child-element subjects (``<subject>...</subject>``). Prefers a short
    unquoted release code when the subject looks like
    ``code - "code.part01.rar" yEnc`` (common on abook.link).

    Also sums ``segment bytes=`` attributes into ``total_size`` (human MB/GB)
    so File Info can be pre-filled for NZB-only posts without local audio.

    Args:
        text: Full NZB file contents as a unicode/str string.

    Returns:
        Dict with keys ``search_code``, ``password``, ``subject``,
        ``total_size``, and ``media_format`` (may be empty strings).
    """
    result = {
        "search_code": "", "password": "", "subject": "",
        "total_size": "", "media_format": "",
    }
    if not text:
        return result

    pm = re.search(r'<meta\s+type=["\']password["\'][^>]*>(.*?)</meta>',
                   text, re.I | re.S)
    if pm:
        result["password"] = re.sub(r"<[^>]+>", "", pm.group(1)).strip()

    # Size estimate from yEnc segment byte counts (complete NZBs only).
    seg_bytes = [int(x) for x in re.findall(
        r'<segment[^>]*\bbytes=["\'](\d+)["\']', text, re.I)]
    if seg_bytes:
        total = sum(seg_bytes)
        if total >= 1073741824:
            result["total_size"] = "{0:.2f} GB".format(total / 1073741824.0)
        elif total > 0:
            result["total_size"] = "{0:.0f} MB".format(total / 1048576.0)

    # Collect subjects (attribute form, then element form).
    subjects = [subject for _, subject in re.findall(
        r"""<file\b[^>]*\bsubject=(["'])(.*?)\1""", text, re.I | re.S)]
    if not subjects:
        subjects = re.findall(r"<subject[^>]*>(.*?)</subject>", text, re.I | re.S)
    if not subjects:
        return result

    # Media-format hint only from subject filenames (not whole NZB body).
    subj_blob = " ".join(_nzb_unescape(s) for s in subjects)
    if re.search(r'(?i)\.m4b(?:[\."\s]|$)', subj_blob):
        result["media_format"] = "m4b"
    elif re.search(r'(?i)\.mp3(?:[\."\s]|$)', subj_blob):
        result["media_format"] = "mp3"
    elif re.search(r'(?i)\.m4a(?:[\."\s]|$)', subj_blob):
        result["media_format"] = "m4a"

    subject = _nzb_unescape(subjects[0]).strip()
    result["subject"] = subject

    # Prefer a non-par2 subject for the search-code quote (first may be .par2).
    for raw in subjects:
        cand = _nzb_unescape(raw).strip()
        if re.search(r'(?i)\.par2?"?\s', cand) or cand.lower().endswith(".par2"):
            # still allow if it is the only one
            continue
        subject = cand
        result["subject"] = subject
        break

    # Pattern:  release.code - "release.code.part01.rar" yEnc
    # Also:     [001/118] - "code.part001.rar" yEnc (1/8) 5242880
    m = re.search(r'-\s*"([^"]+)"', subject)
    prefix_m = re.match(r'^([^"\[]+?)\s+-\s+"', subject.strip())
    if prefix_m and m:
        prefix = prefix_m.group(1).strip()
        quoted = _strip_archive_suffix(m.group(1))
        # Prefer short/code-like prefix over the full archive basename.
        # Skip segment markers like [01/50] or (1/100).
        if (prefix and not re.match(r"^[\[(]\d", prefix)
                and len(prefix) <= 120 and " yEnc" not in prefix):
            result["search_code"] = _strip_archive_suffix(prefix)
            return result
        if quoted:
            result["search_code"] = quoted
            return result

    qm = re.search(r'"([^"]+)"', subject)
    if qm:
        result["search_code"] = _strip_archive_suffix(qm.group(1))
        return result

    # No quotes: strip yEnc / (n/m) noise from the whole subject.
    cleaned = re.sub(r"(?i)\s*yEnc\b.*$", "", subject).strip()
    cleaned = re.sub(r"\s*[\(\[]\d+\s*/\s*\d+[\)\]]\s*$", "", cleaned).strip()
    result["search_code"] = _strip_archive_suffix(cleaned)
    return result


def generate_bbcode(meta, fi, include_image=True):
    """Build a post using abook.link's current BBCode and Markdown syntax.

    Args:
        meta: User-edited book metadata and optional footer text.
        fi: Audio file analysis metadata used as fallback values.
        include_image: Whether to include the cover image when available.

    Returns:
        Subject and formatted body joined with newlines.
    """
    def v(key, fb=None):
        """Return metadata value, falling back to analyzed file information."""
        val=(meta.get(key) or "").strip()
        if not val and fb: val=(fi.get(fb) or "").strip()
        return val

    title    = v("title","title_guess") or "Unknown Title"
    # Author metadata must come from the editable form, never a filename guess.
    author   = v("author")
    narrator = v("narrator")
    publisher= v("publisher")
    copy_yr  = v("copyright")
    audio_yr = v("audio_copyright")
    rel_date = v("release_date")
    series   = v("series")
    book_no  = v("book_number")
    chapters = v("chapters")
    duration = v("duration","duration_str")
    cover    = v("cover_url")
    desc     = v("description")
    audible_url = v("audible_url")

    # File info: form fields (meta) win over analysis (fi); omit when blank.
    fi = fi or {}
    # Ignore non-audio stubs (e.g. analyzing an .nzb) so they never pollute
    # File Information unless the user typed them into the form.
    fi_fmt_raw = text_type(fi.get("format") or "").strip().lower()
    fi_usable = fi_fmt_raw not in ("nzb", "xml", "txt", "nfo", "par2", "par")
    fi_fmt = text_type(fi.get("format") or "").strip() if fi_usable else ""
    fi_files = text_type(fi.get("total_files") or "") if fi_usable else ""
    fi_size = text_type(fi.get("total_size_mb") or "").strip() if fi_usable else ""
    fi_enc = text_type(fi.get("encoded_at") or "").strip() if fi_usable else ""

    fmt = (v("media_format") or fi_fmt).strip()
    tot_f = (v("total_files") or fi_files).strip()
    # Analysis stores 0 as integer — treat pure zero as empty so stubs
    # do not force "0" into the post when the form is cleared.
    if tot_f in ("0", "0.0") and not (meta.get("total_files") or "").strip():
        tot_f = ""
    tot_s = (v("total_size") or fi_size).strip()
    if tot_s in ("0 MB", "0 mb", "0") and not (meta.get("total_size") or "").strip():
        tot_s = ""
    encoded = (v("encoded_at") or fi_enc).strip()

    # A blank Author field means omit author from the forum subject. Folder
    # guesses may still describe the body, but must not silently rename posts.
    subject_author = v("author")
    post_title = format_post_subject(subject_author, series, book_no, title)

    def row(label, value):
        """Format one populated table row using forum-supported color markup."""
        if value: return "{0}:   [color=white]{1}[/color]".format(label, value)
        return None

    lines=[post_title,"","[TABLE]","[TR]"]
    if include_image and cover:
        lines.append("[TD]![]({0})[/TD]".format(cover))
        lines.append("[TD]      [/TD]")
    lines += ["[TD]", "[size=12]", "**General Information**", "​==================="]
    for e in [row("Title",title),row("Author",author),row("Read By",narrator),
               row("Copyright",copy_yr),row("Audio Copyright",audio_yr),
               row("Release Date",rel_date),row("Publisher",publisher),
               row("Series Name",series),row("Series Position",book_no),
               row("Chapters",chapters),row("Duration",duration)]:
        if e: lines.append(e)
    # File Information: only include rows with a real value (blank form fields
    # must not appear in the post / BBCode at all).
    file_rows = [row("Media Format", fmt), row("Total Files", tot_f),
                 row("Total Size", tot_s), row("Encoded At", encoded)]
    file_rows = [e for e in file_rows if e]
    if file_rows:
        lines += ["", "**File Information**", "​==================="]
        lines += file_rows
    lines += ["[/size]", "[/TD]", "[/TR]", "[/TABLE]"]
    if desc:
        lines+=["","**Book Description**","​===================","",
                desc]
    footer_line = (meta.get("footer_line") or "").strip()
    if footer_line:
        lines+=["", "", footer_line, ""]
    if audible_url:
        lines += ["", "Audible Link:", "", audible_url]
    footer = (meta.get("footer") or "").strip()
    if footer:
        lines+=["",footer]
    return "\n".join(lines)



try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    APP_BASE = TkinterDnD.Tk
    HAS_TKDND = True
except Exception:
    APP_BASE = tk.Tk
    DND_FILES = None
    HAS_TKDND = False


# ═══════════════════════════════════════════════════════════════════════════
#  Forum board configuration
# ══════════════════════════════════════════════════════════════════════════
BOARD_CONFIG_FILE = os.path.join(CONFIG_DIR, "boards.json")

DEFAULT_BOARDS = [
    {"label": "Fantasy / Paranormal / Urban Fantasy", "url": "https://abook.link/book/index.php?board=4.0"},
    {"label": "Science Fiction", "url": "https://abook.link/book/index.php?board=7.0"},
    {"label": "Horror", "url": "https://abook.link/book/index.php?board=8.0"},
    {"label": "Crime / Mystery / Thriller", "url": "https://abook.link/book/index.php?board=9.0"},
    {"label": "Classics", "url": "https://abook.link/book/index.php?board=10.0"},
    {"label": "Historical Fiction", "url": "https://abook.link/book/index.php?board=11.0"},
    {"label": "Kids / Children", "url": "https://abook.link/book/index.php?board=12.0"},
    {"label": "General Fiction", "url": "https://abook.link/book/index.php?board=13.0"},
    {"label": "Non-Fiction", "url": "https://abook.link/book/index.php?board=14.0"},
    {"label": "Erotic", "url": "https://abook.link/book/index.php?board=15.0"},
    {"label": "Humor / Comedy", "url": "https://abook.link/book/index.php?board=19.0"},
    {"label": "Romance", "url": "https://abook.link/book/index.php?board=20.0"},
    {"label": "Requests", "url": "https://abook.link/book/index.php?board=21.0"},
    {"label": "Foreign", "url": "https://abook.link/book/index.php?board=22.0"},
    {"label": "Westerns", "url": "https://abook.link/book/index.php?board=23.0"},
    {"label": "Religion", "url": "https://abook.link/book/index.php?board=26.0"},
    {"label": "The Great Courses / Education", "url": "https://abook.link/book/index.php?board=27.0"},
    {"label": "Self Help", "url": "https://abook.link/book/index.php?board=28.0"},
    {"label": "Nature / Science", "url": "https://abook.link/book/index.php?board=29.0"},
    {"label": "Sports / Games", "url": "https://abook.link/book/index.php?board=30.0"},
    {"label": "Technology", "url": "https://abook.link/book/index.php?board=31.0"},
    {"label": "Biography / Memoir", "url": "https://abook.link/book/index.php?board=32.0"},
    {"label": "Current Affairs / Politics", "url": "https://abook.link/book/index.php?board=33.0"},
    {"label": "History", "url": "https://abook.link/book/index.php?board=34.0"},
    {"label": "True Crime", "url": "https://abook.link/book/index.php?board=35.0"},
    {"label": "Philosophy", "url": "https://abook.link/book/index.php?board=36.0"},
    {"label": "Business / Finance", "url": "https://abook.link/book/index.php?board=37.0"},
    {"label": "Arts / Music / Literature", "url": "https://abook.link/book/index.php?board=38.0"},
    {"label": "Steampunk / Dystopian / Post Apocalyptic", "url": "https://abook.link/book/index.php?board=42.0"},
    {"label": "Action & Adventure", "url": "https://abook.link/book/index.php?board=43.0"},
    {"label": "Drama", "url": "https://abook.link/book/index.php?board=44.0"},
    {"label": "Megaposts", "url": "https://abook.link/book/index.php?board=45.0"},
    {"label": "Other Stuff", "url": "https://abook.link/book/index.php?board=47.0"},
    {"label": "Chick Lit", "url": "https://abook.link/book/index.php?board=49.0"},
    {"label": "Series/Collections", "url": "https://abook.link/book/index.php?board=50.0"},
    {"label": "Pseudoscience/Metaphysical/Conspiracy/Unexplained", "url": "https://abook.link/book/index.php?board=64.0"},
    {"label": "Test Area", "url": "https://abook.link/book/index.php?board=18.0"},
]

# Write new default configs with current board page routes, not legacy SMF URLs.
for _board in DEFAULT_BOARDS:
    _current_route = _compose_url_for_board(_board.get("url", ""))
    if _current_route:
        _board["url"] = _current_route

def load_boards():
    """Load forum boards and credentials from config file; create with defaults if missing.

    The default board list is written only when the config file does not exist.
    An existing but unreadable/invalid boards.json is left untouched (so user
    credentials are never destroyed); defaults are used in memory instead."""
    missing = not os.path.exists(BOARD_CONFIG_FILE)
    LOG.debug("Loading board config: path=%s exists=%s", BOARD_CONFIG_FILE, not missing)
    try:
        if not missing:
            with open(BOARD_CONFIG_FILE, "r") as f:
                data = json.load(f)
            boards = data.get("boards", [])
            # Filter valid entries
            valid = []
            for b in boards:
                if isinstance(b, dict) and b.get("label") and b.get("url"):
                    current_url = _compose_url_for_board(b["url"]) or b["url"]
                    valid.append({"label": b["label"], "url": current_url})
            if valid:
                LOG.info("Loaded board config: boards=%s username_set=%s password_set=%s browser=%s", len(valid), bool(data.get("username")), bool(data.get("password")), data.get("browser", "auto"))
                return {
                    "boards": valid,
                    "username": data.get("username", "").strip(),
                    "password": data.get("password", "").strip(),
                    "browser": str(data.get("browser", "") or "auto").strip().lower(),
                }
    except Exception:
        LOG.exception("Failed to load boards config")
    if missing:
        try:
            with open(BOARD_CONFIG_FILE, "w") as f:
                json.dump({"boards": DEFAULT_BOARDS, "username": "", "password": "",
                           "browser": "webview"}, f, indent=2)
            os.chmod(BOARD_CONFIG_FILE, 0o600)
        except Exception:
            LOG.exception("Failed to write default boards config")
    return {"boards": DEFAULT_BOARDS, "username": "", "password": "", "browser": "webview"}


def save_boards_credentials(username, password):
    """Persist forum credentials into the boards config file with 0600 perms.

    Called when the user opts to save credentials from the first-run prompt.
    Leaves the board list and browser setting untouched."""
    data = {"boards": DEFAULT_BOARDS, "username": username or "",
            "password": password or "", "browser": "webview"}
    try:
        if os.path.exists(BOARD_CONFIG_FILE):
            with open(BOARD_CONFIG_FILE, "r") as f:
                data = json.load(f)
            data["username"] = username or ""
            data["password"] = password or ""
        with open(BOARD_CONFIG_FILE, "w") as f:
            json.dump(data, f, indent=2)
        os.chmod(BOARD_CONFIG_FILE, 0o600)
        return True
    except Exception:
        LOG.exception("Could not save forum credentials")
        return False


FOOTER_LINES_FILE = os.path.join(CONFIG_DIR, "footers.json")
MEDIA_BROWSER_FILE = os.path.join(CONFIG_DIR, "media_browser.json")


def load_media_browser_state():
    """Load the remembered media folder and user bookmarks.

    Returns:
        A dictionary with an existing last folder and valid bookmarked folders.
    """
    default_folder = os.path.expanduser("~")
    state = {"last_folder": default_folder, "bookmarks": []}
    try:
        with open(MEDIA_BROWSER_FILE, "r") as source:
            data = json.load(source)
        last_folder = os.path.expanduser(text_type(data.get("last_folder") or ""))
        if os.path.isdir(last_folder):
            state["last_folder"] = last_folder
        bookmarks = data.get("bookmarks", [])
        if isinstance(bookmarks, list):
            state["bookmarks"] = list(dict.fromkeys(
                os.path.abspath(os.path.expanduser(text_type(path)))
                for path in bookmarks
                if isinstance(path, text_type) and os.path.isdir(os.path.expanduser(path))))
    except IOError:
        pass
    except Exception:
        LOG.exception("Could not load media browser bookmarks")
    return state


def save_media_browser_state(state):
    """Persist the last media folder and bookmarks with private file permissions.

    Args:
        state: Browser state containing last_folder and bookmarks values.

    Returns:
        True when saved, otherwise False.
    """
    temporary = MEDIA_BROWSER_FILE + ".tmp"
    try:
        with open(temporary, "w") as target:
            json.dump({"last_folder": state.get("last_folder", ""),
                       "bookmarks": state.get("bookmarks", [])}, target, indent=2)
        os.chmod(temporary, 0o600)
        os.replace(temporary, MEDIA_BROWSER_FILE)
        return True
    except Exception:
        LOG.exception("Could not save media browser bookmarks")
        try:
            os.remove(temporary)
        except OSError:
            pass
        return False

DEFAULT_FOOTER_LINES = ["This is line 1", "this is line 2", "this is line 3"]


def load_footer_lines():
    """Load the selectable footer text list from footers.json.

    Reads a JSON list of strings from ~/.config/abook/footers.json. The default
    list is written only when the file does not exist; an existing but invalid
    or empty file is never overwritten (a warning is logged and defaults are
    used in memory instead), so user content can never be destroyed."""
    missing = not os.path.exists(FOOTER_LINES_FILE)
    LOG.debug("Loading footer entries: path=%s exists=%s", FOOTER_LINES_FILE, not missing)
    try:
        if not missing:
            with open(FOOTER_LINES_FILE, "r") as f:
                data = json.load(f)
            if isinstance(data, list):
                valid = [text_type(x).strip() for x in data if text_type(x).strip()]
                if valid:
                    LOG.info("Loaded footer entries: count=%s", len(valid))
                    return valid
    except Exception:
        LOG.exception("Failed to load footer lines config")
    if missing:
        try:
            with open(FOOTER_LINES_FILE, "w") as f:
                json.dump(DEFAULT_FOOTER_LINES, f, indent=2)
            os.chmod(FOOTER_LINES_FILE, 0o600)
        except Exception:
            LOG.exception("Failed to write default footer lines config")
    return list(DEFAULT_FOOTER_LINES)


# ═══════════════════════════════════════════════════════════════════════════
#  GUI  — 3-column layout:
#    Col 0 (fixed 260px): file, cover, file-info, modules
#    Col 1 (flexible):    search, results, metadata fields
#    Col 2 (fixed 380px): BBCode output + copy/save
# ═══════════════════════════════════════════════════════════════════════════
BROWSER_IMPORT_PORT = 8766
BROWSER_IMPORT_FIELDS = {
    "title": 500, "author": 500, "publisher": 500,
    "description": 16000, "cover_url": 2048,
}
BROWSER_BOOK_PAGES = {
    "Google Books": ({"books.google.com", "www.google.com"}, r"/books(?:/edition/[^/]+/[^/]+|/?)"),
    "Goodreads": ({"www.goodreads.com", "goodreads.com"}, r"/book/show/\d+[^/]*"),
}


def fetch_google_edition_metadata(url):
    """Fetch optional metadata for a selected Google Books edition.

    Args:
        url: Google Books edition URL from the browser import.

    Returns:
        A dictionary of available author, publisher, description and cover fields.
    """
    if not HAS_BS4:
        return {}
    page = urlsplit(url)
    volume_id = (page.path.rsplit("/", 1)[-1] if "/edition/" in page.path
                 else parse_qs(page.query).get("id", [""])[0])
    if not re.fullmatch(r"[A-Za-z0-9_-]+", volume_id):
        return {}
    endpoint = "https://books.google.com/books?" + urlencode({"id": volume_id, "hl": "en"})
    html, error = http_get(endpoint, timeout=6)
    if not html:
        LOG.info("Google Books edition fallback unavailable: %s", error)
        return {}
    soup = BeautifulSoup(html, "html.parser")
    meta = {}
    for key, selector in (
            ("author", ".bookinfo_sectionwrap a[href*='inauthor:'], #bookAuthors"),
            ("publisher", ".bookinfo_sectionwrap > div:nth-child(2) > span:first-child"),
            ("description", "#synopsistext, #synopsis")):
        element = soup.select_one(selector)
        if element:
            meta[key] = element.get_text(" ", strip=True)[:BROWSER_IMPORT_FIELDS[key]]
    cover = soup.select_one('meta[property="og:image"]')
    if cover:
        image_url = cover.get("content", "").strip()
        parsed = urlsplit(image_url)
        if parsed.scheme == "https" and parsed.hostname and not parsed.username:
            meta["cover_url"] = image_url
    return meta


class BrowserImportHandler(BaseHTTPRequestHandler):
    """Receive a paired browser's book metadata on the loopback listener."""

    def setup(self):
        """Limit how long a browser connection can hold a request thread."""
        self.request.settimeout(3)
        super().setup()

    def log_message(self, _format, *args):
        """Keep local import requests and their credentials out of logs."""

    def do_POST(self):
        """Authenticate, validate and enqueue one metadata payload for Tk."""
        status, message = self._receive()
        body = json.dumps({"message": message}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _receive(self):
        """Return the HTTP status and message for a browser import request."""
        if self.path != "/metadata":
            return 404, "Unknown import endpoint."
        supplied = self.headers.get("X-Abook-Import-Code", "")
        if (self.headers.get("Host") != "127.0.0.1:{0}".format(self.server.server_port)
                or not compare_digest(supplied.encode("utf-8"), self.server.import_code)):
            return 403, "Copy a fresh import code from abook and try again."
        if self.headers.get_content_type() != "application/json":
            return 415, "Expected JSON metadata."
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 96 * 1024:
                return 413, "Import payload is empty or too large."
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict):
                return 400, "Expected a metadata object."
            source = data.get("source")
            source_url = data.get("source_url")
            hosts, path_pattern = BROWSER_BOOK_PAGES[source]
            page = urlsplit(source_url)
            if (page.scheme != "https" or page.netloc not in hosts
                    or not re.fullmatch(path_pattern, page.path)):
                return 400, "Open a supported book edition page."
            # Google's classic /books route is also used for search result pages.
            if source == "Google Books" and page.path.rstrip("/") == "/books":
                if not re.fullmatch(r"[\w-]+", parse_qs(page.query).get("id", [""])[0]):
                    return 400, "Open a Google Books edition first."
            meta = {}
            for key, limit in BROWSER_IMPORT_FIELDS.items():
                value = data.get(key, "")
                if not isinstance(value, str) or len(value) > limit:
                    return 400, "Invalid metadata field: " + key
                if value.strip():
                    meta[key] = value.strip()
            if not meta.get("title"):
                return 400, "The book title is missing."
            if meta.get("cover_url"):
                cover = urlsplit(meta["cover_url"])
                if cover.scheme != "https" or not cover.hostname or cover.username:
                    return 400, "Invalid cover URL."
            self.server.import_queue.put_nowait((source, source_url, meta))
        except queue_mod.Full:
            return 409, "Review the pending import in abook first."
        except (ValueError, KeyError, TypeError, AttributeError, OSError):
            return 400, "Invalid book metadata."
        return 202, "Sent to abook. Review the import in the app."


def _windows_upload_tool(name, extra_paths=()):
    """Find a native upload executable in the app tools, PATH or known folders."""
    tools_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools")
    for directory in (tools_dir, *extra_paths):
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate):
            return candidate
    return shutil.which(name) or name


UPLOAD_SETTINGS_FILE = os.path.join(CONFIG_DIR, "upload-settings.json")
MANAGED_NYUU_CONFIG = os.path.join(CONFIG_DIR, "nyuu.json")
UPLOAD_QUEUE_FILE = os.path.join(CONFIG_DIR, "upload-queue.json")
COVER_SETTINGS_FILE = os.path.join(CONFIG_DIR, "cover-settings.json")
LEGACY_UPLOAD_SUBJECT = '"{release}" [{0filenum}/{files}] yEnc ({part}/{parts})'
UPLOAD_DEFAULTS = {
    "board": "", "password": "", "footer": "(none)",
    "rar": "rar", "volume": "50M", "compression": 0,
    "parity_tool": "par2", "parity_backend": "par2", "parity_percent": 5,
    "parity_block_bytes": 1048576, "parity_memory_mb": 1024,
    "nyuu": "nyuu",
    "nyuu_config": os.path.expanduser("~/nyuu/config.json"),
    "group": "alt.binaries.mp3.abooks",
    "subject": '{release} [{0filenum}/{files}] - "{filename}" yEnc ({part}/{parts}) {filesize}',
    "nzb_dir": MATCHING_NZB_DIR,
    "stage_dir": os.path.join(CONFIG_DIR, "upload-staging"),
}
if IS_WINDOWS:
    winrar_paths = tuple(os.path.join(os.environ[name], "WinRAR")
                         for name in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(name))
    UPLOAD_DEFAULTS.update(
        rar=_windows_upload_tool("Rar.exe", winrar_paths),
        parity_tool=_windows_upload_tool("parpar.exe"),
        parity_backend="parpar",
        nyuu=_windows_upload_tool("nyuu.exe"),
    )


def save_upload_json(path, data):
    """Atomically replace a private settings or job file with complete JSON."""
    directory = os.path.dirname(path)
    os.makedirs(directory, mode=0o700, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(data, target, indent=2, ensure_ascii=False)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def read_upload_json(path, default):
    """Read upload data, using the default only when the file is absent."""
    try:
        with open(path, encoding="utf-8") as source:
            return json.load(source)
    except FileNotFoundError:
        return default


# ── theme selector ─────────────────────────────────────────────────────────
THEME_SETTINGS_FILE = os.path.join(CONFIG_DIR, "theme.json")
THEME_ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "themes")

# Hand-tuned palettes for engines whose Tcl styles do not expose classic-tk
# colors such as entry backgrounds or header bars.
NAMED_PALETTES = {
    "builtin:abook-dark": dict(DEFAULT_PALETTE),
    "sv:dark": {
        "DARK": "#1c1c1c", "PANEL": "#252525", "ACCENT": "#c368c4",
        "ACCENT2": "#3b2c4a", "FG": "#f6f6f6", "MUTED": "#9c9ca8",
        "EBGC": "#2b2b2b", "GREEN": "#4ecca3", "WHITE": "#ffffff",
        "YELLOW": "#f0c040", "SUBTLE_BTN": "#2d2d2d", "MUTED_BTN": "#3a3a44",
        "PRIMARY_BTN": "#35435e", "COVER_BTN": "#3a284e", "ERR": "#e06c75",
    },
    "sv:light": {
        "DARK": "#fafafa", "PANEL": "#f0f0f4", "ACCENT": "#c368c4",
        "ACCENT2": "#6a3f7a", "FG": "#222228", "MUTED": "#6d6d7a",
        "EBGC": "#ffffff", "GREEN": "#2fa67c", "WHITE": "#ffffff",
        "YELLOW": "#a37800", "SUBTLE_BTN": "#e8e8ef", "MUTED_BTN": "#d8d8e2",
        "PRIMARY_BTN": "#dce6f7", "COVER_BTN": "#f1e3f7", "ERR": "#c93c4b",
    },
    "tcl:azure-dark": {
        "DARK": "#333333", "PANEL": "#2b2b2b", "ACCENT": "#007fff",
        "ACCENT2": "#1f4f8a", "FG": "#ffffff", "MUTED": "#b0b0b0",
        "EBGC": "#292929", "GREEN": "#4ecca3", "WHITE": "#ffffff",
        "YELLOW": "#f0c040", "SUBTLE_BTN": "#3d3d3d", "MUTED_BTN": "#444444",
        "PRIMARY_BTN": "#24476b", "COVER_BTN": "#3b2b57", "ERR": "#e05555",
    },
    "tcl:azure-light": {
        "DARK": "#ffffff", "PANEL": "#f5f6f8", "ACCENT": "#007fff",
        "ACCENT2": "#1f4f8a", "FG": "#181818", "MUTED": "#666677",
        "EBGC": "#ffffff", "GREEN": "#2fa67c", "WHITE": "#ffffff",
        "YELLOW": "#a37800", "SUBTLE_BTN": "#e8edf5", "MUTED_BTN": "#dfe3ea",
        "PRIMARY_BTN": "#e3f0ff", "COVER_BTN": "#f0e6ff", "ERR": "#cc4444",
    },
    "tcl:forest-dark": {
        "DARK": "#313131", "PANEL": "#292929", "ACCENT": "#217346",
        "ACCENT2": "#1b5838", "FG": "#eeeeee", "MUTED": "#a8b8ad",
        "EBGC": "#262626", "GREEN": "#4ecca3", "WHITE": "#ffffff",
        "YELLOW": "#e0c050", "SUBTLE_BTN": "#3a3a3a", "MUTED_BTN": "#404040",
        "PRIMARY_BTN": "#254d38", "COVER_BTN": "#3a2f4f", "ERR": "#d66a6a",
    },
    "tcl:forest-light": {
        "DARK": "#ffffff", "PANEL": "#f2f6f3", "ACCENT": "#217346",
        "ACCENT2": "#1b5838", "FG": "#313131", "MUTED": "#5f7366",
        "EBGC": "#ffffff", "GREEN": "#2fa67c", "WHITE": "#ffffff",
        "YELLOW": "#a37800", "SUBTLE_BTN": "#e4ede7", "MUTED_BTN": "#dce6df",
        "PRIMARY_BTN": "#dfece4", "COVER_BTN": "#ece4f3", "ERR": "#c94c4c",
    },
}

_active_palette = dict(DEFAULT_PALETTE)


def _hex_channels(color):
    """Return RGB channels for a six-digit hex color, or None if invalid."""
    if not isinstance(color, text_type):
        return None
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", color.strip())
    if not match:
        return None
    value = match.group(1)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def _mix_colors(first, second, weight):
    """Blend two hex colors, returning first at the given weight."""
    a = _hex_channels(first)
    b = _hex_channels(second)
    if a is None or b is None:
        return first if a is not None else DEFAULT_PALETTE["DARK"]
    channels = tuple(int(round(x * weight + y * (1 - weight))) for x, y in zip(a, b))
    return "#{:02x}{:02x}{:02x}".format(*channels)


def _relative_luminance(color):
    """Return perceived brightness of a hex color between 0.0 and 1.0."""
    channels = _hex_channels(color)
    if channels is None:
        return 0.0
    linear = []
    for channel in channels:
        value = channel / 255.0
        linear.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _ensure_white_contrast(color, minimum=3.0):
    """Darken a green accent until a white checkbox mark stays readable."""
    result = color
    for _ in range(10):
        if (1.05 / (_relative_luminance(result) + 0.05)) >= minimum:
            return result
        result = _mix_colors(result, "#000000", 0.85)
    return result


def _set_palette(colors):
    """Apply palette colors to the module-level bindings used by widgets."""
    palette = dict(DEFAULT_PALETTE)
    palette.update(colors)
    for name, value in palette.items():
        globals()[name] = value
    global _active_palette
    _active_palette = palette
    return palette


def _derive_palette(bg, fg, entry_bg=None, accent=None, header=None):
    """Construct a complete classic-tk palette from core ttk theme colors."""
    base = DEFAULT_PALETTE
    if _hex_channels(bg) is None:
        bg = base["DARK"]
    if _hex_channels(fg) is None:
        fg = base["FG"]
    dark = _relative_luminance(bg) < 0.45
    accent = accent if _hex_channels(accent) else base["ACCENT"]
    header = header if _hex_channels(header) else _mix_colors(accent, "#000000", 0.48)
    # Header text is always white, so keep the header bar dark enough to read.
    if _relative_luminance(header) > 0.30:
        header = _mix_colors(header, "#000000", 0.45)
    panel = _mix_colors(bg, "#ffffff", 0.94) if dark else _mix_colors(bg, "#000000", 0.96)
    entry = entry_bg if _hex_channels(entry_bg) else (panel if dark else "#ffffff")
    green = _ensure_white_contrast(base["GREEN"] if dark else "#2fa67c")
    return {
        "DARK": bg, "PANEL": panel, "ACCENT": accent, "ACCENT2": header,
        "FG": fg, "MUTED": _mix_colors(fg, bg, 0.78), "EBGC": entry,
        "GREEN": green, "WHITE": base["WHITE"],
        "YELLOW": base["YELLOW"] if dark else "#a37800",
        "SUBTLE_BTN": _mix_colors(bg, fg, 0.90),
        "MUTED_BTN": _mix_colors(bg, fg, 0.80),
        "PRIMARY_BTN": _mix_colors(bg, accent, 0.70),
        "COVER_BTN": _mix_colors(bg, accent, 0.76),
        "ERR": "#cc4444" if dark else "#c93c4b",
    }


def _palette_from_colors(colors):
    """Derive the classic-tk palette from ttkbootstrap's active Colors object."""
    if colors is None:
        return dict(DEFAULT_PALETTE)
    bg = getattr(colors, "bg", DEFAULT_PALETTE["DARK"])
    fg = getattr(colors, "fg", DEFAULT_PALETTE["FG"])
    entry = getattr(colors, "inputbg", None)
    accent = getattr(colors, "primary", None)
    header = _mix_colors(getattr(colors, "info", accent) or accent, "#000000", 0.45)
    palette = _derive_palette(bg, fg, entry, accent, header)
    warning = getattr(colors, "warning", None)
    if warning and _relative_luminance(bg) < 0.45:
        palette["YELLOW"] = warning
    danger = getattr(colors, "danger", None)
    if danger:
        palette["ERR"] = danger
    return palette


def _palette_from_style(style):
    """Derive classic-tk colors by querying the active ttk style."""
    def lookup(section, option, fallback):
        """Return a valid hex color from a ttk style lookup, or a fallback."""
        try:
            value = style.lookup(section, option)
        except tk.TclError:
            value = ""
        return value if _hex_channels(value) else fallback

    bg = lookup("TFrame", "background",
                lookup(".", "background", DEFAULT_PALETTE["DARK"]))
    fg = lookup("TLabel", "foreground",
                lookup(".", "foreground", DEFAULT_PALETTE["FG"]))
    entry = lookup("TEntry", "fieldbackground", None)
    accent = lookup("TButton", "background", None)
    return _derive_palette(bg, fg, entry, accent)


def _configure_ttk_styles(root):
    """Re-apply custom ttk Treeview styles after any theme engine switch."""
    try:
        style = ttk.Style(root)
        for name in ("MediaBrowser.Treeview", "Abook.Treeview"):
            style.configure(name, background=EBGC, foreground=FG,
                            fieldbackground=EBGC, rowheight=24)
            style.map(name, background=[("selected", ACCENT2)],
                      foreground=[("selected", WHITE)])
            style.configure(name + ".Heading", background=ACCENT2, foreground=WHITE)
    except tk.TclError:
        LOG.debug("Custom ttk styles could not be configured", exc_info=True)


COLOR_OPTIONS = (
    "background", "foreground", "fg", "selectcolor", "selectbackground",
    "selectforeground", "activebackground", "activeforeground",
    "insertbackground", "troughcolor", "highlightbackground",
    "highlightcolor", "disabledforeground",
)


def _palette_key_for_hex(value):
    """Return the default palette key for a hex color, or None when unrelated."""
    if not isinstance(value, text_type):
        return None
    lowered = value.strip().lower()
    for key, color in DEFAULT_PALETTE.items():
        if color.lower() == lowered:
            return key
    for key, color in _active_palette.items():
        if color.lower() == lowered:
            return key
    # Legacy error red used by module status labels before ERR was introduced.
    return "ERR" if lowered == "#cc4444" else None


def _snapshot_widget_colors(root):
    """Remember palette keys of classic tk widgets before an engine switch.

    ttkbootstrap's theme_use calls tk_setPalette, which overwrites explicit
    colors on classic tk widgets. Snapshots let _recolor_widgets restore each
    widget's intended role (header, panel, entry, button) under the new palette.
    """
    stack = [root]
    while stack:
        widget = stack.pop()
        try:
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Widget):
                continue
            if getattr(widget, "_abook_palette_colors", None) is not None:
                continue
            options = widget.keys()
        except tk.TclError:
            continue
        remembered = {}
        for option in COLOR_OPTIONS:
            if option not in options:
                continue
            try:
                key = _palette_key_for_hex(widget.cget(option))
            except tk.TclError:
                continue
            if key:
                remembered[option] = key
        widget._abook_palette_colors = remembered


def _recolor_widgets(root):
    """Recolor live classic tk widgets so a theme switch applies without restart."""
    hex_to_key = {color.lower(): key for key, color in _active_palette.items()}
    hex_to_key.update({color.lower(): key for key, color in DEFAULT_PALETTE.items()})
    hex_to_key["#cc4444"] = "ERR"
    stack = [root]
    while stack:
        widget = stack.pop()
        try:
            stack.extend(widget.winfo_children())
            if isinstance(widget, ttk.Widget):
                continue
            options = widget.keys()
        except tk.TclError:
            continue
        remembered = getattr(widget, "_abook_palette_colors", None)
        if remembered is None:
            remembered = {}
        changes = {}
        for option in COLOR_OPTIONS:
            if option not in options:
                continue
            key = remembered.get(option)
            if key is None:
                try:
                    key = hex_to_key.get(text_type(widget.cget(option)).strip().lower())
                except tk.TclError:
                    continue
            if key:
                changes[option] = _active_palette[key]
        # Upload checkboxes store their checked state in selectcolor:
        # green when checked, white when unchecked (see DESIGN.md).
        # tk.Checkbutton holds state in 'variable', not 'textvariable'.
        if "selectcolor" in options and "variable" in options:
            try:
                variable = widget.cget("variable")
                state = root.getvar(variable) if variable else ""
                if text_type(state) in ("0", "1"):
                    changes["selectcolor"] = GREEN if text_type(state) == "1" else WHITE
            except (tk.TclError, ValueError):
                pass
        if changes:
            try:
                widget.configure(**changes)
            except tk.TclError:
                LOG.debug("Could not recolor %s widget", widget.winfo_class())


def build_theme_catalog(root):
    """Return available theme identifiers, display labels, and source groups."""
    cached = getattr(root, "_abook_theme_catalog", None)
    if cached is not None:
        return cached
    entries = [("builtin:abook-dark", "abook Dark (default)", "Built-in")]
    for name in ("clam", "alt", "default", "classic"):
        entries.append(("tk:" + name, "Tk " + name.capitalize(), "Tk stock"))
    if HAS_TTKBOOTSTRAP:
        try:
            tb_style = ttkbootstrap.Style()
            curated = list(tb_style.theme_names())
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                ttkbootstrap.install_legacy_themes()
            legacy = [name for name in tb_style.theme_names() if name not in curated]
            for name in curated:
                entries.append(("tb:" + name, name, "ttkbootstrap"))
            for name in legacy:
                entries.append(("tb:" + name, name, "ttkbootstrap (legacy)"))
        except Exception:
            LOG.exception("Could not load ttkbootstrap theme catalog")
    if HAS_TTKTHEMES:
        for name in ttkthemes.THEMES:
            entries.append(("ttkthemes:" + name, name, "ttkthemes"))
    if HAS_SV_TTK:
        entries.append(("sv:dark", "Sun Valley Dark", "Sun Valley"))
        entries.append(("sv:light", "Sun Valley Light", "Sun Valley"))
    for filename in ("azure/azure.tcl", "forest/forest-light.tcl", "forest/forest-dark.tcl"):
        path = os.path.join(THEME_ASSETS_DIR, filename)
        if os.path.isfile(path):
            try:
                root.tk.call("source", path)
            except tk.TclError:
                LOG.exception("Could not load theme assets %s", path)
    tcl_names = ttk.Style(root).theme_names()
    for name, label in (("azure-light", "Azure Light"), ("azure-dark", "Azure Dark"),
                        ("forest-light", "Forest Light"), ("forest-dark", "Forest Dark")):
        if name in tcl_names:
            entries.append(("tcl:" + name, label, "Azure / Forest"))
    root._abook_theme_catalog = entries
    return entries


def load_theme_selection():
    """Read the saved theme identifier, defaulting to the original dark palette."""
    data = read_upload_json(THEME_SETTINGS_FILE, {})
    if isinstance(data, dict):
        theme = data.get("theme")
        if isinstance(theme, text_type) and ":" in theme:
            return theme
    return "builtin:abook-dark"


def apply_theme(root, theme_id, save=True):
    """Switch the active ttk theme and classic-tk palette, then persist choice.

    Args:
        root: Main Tk root or App window that owns the style interpreter.
        theme_id: Identifier from build_theme_catalog, e.g. 'tb:nord-dark'.
        save: Whether to write the selection to private theme settings.

    Returns:
        The applied theme identifier, falling back to abook Dark if unknown.
    """
    catalog = build_theme_catalog(root)
    known = {entry[0] for entry in catalog}
    if theme_id not in known:
        LOG.warning("Unknown theme %r; using abook Dark", theme_id)
        theme_id = "builtin:abook-dark"
    engine, name = theme_id.split(":", 1)
    style = ttk.Style(root)
    _snapshot_widget_colors(root)
    if engine == "tb" and HAS_TTKBOOTSTRAP:
        tb_style = ttkbootstrap.Style()
        tb_style.theme_use(name)
        palette = _palette_from_colors(tb_style.colors)
    elif engine == "ttkthemes" and HAS_TTKTHEMES:
        ttkthemes.ThemedStyle(root).set_theme(name)
        palette = _palette_from_style(style)
    elif engine == "sv" and HAS_SV_TTK:
        sv_ttk.set_theme(name)
        palette = NAMED_PALETTES.get(theme_id, _palette_from_style(style))
    elif engine == "tcl":
        style.theme_use(name)
        palette = NAMED_PALETTES.get(theme_id, _palette_from_style(style))
    elif engine == "tk":
        style.theme_use(name)
        palette = _palette_from_style(style)
    else:
        # abook Dark keeps the stock ttk theme while restoring the original palette.
        style.theme_use("clam")
        palette = dict(DEFAULT_PALETTE)
    active = _set_palette(palette)
    try:
        root.tk.call("tk_setPalette",
                     "background", active["DARK"],
                     "foreground", active["FG"],
                     "selectBackground", active["ACCENT2"],
                     "selectForeground", active["WHITE"],
                     "activeBackground", active["ACCENT2"],
                     "activeForeground", active["WHITE"],
                     "highlightColor", active["ACCENT"],
                     "insertBackground", active["WHITE"])
    except tk.TclError:
        LOG.debug("tk_setPalette unavailable for this theme")
    _configure_ttk_styles(root)
    # Theme engines can rebuild widget styles after <<ThemeChanged>> is delivered.
    root.after_idle(_configure_ttk_styles, root)
    _recolor_widgets(root)
    if save:
        save_upload_json(THEME_SETTINGS_FILE, {"theme": theme_id})
    LOG.info("Theme applied: %s", theme_id)
    root.event_generate("<<AbookThemeChanged>>")
    return theme_id


def run_upload_command(args, stage, cwd, secrets_to_hide, password_input=None, env=None, output=None):
    """Stream redacted tool output and retain its tail for failure diagnostics."""
    tail = deque(maxlen=80)
    try:
        with subprocess.Popen(args, cwd=cwd, text=True, errors="replace", env=env,
                              stdin=subprocess.PIPE if password_input is not None else subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0) as process:
            if password_input is not None:
                # A tool can exit before reading its password when setup fails.
                try:
                    with process.stdin:
                        process.stdin.write(password_input)
                except BrokenPipeError:
                    pass
            for line in process.stdout:
                line = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", line).strip()
                for secret in secrets_to_hide:
                    if isinstance(secret, str) and secret:
                        line = line.replace(secret, "[redacted]")
                if line:
                    tail.append(line[-3000:])
                    if output is not None:
                        output(line[-3000:])
    except OSError as error:
        raise RuntimeError(stage + ": " + str(error)) from None
    if process.returncode:
        diagnostic = "\n".join(tail)
        raise RuntimeError("{} exited {}\n{}".format(stage, process.returncode, diagnostic[-3000:]))


def nyuu_runtime(executable):
    """Prefer the Node runtime installed alongside a configured Nyuu executable."""
    directory = os.path.dirname(os.path.abspath(executable))
    if not os.access(os.path.join(directory, "node.exe" if IS_WINDOWS else "node"), os.X_OK):
        return None
    return dict(os.environ, PATH=directory + os.pathsep + os.environ.get("PATH", ""))


def nyuu_startup_failed(error):
    """Identify the native encoder ABI error raised before Nyuu can upload."""
    return "yencode.node" in error and "NODE_MODULE_VERSION" in error


def publish_upload_nzb(source, destination, job, files):
    """Validate Nyuu's manifest and publish it atomically without overwriting."""
    tree = ET.parse(source)
    rows = tree.findall("{*}file")
    if tree.getroot().tag.split("}")[-1] != "nzb" or len(rows) != len(files):
        raise RuntimeError("NZB file count does not match the uploaded file list.")
    for row in rows:
        segments = row.findall("{*}segments/{*}segment")
        if not segments or any(not (segment.text or "").strip() for segment in segments):
            raise RuntimeError("NZB contains a file without usable article IDs.")
        if job.get("upload_name", job["release"]) not in row.get("subject", ""):
            raise RuntimeError("NZB subject is missing the saved Search String.")
    passwords = [node.text for node in tree.findall("{*}head/{*}meta")
                 if node.get("type") == "password"]
    expected_passwords = [job["password"]] if job["password"] else []
    if passwords != expected_passwords:
        raise RuntimeError("NZB password metadata does not match the queued job.")
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destination)) as temporary:
        candidate = os.path.join(temporary, "complete.nzb")
        shutil.copyfile(source, candidate)
        os.chmod(candidate, 0o600)
        if IS_WINDOWS:
            # Windows rename rejects an existing destination and also works without hard links.
            os.rename(candidate, destination)
        else:
            os.link(candidate, destination)


def process_upload_job(job, settings, update, output=None):
    """Archive, verify, create parity, upload, and install one book's NZB.

    Args:
        job: Persisted book, archive password, and release identifier.
        settings: Snapshot of the configured tools and upload options.
        update: Callback that persists each stage before its external work.
        output: Optional callback for redacted tool output lines.
    """
    source = os.path.realpath(job["folder"])
    destination = job["nzb"]
    if os.path.lexists(destination):
        raise RuntimeError("NZB already exists: " + destination)
    if not os.path.isdir(source):
        raise RuntimeError("Book folder is unavailable: " + source)
    size = 0
    for root, directories, names in os.walk(source):
        if any(os.path.islink(os.path.join(root, name)) for name in directories + names):
            raise RuntimeError("Book folder contains a symbolic link.")
        for name in names:
            path = os.path.join(root, name)
            if not os.path.isfile(path):
                raise RuntimeError("Book folder contains a non-regular file.")
            size += os.path.getsize(path)
    password = job["password"]
    if password != password.strip() or any(
            ord(char) < 32 or char in "[]" or ord(char) == 127 for char in password):
        raise RuntimeError("Archive password must contain no brackets, control characters, or surrounding whitespace.")
    if IS_WINDOWS and '"' in password:
        raise RuntimeError("A Windows RAR password cannot contain a double quote.")
    upload_name = job.get("upload_name", job["release"])
    if job.get("obfuscate", True):
        subject = settings["subject"].replace("{release}", job["release"])
        if job["release"] not in subject:
            raise RuntimeError("Subject template must contain {release}.")
    else:
        # Let Nyuu expand the real filename without interpreting book text as template tokens.
        subject = '[{0filenum}/{files}] - "{filename}" yEnc ({part}/{parts}) {filesize}'
    backend = settings["parity_backend"]
    if backend not in ("par2", "parpar"):
        raise RuntimeError("Parity backend must be par2 or parpar.")
    for key in ("rar", "parity_tool", "nyuu"):
        if not shutil.which(settings[key]):
            raise RuntimeError("Cannot find configured executable: " + settings[key])
    with open(settings["nyuu_config"], encoding="utf-8") as existing:
        nyuu_config = json.load(existing)
    secrets_to_hide = [password, nyuu_config.get("password"), nyuu_config.get("user")]
    staging_root = os.path.realpath(settings["stage_dir"])
    if os.path.commonpath((source, staging_root)) == source:
        raise RuntimeError("Staging directory must be outside the source book folder.")
    os.makedirs(staging_root, mode=0o700, exist_ok=True)
    os.makedirs(os.path.dirname(destination), exist_ok=True)
    stage = tempfile.mkdtemp(prefix=job["release"] + "-", dir=staging_root)
    job["stage_dir"] = stage
    if shutil.disk_usage(stage).free < size * (1 + float(settings["parity_percent"]) / 100) + 1048576:
        raise RuntimeError("Insufficient space for archive and recovery files.")
    archive = os.path.join(stage, upload_name + ".rar")
    update("archiving")
    # WinRAR creation requires the password switch value when run without a console.
    rar_prompt = password if not IS_WINDOWS else ""
    rar_password_arg = password if IS_WINDOWS else ""
    archive_password_args = ["-hp" + rar_password_arg] if password else []
    run_upload_command(
        [settings["rar"], "a", "-cfg-", "-r", *archive_password_args,
         "-m" + str(settings["compression"]), "-v" + str(settings["volume"]),
         "--", archive, os.path.basename(source)],
        "RAR create", os.path.dirname(source), secrets_to_hide,
        password_input=rar_prompt + "\n" + rar_prompt + "\n" if rar_prompt else None, output=output)
    volumes = sorted(glob.glob(os.path.join(stage, "*.rar")))
    if not volumes:
        raise RuntimeError("RAR created no volumes.")
    update("verifying archive")
    test_password_args = ["-p" + rar_password_arg] if password else []
    run_upload_command([settings["rar"], "t", "-cfg-", *test_password_args, "--", volumes[0]],
                       "RAR test", stage, secrets_to_hide,
                       password_input=rar_prompt + "\n" if rar_prompt else None, output=output)
    update("creating parity")
    block = str(settings["parity_block_bytes"])
    percent = str(settings["parity_percent"])
    memory = str(settings["parity_memory_mb"])
    if backend == "parpar":
        # ParPar treats a bare slice value as a count; a b suffix means bytes.
        parity = [settings["parity_tool"], "-s", block + "b", "-r", percent + "%",
                  "-m", memory + "M", "-o", archive]
    else:
        parity = [settings["parity_tool"], "create", "-s" + block, "-r" + percent,
                  "-m" + memory, "--", archive + ".par2"]
    run_upload_command(parity + volumes, "PAR2", stage, secrets_to_hide, output=output)
    recovery = sorted(glob.glob(os.path.join(stage, "*.par2")))
    if not recovery:
        raise RuntimeError("Parity tool created no PAR2 files.")
    files = volumes + recovery
    temporary_nzb = os.path.join(stage, "upload.nzb")
    private_config = os.path.join(stage, "nyuu.json")
    nyuu_config.update({"groups": settings["group"], "out": temporary_nzb,
                        "subject": subject, "nzb-subject": subject,
                        "nzb-password": [password] if password else [], "nzb-title": os.path.basename(source),
                        "skip-errors": [], "overwrite": False, "quiet": False,
                        "progress": ["log:2s"],
                        "nzb-del-incomplete": False,
                        "check-connections": max(1, int(nyuu_config.get("check-connections") or 0)),
                        "check-tries": max(1, int(nyuu_config.get("check-tries") or 0)),
                        "check-post-tries": 0})
    # Nyuu applies custom meta tags after its standard password option.
    if isinstance(nyuu_config.get("meta"), dict):
        nyuu_config["meta"].pop("password", None)
    if not job.get("obfuscate", True):
        # Override inherited filename obfuscation for jobs with readable names.
        nyuu_config.update({"filename": "{basename}", "yenc-name": "{filename}"})
    save_upload_json(private_config, nyuu_config)
    try:
        update("uploading")
        executable = shutil.which(settings["nyuu"])
        run_upload_command([executable, "-C", private_config] + files,
                           "Nyuu", stage, secrets_to_hide, env=nyuu_runtime(executable), output=output)
        update("validating NZB")
        publish_upload_nzb(temporary_nzb, destination, job, files)
    finally:
        os.unlink(private_config)


class App(APP_BASE):
    # footer.txt lives next to the script
    FOOTER_FILE = os.path.join(CONFIG_DIR, "footer.txt")

    def __init__(self, initial=None):
        """Initialize application widgets and load configured user settings."""
        LOG.info("Application window initializing: initial_path=%s", initial or "")
        APP_BASE.__init__(self)
        self._theme_applying = False
        self._theme_catalog = build_theme_catalog(self)
        apply_theme(self, load_theme_selection(), save=False)
        self._enable_hidden_files_toggle()
        self.title(APP_TITLE)
        self.geometry("1280x820")
        self.configure(bg=DARK)
        self.resizable(True, True)
        self.minsize(900, 600)
        self.bind("<F11>", lambda e: self._toggle_maximize())
        self.bind("<Map>", self._on_first_map, add="+")

        self._fi = {}
        self._analysis_request = 0
        self._upload_window = None
        self._upload_jobs = None
        self._upload_running = False
        self._upload_output = deque(maxlen=1000)
        self._upload_review = None
        self._meta = {}
        self._analysis_fields = set()
        self._results = []
        self._source = ""
        self._cover_photo = None
        self._cover_bytes = b""
        self._cover_source_url = ""
        self._catbox_uploading = False
        self._selection_id = 0
        self._drop_queue = queue_mod.Queue()
        self._config_mtimes = None
        self._mapped = False
        self._browser_import_server = None
        self._browser_import_queue = queue_mod.Queue(maxsize=1)
        self.protocol("WM_DELETE_WINDOW", self._close_app)

        self._build()
        self.after_idle(self._install_edit_menus)
        self._load_footer()   # load saved password after widgets exist
        self._load_boards()   # load forum boards into dropdown
        self._load_footer_entries()   # load footer text list into dropdown
        self.after(2000, self._poll_config_files)   # auto-reload edited config
        self.after(150, self._poll_drop_queue)
        if initial:
            self._path_var.set(initial)
            self.after(350, self._analyze)

    # ── top-level build ────────────────────────────────────────────────────
    def _build(self):
        """Build the metadata search, editing, and posting interface."""
        self._hdr()
        body = tk.Frame(self, bg=DARK)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        # left+middle combined so the bottom bar can span both columns
        lm = tk.Frame(body, bg=DARK)
        lm.pack(side="left", fill="both", expand=True, padx=(0, 8))
        top = tk.Frame(lm, bg=DARK)
        top.pack(fill="both", expand=True)
        self._col_left(top)
        self._col_mid(top)
        self._col_bottom(lm)
        self._col_right(body)
        self._statusbar()

    def _hdr(self):
        """Build the application header and workflow controls."""
        h = tk.Frame(self, bg=ACCENT2, height=48)
        h.pack(fill="x")
        h.pack_propagate(False)
        title_wrap = tk.Frame(h, bg=ACCENT2)
        title_wrap.pack(side="left", padx=14)
        tk.Label(title_wrap, text=APP_TITLE,
                 font=("Verdana", 13, "bold"), bg=ACCENT2, fg=WHITE).pack(side="left")
        tk.Label(title_wrap, text="  (based on Abook NFO Generator by stalkerama)",
                 font=("Verdana", 7), bg=ACCENT2, fg=MUTED).pack(side="left", pady=(5, 0))
        bf = tk.Frame(h, bg=ACCENT2)
        bf.pack(side="right", padx=8)
        self._theme_var = tk.StringVar()
        self._theme_combo = ttk.Combobox(
            bf, textvariable=self._theme_var, state="readonly", width=26,
            values=[label for _, label, _ in self._theme_catalog])
        tk.Label(bf, text="Theme:", bg=ACCENT2, fg=WHITE,
                 font=("Verdana", 8)).pack(side="left", padx=(0, 4))
        self._theme_combo.pack(side="left", padx=(0, 8))
        self._sync_theme_selector(load_theme_selection())
        self._theme_combo.bind("<<ComboboxSelected>>", self._on_theme_selected)
        self._btn(bf, "Upload & Post", self._open_upload_queue).pack(side="left", padx=4)
        if not IS_WINDOWS:
            self._btn(bf, "Install Linux Integration", self._install, bg=ACCENT).pack(side="left", padx=4)
            self._btn(bf, "Uninstall", self._uninstall, bg=MUTED_BTN, fg=MUTED).pack(side="left")

    def _sync_theme_selector(self, theme_id):
        """Keep the header theme selector aligned with the active theme."""
        for item_id, label, _ in self._theme_catalog:
            if item_id == theme_id:
                self._theme_var.set(label)
                return

    def _on_theme_selected(self, event=None):
        """Apply and remember the theme chosen from the header selector.

        Args:
            event: Optional Tk virtual event payload from the Combobox.

        Returns:
            None.
        """
        if self._theme_applying:
            return
        label = self._theme_var.get()
        theme_id = next((item_id for item_id, text, _ in self._theme_catalog
                         if text == label), None)
        if not theme_id:
            return
        self._theme_applying = True
        try:
            apply_theme(self, theme_id)
        except Exception:
            LOG.exception("Could not apply selected theme %s", theme_id)
            messagebox.showerror("Theme", "Could not apply the selected theme.", parent=self)
        finally:
            self._theme_applying = False
            self._sync_theme_selector(theme_id)

    # ── left column ────────────────────────────────────────────────────────
    def _col_left(self, parent):
        """Build the source picker, cover controls, and configuration controls."""
        f = tk.Frame(parent, bg=DARK, width=260)
        f.pack(side="left", fill="y", padx=(0, 8))
        f.pack_propagate(False)

        # Source
        self._sec(f, "Source File / Folder")
        row = tk.Frame(f, bg=DARK)
        row.pack(fill="x", pady=3)
        self._path_var = tk.StringVar()
        tk.Entry(row, textvariable=self._path_var, bg=EBGC, fg=FG,
                 insertbackground=WHITE, relief="flat",
                 font=("Courier", 8), bd=3).pack(side="left", fill="x", expand=True)
        self._btn(row, "...", self._browse, padx=5).pack(side="right", padx=(4, 0))
        self._btn(f, "Analyze File", self._analyze, bg=PRIMARY_BTN).pack(fill="x", pady=(3, 8))

        # Cover
        self._sec(f, "Cover Preview")
        self._cover_lbl = tk.Label(f, bg=PANEL, text="(no image)", fg=MUTED,
                                    font=("Verdana", 8))
        self._cover_lbl.pack(fill="x", pady=3)
        self._btn(f, "Extract Cover", self._extract_cover,
                  bg=PRIMARY_BTN).pack(fill="x", pady=(2, 0))
        self._btn(f, "Upload Cover to Catbox", self._catbox_upload,
                  bg=COVER_BTN, fg=YELLOW).pack(fill="x", pady=(2, 8))

        # Module status
        self._sec(f, "Modules")
        for name, ok in [("requests", HAS_REQUESTS), ("beautifulsoup4", HAS_BS4),
                          ("mutagen", HAS_MUTAGEN), ("pillow", HAS_PIL),
                          ("selenium", HAS_SELENIUM), ("pywebview", HAS_WEBVIEW)]:
            c = GREEN if ok else ERR
            tk.Label(f, text=("  [OK] " if ok else "  [--] ") + name,
                     bg=DARK, fg=c, font=("Courier", 8), anchor="w").pack(fill="x")

        # Config / Footer quick-open buttons + reload
        cf_row = tk.Frame(f, bg=DARK)
        cf_row.pack(fill="x", pady=(6, 0))
        self._btn(cf_row, "Config", lambda: self._open_config_file(BOARD_CONFIG_FILE),
                  bg=SUBTLE_BTN, fg=GREEN).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(cf_row, "Footer", self._edit_footers,
                  bg=SUBTLE_BTN, fg=GREEN).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(cf_row, "Reload", self._reload_configs,
                  bg=SUBTLE_BTN, fg=YELLOW).pack(side="left", fill="x", expand=True)
        self._btn(f, "Forum Login", self._prompt_credentials,
                  bg=SUBTLE_BTN, fg=GREEN).pack(fill="x", pady=(3, 0))

    # ── middle column ──────────────────────────────────────────────────────
    def _col_mid(self, parent):
        """Build search controls and editable book metadata fields."""
        f = tk.Frame(parent, bg=DARK, width=400)
        f.pack(side="left", fill="both", expand=True, padx=(0, 8))
        # Do NOT pack_propagate(False) so it can grow

        # Search
        self._sec(f, "Search")
        sr = tk.Frame(f, bg=DARK)
        sr.pack(fill="x", pady=3)
        tk.Label(sr, text="Title:", bg=DARK, fg=MUTED,
                 font=("Verdana", 8)).grid(row=0, column=0, sticky="w", padx=(0, 3))
        self._st = tk.Entry(sr, bg=EBGC, fg=FG, insertbackground=WHITE,
                             relief="flat", font=("Verdana", 9), bd=3)
        self._st.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self._btn(sr, "Swap", self._swap_search_fields, pady=2, padx=5).grid(
            row=0, column=2, padx=(0, 8))
        tk.Label(sr, text="Author:", bg=DARK, fg=MUTED,
                 font=("Verdana", 8)).grid(row=0, column=3, sticky="w", padx=(0, 3))
        self._sa = tk.Entry(sr, bg=EBGC, fg=FG, insertbackground=WHITE,
                             relief="flat", font=("Verdana", 9), bd=3, width=16)
        self._sa.grid(row=0, column=4, sticky="ew")
        # Enter in title or author field runs the same action as the Search button.
        self._st.bind("<Return>", lambda e: self._search())
        self._sa.bind("<Return>", lambda e: self._search())
        sr.columnconfigure(1, weight=2)
        sr.columnconfigure(4, weight=1)
        self._btn(f, "Search  (Audible / Open Library / Google Books / Book Cave / Big Finish / TARDIS)",
                  self._search, bg=ACCENT, pady=5).pack(fill="x", pady=4)
        browser_row = tk.Frame(f, bg=DARK)
        browser_row.pack(fill="x")
        self._btn(browser_row, "Google Books ↗", lambda: self._open_browser_search("Google Books")
                  ).pack(side="left", padx=(0, 4))
        self._btn(browser_row, "Goodreads ↗", lambda: self._open_browser_search("Goodreads")
                  ).pack(side="left", padx=(0, 4))
        self._btn(browser_row, "Copy import code", self._copy_browser_import_code).pack(side="left")

        # Results listbox
        self._sec(f, "Results  — double-click to load metadata")
        rf = tk.Frame(f, bg=PANEL)
        rf.pack(fill="x", pady=3)
        self._lb = tk.Listbox(rf, height=5, bg=PANEL, fg=FG,
                               selectbackground=ACCENT, relief="flat",
                               font=("Verdana", 8), activestyle="none")
        sb = tk.Scrollbar(rf, orient="vertical", command=self._lb.yview)
        self._lb.configure(yscrollcommand=sb.set)
        self._lb.pack(side="left", fill="x", expand=True)
        sb.pack(side="right", fill="y")
        self._lb.bind("<Double-Button-1>", self._select)
        self._lb.bind("<Return>", self._select)
        # Single-click selects; Enter or button opens browser
        self._btn(f, "Open Selected in Browser  ↗", self._open_url,
                  bg=SUBTLE_BTN, fg=GREEN, pady=3).pack(fill="x", pady=(2, 6))

        # Metadata: Title+Author stay 2-col wide; remaining fields use 3 columns
        # to reclaim vertical space for cover/description/bottom bar.
        self._sec(f, "Metadata  (edit as needed)")
        self._flds = {}

        ta = tk.Frame(f, bg=DARK)
        ta.pack(fill="x", pady=2)
        for i, (key, lbl) in enumerate((("title", "Title"), ("author", "Author"))):
            cell = tk.Frame(ta, bg=DARK)
            cell.pack(side="left", fill="x", expand=True,
                      padx=(0, 6) if i == 0 else (0, 0))
            tk.Label(cell, text=lbl + ":", bg=DARK, fg=MUTED,
                     font=("Verdana", 7), anchor="w").pack(fill="x")
            e = tk.Entry(cell, bg=EBGC, fg=FG, insertbackground=WHITE,
                         relief="flat", font=("Verdana", 9), bd=3)
            e.pack(fill="x", pady=(0, 2))
            self._flds[key] = e

        gf = tk.Frame(f, bg=DARK)
        gf.pack(fill="x", pady=2)
        rest_defs = [
            ("narrator",        "Read By"),
            ("copyright",       "Copyright"),
            ("audio_copyright", "Audio Copyright"),
            ("release_date",    "Release Date"),
            ("series",          "Series"),
            ("book_number",     "Book Number"),
            ("publisher",       "Publisher"),
            ("chapters",        "Chapters"),
            ("duration",        "Duration"),
            ("media_format",    "Media Format"),
            ("total_files",     "Total Files"),
            ("total_size",      "Total Size"),
            ("encoded_at",      "Encoded At"),
        ]
        for i, (key, lbl) in enumerate(rest_defs):
            col = i % 3
            rn = (i // 3) * 2
            padx = (0, 6) if col < 2 else (0, 0)
            tk.Label(gf, text=lbl + ":", bg=DARK, fg=MUTED,
                     font=("Verdana", 7), anchor="w").grid(
                row=rn, column=col, sticky="w", padx=padx, pady=(2, 0))
            e = tk.Entry(gf, bg=EBGC, fg=FG, insertbackground=WHITE,
                         relief="flat", font=("Verdana", 9), bd=3)
            e.grid(row=rn + 1, column=col, sticky="ew",
                   padx=padx, pady=(0, 2))
            self._flds[key] = e
        for c in range(3):
            gf.columnconfigure(c, weight=1)

        # Cover URL (full width)
        cu_row = tk.Frame(f, bg=DARK)
        cu_row.pack(fill="x", pady=(4, 0))
        tk.Label(cu_row, text="Cover URL:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7)).pack(side="left", padx=(0, 6))
        self._catbox_lbl = tk.Label(cu_row, text="", bg=DARK, fg=YELLOW,
                                     font=("Verdana", 7))
        self._catbox_lbl.pack(side="right")
        cover_input = tk.Frame(f, bg=DARK)
        cover_input.pack(fill="x", pady=(0, 3))
        try:
            direct_cover = read_upload_json(COVER_SETTINGS_FILE, False) is True
        except (OSError, ValueError):
            LOG.warning("Could not read the Direct Link preference", exc_info=True)
            direct_cover = False
        self._direct_cover = tk.BooleanVar(value=direct_cover)
        self._hosted_cover_pair = ("", "")
        ttk.Checkbutton(cover_input, text="Direct Link", variable=self._direct_cover,
                        command=self._toggle_direct_cover).pack(side="left", padx=(0, 6))
        cu = tk.Entry(cover_input, bg=EBGC, fg=FG, insertbackground=WHITE,
                      relief="flat", font=("Verdana", 8), bd=3)
        cu.pack(side="left", fill="x", expand=True)
        self._flds["cover_url"] = cu

        # Description
        tk.Label(f, text="Description:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7), anchor="w").pack(fill="x", pady=(3, 0))
        desc_f = tk.Frame(f, bg=PANEL)
        desc_f.pack(fill="x", pady=(1, 3))
        self._desc = tk.Text(desc_f, height=4, bg=PANEL, fg=FG,
                              insertbackground=WHITE, relief="flat",
                              font=("Verdana", 8), wrap="word", bd=3)
        dsb = tk.Scrollbar(desc_f, orient="vertical", command=self._desc.yview)
        self._desc.configure(yscrollcommand=dsb.set)
        self._desc.pack(side="left", fill="x", expand=True)
        dsb.pack(side="right", fill="y")

        tk.Label(f, text="Audible Link:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7), anchor="w").pack(fill="x", pady=(3, 0))
        audible_entry = tk.Entry(f, bg=EBGC, fg=GREEN, insertbackground=WHITE,
                                 relief="flat", font=("Verdana", 8), bd=3)
        audible_entry.pack(fill="x", pady=(1, 3))
        self._flds["audible_url"] = audible_entry

    # ── bottom bar (spans columns 0-1) ────────────────────────────────────
    def _col_bottom(self, parent):
        f = tk.Frame(parent, bg=DARK, height=125)
        f.pack(side="bottom", fill="x")
        f.pack_propagate(False)

        # Row 1: search string / password / NZB / generate
        r1 = tk.Frame(f, bg=DARK)
        r1.pack(fill="x", pady=(8, 2))
        tk.Label(r1, text="Search String:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7)).pack(side="left", padx=(0, 4))
        self._filename = tk.Entry(r1, bg=EBGC, fg=FG, insertbackground=WHITE,
                                  relief="flat", font=("Verdana", 9), bd=3)
        self._filename.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(r1, text="Password:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7)).pack(side="left", padx=(0, 4))
        self._password = tk.Entry(r1, bg=EBGC, fg=FG, insertbackground=WHITE,
                                  relief="flat", font=("Verdana", 9), bd=3)
        self._password.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(r1, "Read from NZB", self._read_nzb,
                  bg=COVER_BTN, fg=YELLOW).pack(side="left", padx=(0, 6))
        self._btn(r1, "  ► Generate BBCode  ", self._generate,
                  bg=GREEN, fg=DARK, padx=12).pack(side="left")

        # Row 2: forum board / post / footer
        r2 = tk.Frame(f, bg=DARK)
        r2.pack(fill="x", pady=(2, 2))
        tk.Label(r2, text="Forum Board:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7)).pack(side="left", padx=(0, 4))
        self._board_var = tk.StringVar()
        self._board_combo = ttk.Combobox(r2, textvariable=self._board_var,
                                          state="readonly", font=("Verdana", 8))
        self._board_combo.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._btn(r2, "  ► Post to Forum  ", self._post_to_forum,
                  bg=ACCENT, fg=WHITE, padx=12).pack(side="left", padx=(0, 10))
        self._btn(r2, " Publish via API ", self._publish_to_forum_api,
                  bg="#8f2938", fg=WHITE, padx=8).pack(side="left", padx=(0, 8))
        self._btn(r2, " API Key ", self._set_forum_api_key,
                  bg=MUTED_BTN, fg=WHITE, padx=6).pack(side="left", padx=(0, 8))
        tk.Label(r2, text="Footer:", bg=DARK, fg=MUTED,
                 font=("Verdana", 7)).pack(side="left", padx=(0, 4))
        self._footer_var = tk.StringVar()
        self._footer_combo = ttk.Combobox(r2, textvariable=self._footer_var,
                                           state="readonly", font=("Verdana", 8))
        self._footer_combo.pack(side="left", fill="x", expand=True)

        # NZB drag-and-drop strip
        drop = tk.Frame(f, bg=DARK)
        drop.pack(fill="x", pady=(2, 8))
        self._nzb_hint = tk.Label(drop, text="Drop an .nzb file here", bg=DARK, fg=MUTED,
                                  font=("Verdana", 7))
        self._nzb_hint.pack()
        self._setup_nzb_drop(drop)

    # ── right column ───────────────────────────────────────────────────────
    def _col_right(self, parent):
        f = tk.Frame(parent, bg=DARK, width=380)
        f.pack(side="left", fill="both", expand=False)
        f.pack_propagate(False)

        self._sec(f, "BBCode Output")

        # Output text box — fills all available space
        of = tk.Frame(f, bg=PANEL)
        of.pack(fill="both", expand=True, pady=3)
        self._out = tk.Text(of, bg=PANEL, fg=GREEN, relief="flat",
                             font=("Courier New", 8), wrap="word", bd=4,
                             undo=True)
        osb = tk.Scrollbar(of, orient="vertical", command=self._out.yview)
        self._out.configure(yscrollcommand=osb.set)
        self._out.pack(side="left", fill="both", expand=True)
        osb.pack(side="right", fill="y")

        # Copy + Save side by side
        br = tk.Frame(f, bg=DARK)
        br.pack(fill="x", pady=(4, 0))
        self._btn(br, "Copy to Clipboard", self._copy, bg=ACCENT2).pack(
            side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(br, "Save as .nfo", self._save, bg=PRIMARY_BTN).pack(
            side="left", fill="x", expand=True)

    # ── status bar ─────────────────────────────────────────────────────────
    def _statusbar(self):
        self._sv = tk.StringVar(value="Ready.")
        tk.Label(self, textvariable=self._sv, bg="#0d1117", fg=MUTED,
                 font=("Verdana", 7), anchor="w", pady=3).pack(fill="x", padx=12)

    # ── widget helpers ─────────────────────────────────────────────────────
    def _btn(self, parent, text, cmd, bg=ACCENT2, fg=WHITE, pady=4, padx=8):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                         relief="flat", cursor="hand2",
                         font=("Verdana", 8, "bold"), pady=pady, padx=padx,
                         activebackground=ACCENT, activeforeground=WHITE)

    def _sec(self, parent, lbl):
        tk.Label(parent, text=lbl, bg=DARK, fg=ACCENT,
                 font=("Verdana", 8, "bold"), anchor="w").pack(fill="x", pady=(8, 0))

    def _txtbox(self, parent, height=6, fg=FG):
        t = tk.Text(parent, height=height, bg=PANEL, fg=fg, relief="flat",
                    font=("Courier", 8), state="disabled", wrap="word", bd=3)
        t.pack(fill="x", pady=3)
        return t

    def _set_ro(self, widget, text):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def _status(self, msg):
        self._sv.set(msg)
        self.update_idletasks()

    # ── password persistence ───────────────────────────────────────────────
    def _load_footer(self):
        """Load only the saved password. The search string is intentionally not persisted."""
        try:
            if os.path.exists(self.FOOTER_FILE):
                mode = "r"
                with open(self.FOOTER_FILE, mode) as f:
                    raw = f.read()
                if not PY3 and not isinstance(raw, text_type):
                    raw = raw.decode("utf-8", "replace")
                self._password.delete(0, "end")
                self._password.insert(0, raw.strip())
        except Exception:
            LOG.exception("Could not load saved password")

    def _save_footer(self):
        """Save only the password. The search string is intentionally not persisted."""
        text = self._password.get().strip()
        try:
            if PY3:
                with open(self.FOOTER_FILE, "w", encoding="utf-8") as f:
                    f.write(text)
            else:
                with open(self.FOOTER_FILE, "wb") as f:
                    f.write(text.encode("utf-8"))
        except Exception:
            LOG.exception("Could not save password")

    def _load_boards(self):
        """Load forum boards, credentials, and browser choice from config into the combobox."""
        data = load_boards()
        self._boards = data.get("boards", [])
        key = _forum_upload_api_key()
        if key:
            try:
                cached = read_upload_json(API_BOARDS_FILE, {})
                if cached.get("key_id") == _api_board_cache_id(key) and isinstance(cached.get("boards"), list):
                    local_labels = {board["url"]: board["label"] for board in self._boards}
                    self._boards = [dict(board, label=local_labels.get(board["url"], board["label"]))
                                    for board in cached["boards"]]
            except (AttributeError, KeyError, OSError, ValueError, TypeError):
                LOG.warning("Could not read the saved API board list")
        self._forum_username = data.get("username", "")
        self._forum_password = data.get("password", "")
        self._forum_browser = data.get("browser", "webview") or "webview"
        self._mem_username = ""
        self._mem_password = ""
        if hasattr(self, "_board_combo"):
            self._board_combo["values"] = [b["label"] for b in self._boards]
            if self._boards:
                self._board_combo.current(0)
            else:
                self._board_combo.set("")

    def _load_footer_entries(self):
        """Populate the footer combobox from footers.json.

        First entry is always the literal "(none)" placeholder; selecting it
        adds nothing to the post. The remaining entries mirror the hand-edited
        footer text list from the config file."""
        self._footer_lines = load_footer_lines()
        if not hasattr(self, "_footer_combo"):
            return
        values = ["(none)"] + self._footer_lines
        self._footer_combo["values"] = values
        self._footer_combo.current(0)

    def _reload_configs(self):
        """Re-read boards.json and footers.json, keeping current selections.

        Runs from the Reload button or the file-watcher poll. Board and footer
        dropdown selections are preserved by label when the entry still exists,
        and session-only credentials held in memory are kept."""
        LOG.info("Reloading user configuration")
        cur_board = self._board_var.get() if hasattr(self, "_board_var") else ""
        cur_foot = self._footer_var.get() if hasattr(self, "_footer_var") else ""
        mem_user, mem_pass = getattr(self, "_mem_username", ""), getattr(self, "_mem_password", "")
        self._load_boards()
        self._load_footer_entries()
        self._mem_username, self._mem_password = mem_user, mem_pass
        if hasattr(self, "_board_combo"):
            labels = list(self._board_combo["values"])
            if cur_board in labels:
                self._board_combo.current(labels.index(cur_board))
        if hasattr(self, "_footer_combo"):
            labels = list(self._footer_combo["values"])
            if cur_foot in labels:
                self._footer_combo.current(labels.index(cur_foot))
        self._status("Config reloaded.")

    def _poll_config_files(self):
        """Watch boards.json and footers.json for external edits and reload.

        Runs every 2 seconds from the Tk event loop; reloads both dropdowns
        only when a config file's mtime changes, so hand-edited config is picked
        up without restarting the program. A change newer than half a second is
        deferred to the next tick so a mid-save read never sees a partial file."""
        now = time.time()
        current = {}
        changed = False
        for key, path in (("boards", BOARD_CONFIG_FILE), ("footers", FOOTER_LINES_FILE)):
            try:
                current[key] = os.path.getmtime(path)
            except OSError:
                current[key] = 0
        if getattr(self, "_config_mtimes", None) is not None and current != self._config_mtimes:
            # Defer reload if a file is likely mid-save right now.
            recent = any(0 < m < now - 0.5 for m in current.values())
            if recent:
                changed = True
            else:
                self._reload_configs()
        self._config_mtimes = current
        if not changed:
            self.after(2000, self._poll_config_files)
        else:
            self.after(700, self._poll_config_files)

    def _run_initial_setup(self):
        """Open the first-run setup before showing the main window."""
        try:
            saved = read_upload_json(INITIAL_SETUP_FILE, {})
        except (OSError, ValueError, TypeError):
            saved = {}
        if isinstance(saved, dict) and saved.get("completed"):
            board = saved.get("board")
            if board in self._board_combo["values"]:
                self._board_combo.set(board)
            return True

        self.withdraw()
        dialog = tk.Toplevel(self)
        dialog.title("Abook Setup")
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        ttk.Label(frame, text="Choose how you’ll post and whether to set up Usenet uploads.",
                  wraplength=460).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))
        api_status = tk.StringVar(master=dialog, value=(
            "A key is saved. Load its current board list." if _forum_upload_api_key()
            else "Add a developer key to load the boards it can publish to."))
        login_status = tk.StringVar(master=dialog, value=(
            "Forum login saved." if self._forum_username and self._forum_password
            else "Optional for posting through the browser."))
        try:
            upload_configured = not self._upload_setup_error(self._current_upload_settings())
        except (OSError, ValueError, TypeError):
            upload_configured = False
        upload_status = tk.StringVar(master=dialog, value=(
            "Usenet upload settings saved." if upload_configured
            else "Optional. You can set this up when you first upload."))
        completed = False
        picker = ttk.Combobox(frame, state="readonly", width=35, textvariable=self._board_var,
                              values=self._board_combo["values"])

        def configure_api():
            """Save or refresh the key and show its discovered boards in setup."""
            if self._set_forum_api_key(parent=dialog):
                picker["values"] = self._board_combo["values"]
                api_status.set("{} boards loaded for your API key.".format(len(self._boards)))
            dialog.grab_set()

        def configure_login():
            """Let the user enter credentials for browser posting."""
            if self._prompt_credentials(parent=dialog):
                login_status.set("Forum login configured.")
            dialog.grab_set()

        def configure_upload():
            """Run the optional Usenet setup using the existing upload form."""
            settings = self._open_upload_settings(
                setup_error="Enter the Usenet and posting defaults for new upload jobs.",
                parent=dialog)
            if settings is not None:
                upload_status.set("Usenet upload settings saved.")
                finish_button.configure(text="Finish Setup")
            dialog.grab_set()

        def finish():
            """Save the initial board preference and finish the one-time setup."""
            nonlocal completed
            try:
                save_upload_json(INITIAL_SETUP_FILE, {"completed": True, "board": picker.get()})
            except OSError as error:
                messagebox.showerror("Abook Setup", str(error), parent=dialog)
                return
            completed = True
            dialog.destroy()

        for row, (label, callback, status) in enumerate((
            ("API Key and Boards…", configure_api, api_status),
            ("Forum Login…", configure_login, login_status),
            ("Usenet Upload Setup…", configure_upload, upload_status),
        ), start=1):
            ttk.Button(frame, text=label, command=callback).grid(row=row, column=0, sticky="ew", pady=5)
            ttk.Label(frame, textvariable=status, wraplength=280, justify="left").grid(
                row=row, column=1, sticky="w", padx=(12, 0), pady=5)
        ttk.Label(frame, text="Default forum board").grid(row=4, column=0, sticky="w", pady=(10, 5))
        picker.grid(row=4, column=1, sticky="ew", padx=(12, 0), pady=(10, 5))
        finish_button = ttk.Button(
            frame, text="Finish Setup" if upload_configured else "Finish Setup Without Usenet", command=finish)
        finish_button.grid(row=5, column=1, sticky="e", pady=(12, 0))
        dialog.grab_set()
        self.wait_window(dialog)
        if completed:
            self.deiconify()
        return completed

    def _prompt_credentials(self, parent=None):
        """Show a modal dialog collecting the forum username/password.

        Returns True when usable credentials were provided. With the save box
        ticked they are written to boards.json (0600); otherwise they are held
        only in memory and never written to disk."""
        parent = self if parent is None else parent
        dialog = tk.Toplevel(parent)
        dialog.title("Forum Login")
        dialog.configure(bg=DARK)
        dialog.resizable(False, False)
        dialog.transient(parent)
        try:
            dialog.grab_set()
        except Exception:
            pass
        frame = tk.Frame(dialog, bg=DARK, padx=18, pady=14)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="Post-to-forum login", bg=DARK, fg=FG,
                 font=("Verdana", 11, "bold")).grid(row=0, column=0, columnspan=2,
                                                    sticky="w", pady=(0, 10))
        tk.Label(frame, text="Username:", bg=DARK, fg=FG).grid(row=1, column=0, sticky="e", padx=(0, 8))
        var_user = tk.StringVar()
        e_user = tk.Entry(frame, textvariable=var_user, bg=EBGC, fg=FG,
                          insertbackground=WHITE, relief="flat", width=32)
        e_user.grid(row=1, column=1, sticky="ew", pady=3)
        tk.Label(frame, text="Password:", bg=DARK, fg=FG).grid(row=2, column=0, sticky="e", padx=(0, 8))
        var_pass = tk.StringVar()
        e_pass = tk.Entry(frame, textvariable=var_pass, show="*", bg=EBGC, fg=FG,
                          insertbackground=WHITE, relief="flat", width=32)
        e_pass.grid(row=2, column=1, sticky="ew", pady=3)
        var_save = tk.BooleanVar(value=False)
        tk.Checkbutton(frame, text="Save credentials to config file",
                       variable=var_save, bg=DARK, fg=FG, activebackground=DARK,
                       selectcolor=DARK, anchor="w",
                       font=("Verdana", 9)).grid(row=3, column=0, columnspan=2,
                                                 sticky="w", pady=(10, 2))
        tk.Label(frame, text="Unchecked: used only while this program runs,\n"
                             "forgotten when it exits.",
                 bg=DARK, fg=YELLOW, justify="left",
                 font=("Verdana", 8)).grid(row=4, column=0, columnspan=2,
                                           sticky="w", pady=(0, 8))
        result = {"ok": False}

        def on_continue():
            result["ok"] = True
            dialog.destroy()

        def on_skip():
            dialog.destroy()

        bframe = tk.Frame(frame, bg=DARK)
        bframe.grid(row=5, column=0, columnspan=2, sticky="e")
        tk.Button(bframe, text="Skip", command=on_skip, bg=ACCENT2, fg=WHITE,
                  relief="flat", activebackground=ACCENT, padx=14).pack(side="left", padx=(0, 8))
        tk.Button(bframe, text="Continue", command=on_continue, bg=ACCENT2, fg=WHITE,
                  relief="flat", activebackground=ACCENT, padx=14).pack(side="left")
        dialog.bind("<Return>", lambda e: on_continue())
        dialog.bind("<Escape>", lambda e: on_skip())
        e_user.focus_set()
        dialog.wait_window()
        if not result["ok"]:
            return False
        username = var_user.get().strip()
        password = var_pass.get()
        if not username or not password:
            return False
        if var_save.get():
            if save_boards_credentials(username, password):
                self._forum_username = username
                self._forum_password = password
                self._status("Forum credentials saved to config.")
            else:
                self._mem_username = username
                self._mem_password = password
                self._status("Could not save forum credentials; using session-only.")
        else:
            self._mem_username = username
            self._mem_password = password
            self._status("Forum credentials set for this session only.")
        return True

    def _enable_hidden_files_toggle(self):
        """Add a "Show hidden files" checkbox to the native file dialogs.

        Forces Tk's tk_getOpenFile implementation to load (the bad option is
        caught and ignored), then turns on the show-hidden-files button with
        the checkbox unchecked by default, so hidden files stay hidden unless
        the user opts in per dialog."""
        try:
            self.tk.eval('catch {tk_getOpenFile -badoption}')
            self.tk.setvar('::tk::dialog::file::showHiddenBtn', 1)
            self.tk.setvar('::tk::dialog::file::showHiddenVar', 0)
        except Exception:
            LOG.exception("Could not enable hidden-files toggle in file dialogs")

    def _on_first_map(self, event):
        """Request a true window-manager maximize once the window is mapped.

        Tk cannot maximize a window on Linux itself: the "zoomed" state is only
        honored on Windows/macOS and winfo_workarea() is absent from this Tk
        build. Defer the request so the window is fully realized, then ask the
        window manager to maximize it via EWMH (wmctrl). The request is sent
        twice because the window manager may not have adopted the window yet on
        the first attempt."""
        if event.widget is not self:
            return
        if getattr(self, "_mapped", False):
            return
        self._mapped = True
        self.after(400, self._maximize_window)
        self.after(1600, self._maximize_window)

    def _maximize_window(self):
        """Fill the desktop work area and ask the WM to maximize the window.

        Two redundant strategies so the window fills the space between the
        taskbars/panels: first size it to the desktop work area read from the
        _NET_WORKAREA property (via xprop), then send the EWMH
        _NET_WM_STATE_MAXIMIZED request via wmctrl so the window manager
        treats it as a real maximize, exactly like its maximize button."""
        if IS_WINDOWS:
            self.state("zoomed")
            return
        try:
            out = subprocess.check_output(
                ["xprop", "-root", "_NET_WORKAREA"],
                stderr=subprocess.DEVNULL)
            nums = [int(n) for n in re.findall(r"-?\d+", out.decode("utf-8", "replace"))]
            if len(nums) >= 4:
                self.geometry("{0}x{1}+{2}+{3}".format(nums[2], nums[3], nums[0], nums[1]))
        except Exception:
            pass
        try:
            wid = hex(self.winfo_id())
            subprocess.call(
                ["wmctrl", "-i", "-r", wid, "-b",
                 "add,maximized_horz,maximized_vert"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _toggle_maximize(self):
        """Flip the window between maximized and windowed mode (F11)."""
        if IS_WINDOWS:
            self.state("normal" if self.state() == "zoomed" else "zoomed")
            return
        try:
            wid = hex(self.winfo_id())
            subprocess.call(
                ["wmctrl", "-i", "-r", wid, "-b",
                 "toggle,maximized_horz,maximized_vert"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _install_edit_menus(self):
        for w in self.winfo_children():
            self._walk_editable_widgets(w)

    def _walk_editable_widgets(self, widget):
        try:
            cls = widget.winfo_class()
            if cls in ("Entry", "TEntry", "Text"):
                widget.bind("<Button-3>", lambda e, ww=widget: self._show_edit_menu(e, ww), add="+")
            for child in widget.winfo_children():
                self._walk_editable_widgets(child)
        except Exception:
            pass

    def _show_edit_menu(self, event, widget):
        menu = tk.Menu(self, tearoff=0)
        def act(seq):
            try:
                widget.event_generate(seq)
            except Exception:
                pass
        menu.add_command(label="Cut", command=lambda: act("<<Cut>>"))
        menu.add_command(label="Copy", command=lambda: act("<<Copy>>"))
        menu.add_command(label="Paste", command=lambda: act("<<Paste>>"))
        menu.add_command(label="Delete", command=lambda: act("<<Clear>>"))
        menu.add_separator()
        def select_all():
            try:
                if widget.winfo_class() == "Text":
                    widget.tag_add("sel", "1.0", "end-1c")
                    widget.mark_set("insert", "1.0")
                else:
                    widget.selection_range(0, "end")
                    widget.icursor("end")
            except Exception:
                pass
        menu.add_command(label="Select All", command=select_all)
        try:
            widget.focus_set()
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try: menu.grab_release()
            except Exception: pass

    def _read_nzb(self):
        """Pick an NZB via file dialog and import its search code / password."""
        path = filedialog.askopenfilename(title="Select NZB file", filetypes=[("NZB files", "*.nzb"), ("All files", "*.*")])
        if path:
            self._load_nzb_path(path)

    def _load_nzb_path(self, path):
        """Import search code and optional password from an NZB file into the form.

        Also stores the path in the file field so Analyze File / double-click
        reopen works. Uses ``parse_nzb_text`` so both attribute and element
        subject styles are handled.
        """
        try:
            with open(path, "rb") as f:
                raw = f.read()
            text = raw.decode("utf-8", "replace") if PY3 else raw.decode("utf-8", "replace")
            parsed = parse_nzb_text(text)
            filename = parsed.get("search_code") or ""
            password = parsed.get("password") or ""
            if hasattr(self, "_path_var"):
                self._path_var.set(path)
            self._filename.delete(0, "end")
            self._filename.insert(0, filename)
            self._password.delete(0, "end")
            self._password.insert(0, password)
            # Pre-fill File Info from NZB when those fields are still blank.
            for key, pkey in (("total_size", "total_size"),
                              ("media_format", "media_format")):
                val = (parsed.get(pkey) or "").strip()
                if not val:
                    continue
                e = self._flds.get(key) if hasattr(self, "_flds") else None
                if e is not None and not e.get().strip():
                    e.delete(0, "end")
                    e.insert(0, val)
            bits = []
            if filename:
                bits.append("search code")
            if password:
                bits.append("password")
            if parsed.get("total_size"):
                bits.append("size " + parsed["total_size"])
            if bits:
                self._status("NZB loaded: " + ", ".join(bits)
                             + ". Fill Media Format / Total Files if needed.")
            else:
                self._status("NZB loaded but no search code found in subjects.")
        except Exception as e:
            LOG.exception("NZB import failed")
            messagebox.showerror("NZB Error", "Could not read NZB file:\n" + text_type(e))

    def _poll_drop_queue(self):
        try:
            while True:
                path = self._drop_queue.get_nowait()
                self._load_nzb_path(path)
        except queue_mod.Empty:
            pass
        except Exception:
            LOG.exception("Dropped NZB processing failed")
        try:
            self.after(150, self._poll_drop_queue)
        except Exception:
            pass

    def _setup_nzb_drop(self, widget):
        if HAS_TKDND:
            try:
                widget.drop_target_register(DND_FILES)
                def dropped(event):
                    try:
                        items = self.tk.splitlist(event.data)
                    except Exception:
                        items = [event.data]
                    for item in items:
                        path = text_type(item).replace("\x00", "").strip().strip('"{}')
                        if path.lower().endswith(".nzb"):
                            self._drop_queue.put(path)
                            break
                widget.dnd_bind('<<Drop>>', dropped)
                self._nzb_hint.configure(text="Drop an .nzb file here")
                return
            except Exception:
                LOG.exception("Linux drag-and-drop setup failed")
        self._nzb_hint.configure(text="Use Read from NZB (install tkinterdnd2 for drag-and-drop)")

    # ── file actions ───────────────────────────────────────────────────────
    def _browse(self):
        """Open bookmarked media browser and analyze the chosen folder or file.

        Args:
            self: Application window that receives the selected media path.

        Returns:
            None.
        """
        LOG.info("Browse for media requested")
        state = load_media_browser_state()
        current = _resolve_media_path(self._path_var.get())
        if os.path.isfile(current):
            current = os.path.dirname(current)
        if not os.path.isdir(current):
            current = state["last_folder"]
        if not os.path.isdir(current):
            current = os.path.expanduser("~")
        current = os.path.abspath(current)
        state["last_folder"] = current
        save_media_browser_state(state)

        dialog = tk.Toplevel(self)
        dialog.title("Browse Audiobook Media")
        dialog.geometry("760x500")
        dialog.minsize(600, 360)
        dialog.configure(bg=DARK)
        dialog.transient(self)
        dialog.grab_set()

        path_var = tk.StringVar(value=current)
        items = {}
        path_row = tk.Frame(dialog, bg=DARK)
        path_row.pack(fill="x", padx=10, pady=(10, 6))
        tk.Label(path_row, text="Folder:", bg=DARK, fg=FG).pack(side="left", padx=(0, 6))
        path_entry = tk.Entry(path_row, textvariable=path_var, bg=EBGC, fg=FG,
                              insertbackground=WHITE, relief="flat")
        path_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        browser_button_style = {"bg": ACCENT2, "fg": WHITE, "relief": "flat",
                                "activebackground": ACCENT, "activeforeground": WHITE,
                                "padx": 9, "pady": 4}

        main = tk.Frame(dialog, bg=DARK)
        main.pack(fill="both", expand=True, padx=10, pady=4)
        bookmark_frame = tk.Frame(main, bg=DARK, width=190)
        bookmark_frame.pack(side="left", fill="y", padx=(0, 8))
        bookmark_frame.pack_propagate(False)
        tk.Label(bookmark_frame, text="Bookmarks", bg=DARK, fg=FG,
                 anchor="w").pack(fill="x", pady=(0, 4))
        bookmark_list = tk.Listbox(bookmark_frame, bg=EBGC, fg=FG,
                                   selectbackground=ACCENT2, relief="flat",
                                   activestyle="none")
        bookmark_list.pack(fill="both", expand=True)
        item_frame = tk.Frame(main, bg=DARK)
        item_frame.pack(side="left", fill="both", expand=True)
        browser_style = ttk.Style(dialog)
        browser_style.configure("MediaBrowser.Treeview", background=EBGC,
                                foreground=FG, fieldbackground=EBGC, rowheight=24)
        browser_style.map("MediaBrowser.Treeview",
                          background=[("selected", ACCENT2)],
                          foreground=[("selected", WHITE)])
        browser_style.configure("MediaBrowser.Treeview.Heading",
                                background=ACCENT2, foreground=WHITE)
        columns = ("kind", "size")
        browser_tree = ttk.Treeview(item_frame, columns=columns, show="tree headings",
                                    selectmode="browse", style="MediaBrowser.Treeview")
        browser_tree.heading("#0", text="Name")
        browser_tree.heading("kind", text="Type")
        browser_tree.heading("size", text="Size")
        browser_tree.column("#0", minwidth=220, width=360, stretch=True)
        browser_tree.column("kind", width=90, stretch=False)
        browser_tree.column("size", width=90, stretch=False, anchor="e")
        tree_scroll = ttk.Scrollbar(item_frame, orient="vertical", command=browser_tree.yview)
        browser_tree.configure(yscrollcommand=tree_scroll.set)
        browser_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        def refresh_bookmarks():
            """Redraw bookmark names from the saved directory list."""
            bookmark_list.delete(0, "end")
            for folder in state["bookmarks"]:
                name = os.path.basename(folder.rstrip(os.sep)) or folder
                parent = os.path.dirname(folder.rstrip(os.sep))
                bookmark_list.insert("end", name + " — " + parent if parent else name)

        def refresh_items():
            """List subfolders and supported audio files in current folder."""
            browser_tree.delete(*browser_tree.get_children())
            items.clear()
            folder = _resolve_media_path(path_var.get())
            try:
                entries = list(os.scandir(folder))
            except OSError as exc:
                messagebox.showerror("Folder unavailable", text_type(exc), parent=dialog)
                return
            directories = []
            audio_files = []
            for entry in entries:
                try:
                    if entry.is_dir():
                        directories.append(entry)
                    elif entry.is_file() and os.path.splitext(entry.name)[1].lower() in AUDIO_EXTS:
                        audio_files.append(entry)
                except OSError:
                    continue
            for entry in sorted(directories, key=lambda value: value.name.lower()):
                item_id = "item{0}".format(len(items))
                items[item_id] = entry.path
                browser_tree.insert("", "end", iid=item_id, text=entry.name,
                                    values=("Folder", ""))
            for entry in sorted(audio_files, key=lambda value: value.name.lower()):
                item_id = "item{0}".format(len(items))
                items[item_id] = entry.path
                try:
                    size = os.path.getsize(entry.path)
                    size_text = "{0:.1f} MB".format(size / 1048576.0)
                except OSError:
                    size_text = ""
                browser_tree.insert("", "end", iid=item_id, text=entry.name,
                                    values=(os.path.splitext(entry.name)[1][1:].upper(), size_text))

        def navigate(folder):
            """Open a directory and persist it as the most recently browsed folder."""
            target = os.path.abspath(_resolve_media_path(folder))
            if not os.path.isdir(target):
                messagebox.showerror("Folder unavailable", "Choose an existing folder.", parent=dialog)
                return
            path_var.set(target)
            state["last_folder"] = target
            save_media_browser_state(state)
            refresh_items()

        def use_folder():
            """Select the current folder and begin media analysis."""
            folder = _resolve_media_path(path_var.get())
            if not os.path.isdir(folder):
                messagebox.showerror("Folder unavailable", "Choose an existing folder.", parent=dialog)
                return
            state["last_folder"] = os.path.abspath(folder)
            save_media_browser_state(state)
            self._path_var.set(state["last_folder"])
            dialog.destroy()
            LOG.info("Media folder selected: path=%s", state["last_folder"])
            self._analyze()

        def use_audio_file():
            """Select the highlighted audio file and begin media analysis."""
            selected = browser_tree.selection()
            selected_path = items.get(selected[0]) if selected else ""
            if not selected_path or not os.path.isfile(selected_path):
                messagebox.showinfo("Select audio file", "Select an audio file from the list.", parent=dialog)
                return
            state["last_folder"] = os.path.dirname(selected_path)
            save_media_browser_state(state)
            self._path_var.set(selected_path)
            dialog.destroy()
            LOG.info("Media file selected: path=%s", selected_path)
            self._analyze()

        def open_selected(event=None):
            """Navigate into a selected folder or choose a selected audio file."""
            selected = browser_tree.selection()
            selected_path = items.get(selected[0]) if selected else ""
            if not selected_path:
                return
            if os.path.isdir(selected_path):
                navigate(selected_path)
            else:
                use_audio_file()

        def add_bookmark():
            """Add current folder to the persistent bookmark list."""
            folder = os.path.abspath(_resolve_media_path(path_var.get()))
            if os.path.isdir(folder) and folder not in state["bookmarks"]:
                state["bookmarks"].append(folder)
                state["bookmarks"].sort(key=lambda value: value.lower())
                save_media_browser_state(state)
                refresh_bookmarks()

        def remove_bookmark():
            """Remove the selected directory from saved bookmarks."""
            selected = bookmark_list.curselection()
            if selected:
                del state["bookmarks"][selected[0]]
                save_media_browser_state(state)
                refresh_bookmarks()

        def open_bookmark(event=None):
            """Navigate to the selected bookmarked folder."""
            selected = bookmark_list.curselection()
            if selected:
                navigate(state["bookmarks"][selected[0]])

        tk.Button(path_row, text="Go", command=lambda: navigate(path_var.get()),
                  **browser_button_style).pack(side="left", padx=2)
        tk.Button(path_row, text="Up", command=lambda: navigate(os.path.dirname(path_var.get())),
                  **browser_button_style).pack(side="left", padx=2)
        bookmark_buttons = tk.Frame(bookmark_frame, bg=DARK)
        bookmark_buttons.pack(fill="x", pady=(5, 0))
        tk.Button(bookmark_buttons, text="Add", command=add_bookmark,
                  **browser_button_style).pack(side="left", fill="x", expand=True, padx=(0, 2))
        tk.Button(bookmark_buttons, text="Remove", command=remove_bookmark,
                  **browser_button_style).pack(side="left", fill="x", expand=True, padx=(2, 0))
        browser_tree.bind("<Double-1>", open_selected)
        bookmark_list.bind("<Double-1>", open_bookmark)
        path_entry.bind("<Return>", lambda event: navigate(path_var.get()))
        refresh_bookmarks()
        refresh_items()

        controls = tk.Frame(dialog, bg=DARK)
        controls.pack(fill="x", padx=10, pady=(5, 10))
        tk.Button(controls, text="Select Current Folder", command=use_folder,
                  **browser_button_style).pack(side="left")
        tk.Button(controls, text="Use Selected Audio File", command=use_audio_file,
                  **browser_button_style).pack(side="left", padx=6)
        tk.Button(controls, text="Cancel", command=dialog.destroy,
                  **browser_button_style).pack(side="right")
        dialog.wait_window()

    def _analyze(self):
        """Analyze the path in the file field.

        For ``.nzb`` paths, imports the usenet search code (and password if
        present) into Search String instead of treating the file as audio.
        Audio analysis clears Search String and checks for an NZB named after the folder.
        """
        path = _resolve_media_path(self._path_var.get())
        LOG.info("Media analysis requested: path=%s", path)
        if not path:
            messagebox.showwarning("No file", "Browse to a file or folder first.")
            return
        self._analysis_request += 1
        is_folder = os.path.isdir(path)
        if not is_folder and path.lower().endswith(".nzb"):
            self._load_nzb_path(path)
            return
        self._filename.delete(0, "end")
        self._status("Analyzing file ...")
        threading.Thread(target=self._t_analyze, args=(path, self._analysis_request),
                         daemon=True).start()

    def _t_analyze(self, path, request):
        """Read audio details and the matching NZB before updating the GUI.

        Args:
            path: Selected audio file or directory.
            request: Sequence number of this analysis request.
        """
        fi = get_file_info(path)
        folder = os.path.abspath(path)
        if not os.path.isdir(path):
            folder = os.path.dirname(folder)
        nzb_path = os.path.join(MATCHING_NZB_DIR, os.path.basename(folder) + ".nzb")
        parsed = {}
        status = "No matching NZB found."
        try:
            with open(nzb_path, "rb") as source:
                parsed = parse_nzb_text(source.read().decode("utf-8", "replace"))
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            LOG.info("Could not read matching NZB: %s", nzb_path, exc_info=True)
            status = "Matching NZB could not be read."
        else:
            status = ("Loaded matching NZB: " + os.path.basename(nzb_path)
                      if parsed.get("search_code") or parsed.get("password")
                      else "Matching NZB has no usable search code or password.")
        self.after(0, self._on_analysis_result, path, request, fi, parsed, status)

    def _on_analysis_result(self, path, request, fi, parsed, status):
        """Apply audio details and NZB fields only for the current media selection.

        Args:
            path: Source path that started analysis.
            request: Sequence number of the completed analysis request.
            fi: Audio analysis details.
            parsed: Fields from the optional matching NZB.
            status: Outcome of the NZB lookup.
        """
        if request != self._analysis_request or path != _resolve_media_path(self._path_var.get()):
            return
        self._fi = fi
        self._on_analyzed(fi)
        for key, entry in (("search_code", self._filename), ("password", self._password)):
            value = parsed.get(key)
            if value:
                entry.delete(0, "end")
                entry.insert(0, value)
        self._status("File analyzed. " + status)

    def _on_analyzed(self, fi):
        """Apply audio analysis results to editable File Info and search fields.

        Writes Format / Files / Size / Encoded At into the form so Generate
        BBCode uses the same values the user sees (and can edit). Folder name
        guesses populate title, author, and series fields. Skips the nonsensical
        ``nzb`` format when the path was not real audio.

        Args:
            fi: Audio details and optional name-derived metadata guesses.

        Returns:
            None.
        """
        fmt = text_type(fi.get("format") or "").strip()
        # Do not push container/nzb extensions into Media Format.
        if fmt.lower() in ("nzb", "xml", "txt", "nfo", "par2", ""):
            fmt = ""
        else:
            fmt = fmt.upper() if len(fmt) <= 5 else fmt
        tot_f = fi.get("total_files") or ""
        if tot_f in (0, "0"):
            tot_f = ""
        else:
            tot_f = text_type(tot_f)
        tot_s = text_type(fi.get("total_size_mb") or "").strip()
        if tot_s in ("0 MB", "0 mb", "0"):
            tot_s = ""
        encoded = text_type(fi.get("encoded_at") or "").strip()

        self._analysis_fields = set()
        for key, val in (("media_format", fmt),
                         ("total_files", tot_f),
                         ("total_size", tot_s),
                         ("encoded_at", encoded)):
            e = self._flds.get(key) if hasattr(self, "_flds") else None
            if e is not None:
                e.delete(0, "end")
                if val:
                    e.insert(0, val)
                    self._analysis_fields.add(key)

        # Keep measured duration as the value that survives metadata lookup.
        dur = text_type(fi.get("duration_str") or "").strip()
        duration_field = self._flds.get("duration") if hasattr(self, "_flds") else None
        if duration_field is not None:
            duration_field.delete(0, "end")
            if dur:
                duration_field.insert(0, dur)
                self._analysis_fields.add("duration")

        if fi.get("title_guess"):
            self._st.delete(0, "end")
            self._st.insert(0, fi["title_guess"])
        if fi.get("author_guess"):
            self._sa.delete(0, "end")
            self._sa.insert(0, fi["author_guess"])
        for key in ("title", "author", "series", "book_number"):
            guess = text_type(fi.get(key + "_guess") or "").strip()
            field = self._flds.get(key) if hasattr(self, "_flds") else None
            if field is not None:
                field.delete(0, "end")
                field.insert(0, guess)
                if guess:
                    self._analysis_fields.add(key)
        self._status("File analyzed. Edit File Info if needed, then Search.")

    # ── search actions ─────────────────────────────────────────────────────
    def _swap_search_fields(self):
        """Exchange the Title and Author search inputs, including empty values."""
        title = self._st.get()
        author = self._sa.get()
        self._st.delete(0, "end")
        self._sa.delete(0, "end")
        self._st.insert(0, author)
        self._sa.insert(0, title)

    def _start_browser_import(self):
        """Start the metadata listener once and schedule polling on the Tk thread."""
        if self._browser_import_server is not None:
            return True
        try:
            server = ThreadingHTTPServer(("127.0.0.1", BROWSER_IMPORT_PORT), BrowserImportHandler)
        except OSError as error:
            messagebox.showerror("Browser import unavailable", str(error), parent=self)
            return False
        server.import_code = token_urlsafe(24).encode("ascii")
        server.import_queue = self._browser_import_queue
        self._browser_import_server = server
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1},
                         daemon=True).start()
        self.after(200, self._poll_browser_import)
        return True

    def _copy_browser_import_code(self):
        """Copy the temporary code used to pair Tampermonkey with this app session."""
        if self._start_browser_import():
            self.clipboard_clear()
            self.clipboard_append(self._browser_import_server.import_code.decode("ascii"))
            self._status("Import code copied. Paste it into Send to abook when prompted.")

    def _open_browser_search(self, source):
        """Open the chosen book catalogue with the current title and author."""
        import webbrowser

        query = " ".join(filter(None, (self._st.get().strip(), self._sa.get().strip())))
        if not query:
            messagebox.showinfo("Browser search", "Enter a title or author first.", parent=self)
            return
        if not self._start_browser_import():
            return
        base = ("https://books.google.com/books" if source == "Google Books"
                else "https://www.goodreads.com/search")
        webbrowser.open(base + "?" + urlencode({"q": query}))
        self._status("Select an edition in your browser, then click Send to abook.")

    def _poll_browser_import(self):
        """Review the next queued metadata import on the UI thread."""
        try:
            source, url, meta = self._browser_import_queue.get_nowait()
        except queue_mod.Empty:
            pass
        else:
            if source == "Google Books" and not any(
                    meta.get(key) for key in ("author", "publisher", "description")):
                self._status("Looking up the Google Books edition details ...")
                threading.Thread(target=self._t_complete_browser_import,
                                 args=(source, url, meta), daemon=True).start()
            else:
                self._finish_browser_import(source, url, meta)
            return
        if self._browser_import_server is not None:
            self.after(200, self._poll_browser_import)

    def _t_complete_browser_import(self, source, url, meta):
        """Supplement a title-only import off the UI thread, then open its review."""
        try:
            details = fetch_google_edition_metadata(url)
        except Exception:
            LOG.exception("Google Books edition fallback failed")
        else:
            for key, value in details.items():
                if value and not meta.get(key):
                    meta[key] = value
        self.after(0, self._finish_browser_import, source, url, meta)

    def _finish_browser_import(self, source, url, meta):
        """Show the review and resume queue polling when it closes."""
        self._review_browser_import(source, url, meta)
        if self._browser_import_server is not None:
            self.after(200, self._poll_browser_import)

    def _review_browser_import(self, source, url, meta):
        """Preview incoming book fields and apply only those the user accepts."""
        labels = {"title": "Title", "author": "Author", "publisher": "Publisher",
                  "cover_url": "Cover", "description": "Description"}
        preview = tk.Toplevel(self)
        preview.title("Review browser import")
        preview.transient(self)
        preview.geometry("660x460")
        tk.Label(preview, text=source, anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        body = tk.Frame(preview)
        body.pack(fill="both", expand=True, padx=12)
        contents = tk.Text(body, wrap="word", padx=8, pady=8)
        scroll = tk.Scrollbar(body, command=contents.yview)
        contents.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        contents.pack(side="left", fill="both", expand=True)
        contents.insert("1.0", url + "\n\n" + "\n\n".join(
            labels[key] + "\n" + meta[key] for key in labels if key in meta))
        contents.configure(state="disabled")

        def apply_import():
            """Apply the previewed fields without editing the audio or archive fields."""
            self._selection_id += 1
            for key, value in meta.items():
                if key == "description":
                    self._desc.delete("1.0", "end")
                    self._desc.insert("1.0", value)
                else:
                    entry = self._flds[key]
                    entry.delete(0, "end")
                    entry.insert(0, value)
                    self._analysis_fields.discard(key)
            cover = meta.get("cover_url")
            if cover:
                # Discard cached bytes and preview belonging to the previous cover.
                self._cover_bytes = b""
                self._cover_source_url = ""
                self._cover_photo = None
                self._cover_lbl.image = None
                self._cover_lbl.configure(text="Loading cover ...", image="")
                self._catbox_lbl.configure(text="")
            self._meta.update(meta)
            self._status("Imported book metadata from " + source + ".")
            preview.destroy()
            if cover:
                threading.Thread(target=self._t_cover, args=(cover,), daemon=True).start()

        controls = tk.Frame(preview)
        controls.pack(side="bottom", before=body, fill="x", padx=12, pady=10)
        tk.Button(controls, text="Cancel", command=preview.destroy).pack(side="right", padx=4)
        tk.Button(controls, text="Apply metadata", command=apply_import).pack(side="right")
        preview.grab_set()
        self.wait_window(preview)

    def _open_upload_queue(self):
        """Open the separate upload picker and durable job review window."""
        if self._upload_window is not None and self._upload_window.winfo_exists():
            self._upload_window.deiconify()
            self._upload_window.lift()
            return
        if self._upload_jobs is None:
            try:
                self._upload_jobs = [job for job in read_upload_json(UPLOAD_QUEUE_FILE, [])
                                     if job["status"] != "posted"]
                active = {"uploading", "validating NZB"}
                preparation = {"archiving", "verifying archive", "creating parity"}
                for job in self._upload_jobs:
                    if job["status"] in active | preparation:
                        job["status"] = ("needs verification" if job["status"] in active else "failed")
                        job["error"] = "abook closed before this job finished."
                    elif (job["status"] == "needs verification"
                          and nyuu_startup_failed(job.get("error", ""))):
                        job["status"] = "failed"
                save_upload_json(UPLOAD_QUEUE_FILE, self._upload_jobs)
            except (OSError, ValueError, TypeError, KeyError) as error:
                self._upload_jobs = None
                messagebox.showerror("Upload & Post", str(error), parent=self)
                return
        window = tk.Toplevel(self)
        self._upload_window = window
        window.title("Upload & Post")
        window.geometry("840x650")
        window.protocol("WM_DELETE_WINDOW", window.withdraw)
        toolbar = tk.Frame(window)
        toolbar.pack(fill="x", padx=10, pady=8)
        for label, command in (
            ("Single Book…", lambda: self._pick_upload_folders(False)),
            ("Master Folder…", lambda: self._pick_upload_folders(True)),
            ("Settings", self._open_upload_settings),
            ("Start Uploads", self._start_upload_batch),
        ):
            tk.Button(toolbar, text=label, command=command).pack(side="left", padx=3)
        self._upload_obfuscate = tk.BooleanVar(master=window, value=True)
        self._upload_use_password = tk.BooleanVar(master=window, value=True)
        self._upload_option_controls = []
        for label, selected in (("Obfuscate", self._upload_obfuscate),
                                ("Password", self._upload_use_password)):
            checkbox = tk.Checkbutton(toolbar, text=label, variable=selected, selectcolor=GREEN)
            checkbox.configure(command=lambda box=checkbox, state=selected:
                               box.configure(selectcolor=GREEN if state.get() else WHITE))
            checkbox.pack(side="left", padx=3)
            self._upload_option_controls.append(checkbox)
        self._upload_list = ttk.Treeview(window, columns=("status",), show="tree headings", height=6)
        self._upload_list.heading("#0", text="Book folder")
        self._upload_list.heading("status", text="Status")
        self._upload_list.column("status", width=155, stretch=False)
        self._upload_list.pack(fill="both", expand=True, padx=10, pady=4)
        activity = ttk.LabelFrame(window, text="Live upload activity")
        activity.pack(fill="both", expand=True, padx=10, pady=4)
        self._upload_activity = tk.Text(activity, height=13, wrap="word", state="disabled")
        scroll = ttk.Scrollbar(activity, command=self._upload_activity.yview)
        self._upload_activity.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self._upload_activity.pack(side="left", fill="both", expand=True)
        actions = tk.Frame(window)
        actions.pack(fill="x", padx=10, pady=8)
        for label, command in (
            ("Review Next", self._review_next_upload),
            ("Mark Posted & Next", self._mark_upload_posted),
            ("View Details", self._show_upload_details),
            ("Retry Failed", self._retry_failed_upload),
            ("Remove Job", self._remove_upload_job),
        ):
            tk.Button(actions, text=label, command=command).pack(side="left", padx=3)
        self._refresh_upload_queue()

    def _current_upload_settings(self):
        """Merge the editable upload config with defaults for missing options."""
        settings = dict(UPLOAD_DEFAULTS, **read_upload_json(UPLOAD_SETTINGS_FILE, {}))
        # Older configs saved the shared release ID as every file's quoted name.
        if settings["subject"] == LEGACY_UPLOAD_SUBJECT:
            settings["subject"] = UPLOAD_DEFAULTS["subject"]
        if not IS_WINDOWS and settings["nyuu"] == "nyuu":
            private_bin = os.path.join(_linux_app_dir(), "nyuu", "bin")
            settings["nyuu"] = shutil.which("nyuu", path=private_bin) or shutil.which("nyuu") or "nyuu"
        if IS_WINDOWS:
            # A tool installed after initial setup may now have a private absolute path.
            for key in ("rar", "parity_tool", "nyuu"):
                default = UPLOAD_DEFAULTS[key]
                configured = settings[key]
                if isinstance(configured, str) and configured.casefold() == os.path.basename(default).casefold():
                    settings[key] = default
        return settings

    def _upload_setup_error(self, settings, require_password=False):
        """Return the first missing or invalid setting needed for an upload."""
        if settings["board"] not in self._board_combo["values"] or not settings["board"]:
            return "Choose a default forum board."
        if not re.fullmatch(r"[^\s,]+", settings["group"]):
            return "Enter a single destination newsgroup."
        password = settings["password"]
        if require_password and (not password or password != password.strip() or
                                 any(ord(c) < 32 or c in "[]" or ord(c) == 127 for c in password)):
            return "Enter an archive password without brackets, control characters, or surrounding spaces."
        if require_password and IS_WINDOWS and '"' in password:
            return "Choose an archive password without double quotes on Windows."
        try:
            with open(os.path.expanduser(settings["nyuu_config"]), encoding="utf-8") as config:
                nyuu = json.load(config)
        except (OSError, ValueError, TypeError):
            return "Set up your Usenet server or browse to an existing Nyuu config."
        if not isinstance(nyuu, dict) or not str(nyuu.get("host") or "").strip():
            return "Set the Usenet server host in the Nyuu configuration file."
        return ""

    def _require_upload_setup(self, settings, require_password=False):
        """Prompt for missing upload settings and return the saved values or None."""
        error = self._upload_setup_error(settings, require_password)
        if not error:
            return settings
        return self._open_upload_settings(setup_error=error, require_password=require_password)

    def _create_nyuu_config(self, parent):
        """Collect Usenet connection details and return the saved private config path."""
        dialog = tk.Toplevel(parent)
        dialog.title("Set Up Usenet Server")
        dialog.transient(parent)
        entries = {}
        for row, label in enumerate(("Server hostname", "Port", "Username", "Password")):
            tk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=5)
            entry = tk.Entry(dialog, width=40, show="*" if label == "Password" else "")
            entry.grid(row=row, column=1, sticky="ew", padx=10, pady=5)
            entries[label] = entry
        entries["Port"].insert(0, "563")
        tls = tk.BooleanVar(master=dialog, value=True)
        tls_checkbox = tk.Checkbutton(dialog, text="Use TLS", variable=tls, selectcolor=GREEN)
        tls_checkbox.configure(command=lambda: tls_checkbox.configure(selectcolor=GREEN if tls.get() else WHITE))
        tls_checkbox.grid(row=4, column=1, sticky="w", padx=10)
        tk.Label(dialog, text="Use the posting server details supplied by your Usenet provider.",
                 wraplength=380, justify="left").grid(row=5, column=0, columnspan=2, padx=10, pady=5)
        saved_path = None

        def save_server():
            """Validate connection fields and write the Nyuu JSON privately."""
            nonlocal saved_path
            host = entries["Server hostname"].get().strip()
            port = entries["Port"].get().strip()
            user = entries["Username"].get().strip()
            password = entries["Password"].get()
            if (not re.fullmatch(r"[^:/\s]+", host) or not re.fullmatch(r"[0-9]{1,5}", port)
                    or not 1 <= int(port) <= 65535):
                messagebox.showerror("Usenet Server", "Enter a server hostname and a port from 1 to 65535.",
                                     parent=dialog)
                return
            if bool(user) != bool(password):
                messagebox.showerror("Usenet Server", "Enter both username and password for an authenticated server.",
                                     parent=dialog)
                return
            config = {"host": host, "port": int(port), "ssl": tls.get()}
            if user:
                config.update(user=user, password=password)
            if os.path.lexists(MANAGED_NYUU_CONFIG) and not messagebox.askyesno(
                    "Replace saved Usenet settings?", "Replace the Usenet configuration created by abook?",
                    parent=dialog):
                return
            try:
                save_upload_json(MANAGED_NYUU_CONFIG, config)
            except OSError as error:
                messagebox.showerror("Usenet Server", str(error), parent=dialog)
                return
            saved_path = MANAGED_NYUU_CONFIG
            dialog.destroy()

        tk.Button(dialog, text="Cancel", command=dialog.destroy).grid(row=6, column=0, pady=10)
        tk.Button(dialog, text="Save Server", command=save_server).grid(row=6, column=1, pady=10)
        dialog.grab_set()
        entries["Server hostname"].focus_set()
        self.wait_window(dialog)
        parent.grab_set()
        return saved_path

    def _open_upload_settings(self, setup_error="", require_password=False, parent=None):
        """Show upload settings, waiting for valid input when setup is required."""
        parent = self._upload_window if parent is None else parent
        saved = None
        try:
            settings = self._current_upload_settings()
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Upload Settings", str(error), parent=parent)
            return
        dialog = tk.Toplevel(parent)
        dialog.title("Upload Setup" if setup_error else "Upload Settings")
        dialog.transient(parent)
        board_values = list(self._board_combo["values"])
        footer_values = list(self._footer_combo["values"])
        board = ttk.Combobox(dialog, state="readonly", values=board_values, width=45)
        footer = ttk.Combobox(dialog, state="readonly", values=footer_values, width=45)
        selected_board = settings["board"] or self._board_combo.get()
        board.set(selected_board if selected_board in board_values else self._board_combo.get())
        footer.set(settings["footer"] if settings["footer"] in footer_values else "(none)")
        password = tk.Entry(dialog, width=45)
        password.insert(0, settings["password"])
        nyuu_path = tk.Entry(dialog, width=45)
        configured_path = settings["nyuu_config"]
        if not os.path.isfile(os.path.expanduser(configured_path)) and os.path.isfile(MANAGED_NYUU_CONFIG):
            configured_path = MANAGED_NYUU_CONFIG
        nyuu_path.insert(0, configured_path)
        group = tk.Entry(dialog, width=45)
        group.insert(0, settings["group"])
        for row, (label, widget) in enumerate((("Default board", board),
                                               ("Archive password", password),
                                               ("Default footer", footer),
                                               ("Newsgroup", group),
                                               ("Nyuu config", nyuu_path))):
            tk.Label(dialog, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=5)
            widget.grid(row=row, column=1, sticky="ew", padx=10, pady=5)
        def browse_nyuu():
            """Choose the JSON file holding the user's Usenet connection settings."""
            path = filedialog.askopenfilename(parent=dialog, filetypes=[("JSON files", "*.json")])
            if path:
                nyuu_path.delete(0, "end")
                nyuu_path.insert(0, path)

        tk.Button(dialog, text="Browse…", command=browse_nyuu).grid(row=4, column=2, padx=10)
        def configure_server():
            """Create a Nyuu config and select it in Upload Setup."""
            path = self._create_nyuu_config(dialog)
            if path:
                nyuu_path.delete(0, "end")
                nyuu_path.insert(0, path)

        tk.Button(dialog, text="Set Up Usenet Server…", command=configure_server).grid(
            row=5, column=1, sticky="w", padx=10)
        if setup_error:
            tk.Label(dialog, text=setup_error, wraplength=450, justify="left").grid(
                row=6, column=0, columnspan=3, sticky="w", padx=10, pady=5)
        tk.Button(dialog, text="Edit pipeline config…",
                  command=lambda: self._open_config_file(UPLOAD_SETTINGS_FILE)).grid(
                      row=7, column=0, padx=10, pady=10)

        def save():
            """Save the selected defaults to the private settings file."""
            nonlocal saved
            updated = dict(settings, board=board.get(), password=password.get(), footer=footer.get(),
                           group=group.get().strip(),
                           nyuu_config=os.path.abspath(os.path.expanduser(nyuu_path.get().strip())))
            if setup_error:
                error = self._upload_setup_error(updated, require_password)
                if error:
                    messagebox.showerror("Upload Setup", error, parent=dialog)
                    return
            try:
                # Reload advanced settings in case the external editor changed them.
                current = self._current_upload_settings()
                for key in ("board", "password", "footer", "group", "nyuu_config"):
                    current[key] = updated[key]
                save_upload_json(UPLOAD_SETTINGS_FILE, current)
            except (OSError, ValueError, TypeError) as error:
                messagebox.showerror("Upload Settings", str(error), parent=dialog)
                return
            saved = current
            dialog.destroy()

        try:
            if not os.path.exists(UPLOAD_SETTINGS_FILE):
                save_upload_json(UPLOAD_SETTINGS_FILE, settings)
        except OSError as error:
            messagebox.showerror("Upload Settings", str(error), parent=dialog)
        tk.Button(dialog, text="Cancel", command=dialog.destroy).grid(row=7, column=1, pady=10, sticky="e")
        tk.Button(dialog, text="Save", command=save).grid(row=7, column=2, padx=10, pady=10)
        dialog.grab_set()
        if setup_error:
            self.wait_window(dialog)
        return saved

    def _pick_upload_folders(self, master):
        """Remember where the picker browsed and queue the selected book folders."""
        if self._upload_running:
            return
        try:
            settings = self._require_upload_setup(self._current_upload_settings())
            if settings is None:
                return
            options = {"parent": self._upload_window, "mustexist": True}
            last_folder = settings.get("last_browse_folder")
            if isinstance(last_folder, str) and os.path.isdir(last_folder):
                options["initialdir"] = last_folder
            selected = filedialog.askdirectory(**options)
            if not selected:
                return
            settings["last_browse_folder"] = selected if master else os.path.dirname(selected)
            save_upload_json(UPLOAD_SETTINGS_FILE, settings)
            folders = ([entry.path for entry in sorted(os.scandir(selected), key=lambda item: item.name.casefold())
                        if entry.is_dir(follow_symlinks=False)] if master else [selected])
            if not folders:
                messagebox.showinfo("Upload & Post", "The master folder has no book subfolders.",
                                    parent=self._upload_window)
                return
            existing = {job["nzb"] for job in self._upload_jobs if job["status"] != "failed"}
            new_jobs = []
            for folder in folders:
                destination = os.path.abspath(os.path.join(settings["nzb_dir"],
                                                           os.path.basename(folder) + ".nzb"))
                if destination in existing:
                    raise ValueError("A job is already queued for " + destination)
                existing.add(destination)
                release = uuid.uuid4().hex
                new_jobs.append({"folder": folder, "nzb": destination, "release": release,
                                 "status": "queued",
                                 "board": settings["board"] or self._board_combo.get(),
                                 "footer": settings["footer"]})
            save_upload_json(UPLOAD_QUEUE_FILE, self._upload_jobs + new_jobs)
            self._upload_jobs.extend(new_jobs)
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Upload & Post", str(error), parent=self._upload_window)
        self._refresh_upload_queue()

    def _refresh_upload_queue(self):
        """Refresh job rows with postable items first and problems last."""
        if self._upload_window is None or not self._upload_window.winfo_exists():
            return
        view = self._upload_list
        selected = view.selection()
        view.delete(*view.get_children())
        for job in sorted(self._upload_jobs, key=lambda item: item["status"] in ("failed", "needs verification")):
            view.insert("", "end", iid=job["release"], text=os.path.basename(job["folder"]),
                        values=(job["status"],))
        if selected and view.exists(selected[0]):
            view.selection_set(selected[0])

    def _start_upload_batch(self):
        """Start confirmed queued work in a dedicated sequential worker."""
        batch = [job for job in self._upload_jobs if job["status"] == "queued"]
        if self._upload_running:
            return
        if self._upload_review is not None:
            messagebox.showinfo("Upload & Post", "Finish the current post review before starting another batch.",
                                parent=self._upload_window)
            return
        if not batch:
            messagebox.showinfo("Upload & Post", "No queued jobs. Select a failed job and use Retry Failed.",
                                parent=self._upload_window)
            return
        obfuscate = self._upload_obfuscate.get()
        use_password = self._upload_use_password.get()
        try:
            settings = self._require_upload_setup(self._current_upload_settings(), use_password)
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Upload & Post", str(error), parent=self._upload_window)
            return
        if settings is None:
            return
        missing_tools = [settings[name] for name in ("rar", "parity_tool", "nyuu")
                         if not shutil.which(settings[name])]
        if missing_tools:
            messagebox.showerror(
                "Upload tools missing",
                "Cannot find: {}.\n\nInstall the optional upload tools or set their executable paths "
                "in Upload & Post → Settings → Edit pipeline config.".format(", ".join(missing_tools)),
                parent=self._upload_window)
            return
        options = "Obfuscate: {} · Password: {}".format(
            "On" if obfuscate else "Off", "On" if use_password else "Off")
        confirmation = "Upload {} book folder(s) to {}?\n\n{}".format(
            len(batch), settings["group"], options)
        non_audio = [
            os.path.basename(job["folder"]) for job in batch
            if os.path.isdir(job["folder"]) and not any(
                os.path.splitext(name)[1].lower() in AUDIO_EXTS
                for _, _, names in os.walk(job["folder"]) for name in names)
        ]
        if non_audio:
            # Keep the regular destination confirmation in the same dialog as the warning.
            folders = "\n".join(non_audio[:8])
            if len(non_audio) > 8:
                folders += "\n… and {} more".format(len(non_audio) - 8)
            warning = "No supported audio files found in:\n{}\n\n{}".format(folders, confirmation)
            confirmed = messagebox.askokcancel("Upload without audio?", warning,
                                                icon="warning", parent=self._upload_window)
        else:
            confirmed = messagebox.askyesno("Start Uploads", confirmation, parent=self._upload_window)
        if not confirmed:
            return

        prepared = {}
        for job in batch:
            release = job["release"]
            folder = job["folder"]
            # Leave room for archive volume and parity suffixes in each filename.
            title = re.sub(r'[\x00-\x1f\x7f"]', "_", os.path.basename(folder)).strip()
            title = title.encode("utf-8", errors="replace")[:200].decode("utf-8", errors="ignore").rstrip()
            prepared[release] = dict(job, obfuscate=obfuscate,
                                     upload_name=release if obfuscate else title or "Audiobook",
                                     password=settings["password"] if use_password else "")
        jobs = [prepared.get(job["release"], job) for job in self._upload_jobs]
        try:
            save_upload_json(UPLOAD_QUEUE_FILE, jobs)
        except OSError as error:
            messagebox.showerror("Upload & Post", str(error), parent=self._upload_window)
            return

        self._upload_jobs = jobs
        batch = list(prepared.values())
        self._upload_running = True
        for checkbox in self._upload_option_controls:
            checkbox.configure(state="disabled")
        self._upload_output.append("Starting upload batch with {} book(s). {}".format(len(batch), options))
        threading.Thread(target=self._t_upload_batch, args=(batch, settings), daemon=True).start()
        self._drain_upload_activity()

    def _drain_upload_activity(self):
        """Append queued tool lines on the Tk thread and keep recent activity visible."""
        lines = []
        while len(lines) < 1000:
            try:
                lines.append(self._upload_output.popleft())
            except IndexError:
                break
        if lines and self._upload_activity.winfo_exists():
            view = self._upload_activity
            follow = view.yview()[1] >= 0.99
            view.configure(state="normal")
            view.insert("end", "\n".join(lines) + "\n")
            excess = int(view.index("end-1c").split(".")[0]) - 1500
            if excess > 0:
                view.delete("1.0", "{}.0".format(excess + 1))
            if follow:
                view.see("end")
            view.configure(state="disabled")
        if self._upload_running:
            self.after(200, self._drain_upload_activity)

    def _t_upload_batch(self, batch, settings):
        """Persist each upload result and continue after per-book failures."""
        batch_error = ""

        def save_stage(job, stage):
            """Record a stage before its work starts and refresh the queue."""
            job["status"] = stage
            save_upload_json(UPLOAD_QUEUE_FILE, self._upload_jobs)
            self._upload_output.append("{} · {}".format(os.path.basename(job["folder"]), stage))
            self.after(0, self._refresh_upload_queue)

        try:
            for job in batch:
                try:
                    process_upload_job(job, settings, lambda stage: save_stage(job, stage),
                                       output=self._upload_output.append)
                except Exception as error:
                    job["error"] = str(error)
                    uncertain = (job["status"] in ("uploading", "validating NZB")
                                 and not nyuu_startup_failed(job["error"]))
                    save_stage(job, "needs verification" if uncertain else "failed")
                    self._upload_output.extend(job["error"].splitlines())
                else:
                    save_stage(job, "ready to post")
                    shutil.rmtree(job["stage_dir"], ignore_errors=True)
        except OSError as error:
            batch_error = "Could not save the upload queue: " + str(error)
        finally:
            self.after(0, self._finish_upload_batch, batch, batch_error)

    def _finish_upload_batch(self, batch, error):
        """Open post review when ready or report why no item can be posted."""
        self._upload_running = False
        for checkbox in self._upload_option_controls:
            checkbox.configure(state="normal")
        self._upload_output.append(error or "Upload batch finished.")
        self._drain_upload_activity()
        self._refresh_upload_queue()
        if error:
            messagebox.showerror("Upload queue stopped", error, parent=self)
        elif not any(job["status"] == "ready to post" for job in batch):
            details = "\n\n".join(self._upload_job_details(job) for job in batch)
            messagebox.showerror("No successful uploads", details, parent=self)
        else:
            self._review_next_upload()

    def _upload_job_details(self, job):
        """Format job status and diagnostics for the upload queue."""
        return "{}\n{}\nNZB: {}\n{}{}".format(
            job["folder"], job["status"], job["nzb"],
            job.get("error", ""), "\nStaging: " + job["stage_dir"]
            if job.get("stage_dir") and job["status"] != "ready to post" and job["status"] != "posted" else "")

    def _show_upload_details(self):
        """Display the highlighted job's status and diagnostic information."""
        job = self._selected_upload_job()
        if job:
            messagebox.showinfo("Upload Details", self._upload_job_details(job), parent=self._upload_window)

    def _selected_upload_job(self):
        """Return the job highlighted in the upload window."""
        selected = self._upload_list.selection()
        if selected:
            return next((item for item in self._upload_jobs if item["release"] == selected[0]), None)
        return None

    def _retry_failed_upload(self):
        """Return a definite failure to the queue after checking for conflicts."""
        if self._upload_running:
            return
        job = self._selected_upload_job()
        if not job or job["status"] != "failed":
            messagebox.showinfo("Retry Failed", "Select a job marked failed.", parent=self._upload_window)
            return
        if os.path.lexists(job["nzb"]) or any(
                other is not job and other["nzb"] == job["nzb"] and other["status"] != "failed"
                for other in self._upload_jobs):
            messagebox.showerror("Retry Failed", "The NZB destination is occupied by a file or another job.",
                                 parent=self._upload_window)
            return
        previous_error = job.pop("error", "")
        job["status"] = "queued"
        try:
            save_upload_json(UPLOAD_QUEUE_FILE, self._upload_jobs)
        except OSError as error:
            job["status"] = "failed"
            job["error"] = previous_error
            messagebox.showerror("Retry Failed", str(error), parent=self._upload_window)
        self._refresh_upload_queue()

    def _remove_upload_job(self):
        """Remove the selected job from the saved queue while keeping its files."""
        if self._upload_running:
            messagebox.showinfo("Remove Job", "Wait for the upload batch to finish.",
                                parent=self._upload_window)
            return
        job = self._selected_upload_job()
        if job is None:
            messagebox.showinfo("Remove Job", "Select a job to remove.", parent=self._upload_window)
            return
        jobs = [item for item in self._upload_jobs if item is not job]
        try:
            save_upload_json(UPLOAD_QUEUE_FILE, jobs)
        except OSError as error:
            messagebox.showerror("Remove Job", str(error), parent=self._upload_window)
            return
        self._upload_jobs = jobs
        # Clear the current review so it cannot block future batches or reopen this job.
        if self._upload_review is job:
            self._upload_review = None
        self._refresh_upload_queue()

    def _review_next_upload(self):
        """Prepare the first successful unposted job, then surface failed uploads."""
        if self._upload_running:
            return
        job = self._upload_review or next(
            (item for item in self._upload_jobs if item["status"] == "ready to post"), None)
        if self._upload_review is not None and _resolve_media_path(self._path_var.get()) == job["folder"]:
            if self._upload_window and self._upload_window.winfo_exists():
                self._upload_window.withdraw()
            return
        if job is None:
            failures = [self._upload_job_details(item) for item in self._upload_jobs
                        if item["status"] in ("failed", "needs verification")]
            if failures:
                messagebox.showwarning("Uploads needing attention", "\n\n".join(failures), parent=self)
            return
        self._upload_review = job
        if self._upload_window and self._upload_window.winfo_exists():
            self._upload_window.withdraw()
        self._selection_id += 1
        self._analysis_request += 1
        self._path_var.set(job["folder"])
        self._meta = {}
        self._analysis_fields = set()
        for entry in self._flds.values():
            entry.delete(0, "end")
        for entry in (self._st, self._sa, self._filename, self._password):
            entry.delete(0, "end")
        self._desc.delete("1.0", "end")
        self._out.delete("1.0", "end")
        self._cover_bytes = b""
        self._cover_source_url = ""
        self._cover_lbl.configure(image="", text="(no image)")
        self._catbox_lbl.configure(text="")
        self._filename.insert(0, job.get("upload_name", job["release"]))
        self._password.insert(0, job["password"])
        for combo, value in ((self._board_combo, job["board"]), (self._footer_combo, job["footer"])):
            options = list(combo["values"])
            if value in options:
                combo.current(options.index(value))
        # A board can disappear after refreshing the key; require a fresh destination choice.
        if job["board"] and job["board"] not in self._board_combo["values"]:
            self._board_combo.set("")
        self._fi = get_file_info(job["folder"])
        self._on_analyzed(self._fi)
        self._status("Review upload for posting. Use Mark Posted & Next after a browser post.")

    def _mark_upload_posted(self):
        """Advance after the user confirms the current browser post succeeded."""
        job = self._upload_review
        if job is None or _resolve_media_path(self._path_var.get()) != job["folder"]:
            messagebox.showinfo("Upload & Post", "Select the current queued book before marking it posted.",
                                parent=self)
            return
        if messagebox.askyesno("Mark Posted", "Confirm the forum accepted this book's post?", parent=self):
            self._complete_upload_post(job)

    def _complete_upload_post(self, job):
        """Remove the confirmed job from the saved queue and load the next book."""
        jobs = [item for item in self._upload_jobs if item is not job]
        try:
            save_upload_json(UPLOAD_QUEUE_FILE, jobs)
        except OSError as error:
            messagebox.showerror("Could not save posting progress", str(error), parent=self)
            return
        self._upload_jobs = jobs
        self._upload_review = None
        self._refresh_upload_queue()
        self._review_next_upload()

    def _upload_post_fields_valid(self):
        """Check that a queued post uses its uploaded archive's credentials."""
        job = self._upload_review
        if job is None or _resolve_media_path(self._path_var.get()) != job["folder"]:
            return True
        if (self._filename.get().strip() == job.get("upload_name", job["release"])
                and self._password.get().strip() == job["password"]):
            return True
        messagebox.showerror("Upload & Post",
                             "Restore the queued book's Search String and Password before posting.",
                             parent=self)
        return False


    def _close_app(self):
        """Stop the optional metadata listener before closing the Tk window."""
        if self._upload_running:
            messagebox.showinfo("Upload & Post", "Wait for the upload batch to finish before closing.", parent=self)
            return
        server = self._browser_import_server
        self._browser_import_server = None
        if server is not None:
            server.shutdown()
            server.server_close()
        self.destroy()

    def _search(self):
        t = self._st.get().strip()
        a = self._sa.get().strip()
        if not t:
            messagebox.showwarning("Search", "Enter a title.")
            return
        LOG.info("Search requested: title_chars=%s author_chars=%s", len(t), len(a))
        self._lb.delete(0, "end")
        self._status("Searching ...")
        threading.Thread(target=self._t_search, args=(t, a), daemon=True).start()

    def _t_search(self, t, a):
        LOG.debug("Search worker started: title_chars=%s author_chars=%s", len(t), len(a))
        def cb(msg): self.after(0, self._status, msg)
        results, src, err = search_all(t, a, cb=cb)
        LOG.info("Search worker finished: source=%s results=%s error=%s", src, len(results), err or "none")
        self._results = results
        self._source  = src
        self.after(0, self._on_search, results, src, err)

    def _on_search(self, results, src, err):
        """Display search results with their source labels or report the search error.

        Args:
            results: Selectable metadata result rows.
            src: Provider identifier or combined-source status.
            err: Error message when the search produced no rows.
        """
        self._lb.delete(0, "end")
        if not results:
            self._status("No results. " + err)
            return
        src_tag_map = {
            "audible_api":  "[Audible]",
            "audible_html": "[Audible]",
            "audible":      "[Audible]",
            "openlibrary":  "[Open Library]",
            "googlebooks":  "[Google Books]",
            "bookcave":     "[Book Cave]",
            "bigfinish":    "[Big Finish]",
            "tardis_wiki":  "[TARDIS Wiki]",
            "tardis_fandom":"[TARDIS Fandom]",
        }
        src_name_map = {
            "audible_api":  "Audible API",
            "audible_html": "Audible",
            "audible":      "Audible",
            "openlibrary":  "Open Library",
            "googlebooks":  "Google Books",
            "bookcave":     "Book Cave",
            "bigfinish":    "Big Finish",
            "tardis_wiki":  "TARDIS Wiki",
            "tardis_fandom":"TARDIS Fandom",
            "multiple":     "multiple sources",
        }
        nm = src_name_map.get(src, src)
        for r in results:
            tag = src_tag_map.get(r.get("_source", src), "[?]")
            lbl = "{0}  {1}".format(tag, r.get("title", "?"))
            if r.get("author"): lbl += "  —  " + r["author"]
            yr = r.get("year", "")
            if yr: lbl += "  [{0}]".format(yr)
            self._lb.insert("end", lbl)
        self._status("Found {0} result(s) via {1}. Double-click to load.".format(
            len(results), nm))

    def _select(self, event=None):
        """Load the selected search result and populate the metadata form."""
        try:
            sel = self._lb.curselection()
            if not sel: return
            r = self._results[sel[0]]
            self._selection_id += 1
            selection_id = self._selection_id
            src = r.get("_source", "")
            self._status("Loading: " + r.get("title","?") + " [src=" + src + "]")

            if src == "audible_api":
                meta = _empty()
                for k in ("title", "author", "narrator", "publisher",
                          "cover_url", "description", "audio_copyright",
                          "release_date", "copyright", "series", "book_number",
                          "chapters", "duration", "asin", "audible_url"):
                    val = r.get(k, "")
                    if val: meta[k] = val
                if not meta.get("audible_url"):
                    meta["audible_url"] = r.get("url", "")
                self._meta = meta
                self.after(0, self._populate, meta)
                if r.get("asin"):
                    threading.Thread(target=self._t_bg_detail,
                                      args=(r["asin"], selection_id), daemon=True).start()

            elif src in ("audible", "audible_html") and r.get("url"):
                self._status("Fetching detail from Audible ...")
                threading.Thread(target=self._t_detail, args=(r, selection_id), daemon=True).start()

            elif src in ("bookcave", "bigfinish", "tardis_wiki", "tardis_fandom") and r.get("url"):
                self._status("Fetching selected reference details ...")
                threading.Thread(target=self._t_reference_detail,
                                 args=(r, selection_id), daemon=True).start()

            else:
                # Open Library / Google Books return the supported metadata directly.
                meta = _empty()
                for k in ("title", "author", "narrator", "publisher",
                          "cover_url", "description"):
                    val = r.get(k, "")
                    if val: meta[k] = val
                meta["audio_copyright"] = r.get("year", "")
                meta["release_date"]    = r.get("year", "")
                self._meta = meta
                self.after(0, self._populate, meta)
                if src == "openlibrary" and r.get("work_key"):
                    threading.Thread(target=self._t_open_library_detail,
                                     args=(r["work_key"], selection_id),
                                     daemon=True).start()

        except Exception as e:
            LOG.exception("Result selection failed")
            self._status("_select error: " + text_type(e))

    def _t_bg_detail(self, asin, selection_id):
        """Scrape Audible product page for full description and chapter count."""
        self.after(0, self._status, "Fetching full description from Audible page ...")

        desc, chapters, err = scrape_audible_page(asin)

        # Product-page HTML often omits the table of contents. Query the
        # dedicated metadata endpoints regardless of scrape success.
        api_chapters, chapter_err = _audible_chapter_count(asin)
        if api_chapters:
            chapters = api_chapters

        if not desc:
            detail, _ = _audible_api_detail(asin)
            desc = detail.get("description", "")
            if not chapters:
                chapters = detail.get("chapters", "")
        if not err and chapter_err and not chapters:
            err = chapter_err

        if selection_id != self._selection_id:
            return
        if desc:
            self.after(0, self._update_desc_if_blank, desc, selection_id)
        if chapters:
            self.after(0, self._update_field_if_current,
                       "chapters", chapters, selection_id)

        if desc or chapters:
            self.after(0, self._status,
                       "Description loaded ({0} chars){1}".format(
                           len(desc),
                           ", chapters=" + chapters if chapters else ""))
        else:
            self.after(0, self._status,
                       "Could not fetch description. " + err)

    def _t_detail(self, r, selection_id):
        url = r.get("url", "")
        if not url and r.get("asin"):
            url = "https://www.audible.com/pd/" + r["asin"]
        meta, _ = fetch_audible_detail(url)
        # Fill blanks from search result row
        for k in ("title", "author", "narrator", "cover_url", "duration",
                  "publisher", "series", "book_number", "chapters", "description",
                  "audio_copyright", "release_date", "copyright",
                  "audible_url"):
            if not meta.get(k):
                meta[k] = r.get(k, "")
        if not meta.get("audio_copyright"):
            meta["audio_copyright"] = r.get("year", "")
        if selection_id != self._selection_id:
            return
        self._meta = meta
        self.after(0, self._populate_if_current, meta, selection_id)

    def _t_open_library_detail(self, work_key, selection_id):
        desc, err = fetch_open_library_description(work_key)
        if selection_id != self._selection_id:
            return
        if desc:
            self.after(0, self._update_desc_if_blank, desc, selection_id)
            self.after(0, self._status, "Open Library description loaded.")
        elif err:
            LOG.info("Open Library description unavailable: %s", err)

    def _t_reference_detail(self, result, selection_id):
        """Load selected Book Cave, Big Finish or TARDIS metadata in background.

        Args:
            result: Selected result row with source tag and canonical URL.
            selection_id: Current selection sequence used to reject stale loads.

        Returns:
            None.
        """
        source = result.get("_source", "")
        if source == "bigfinish":
            meta = fetch_big_finish_detail(result.get("url", ""))
        elif source == "bookcave":
            meta = fetch_book_cave_detail(result.get("url", ""))
        else:
            meta = fetch_reference_wiki_detail(result.get("url", ""), source)
        if not meta.get("title"):
            meta["title"] = result.get("title", "")
        if selection_id != self._selection_id:
            return
        self._meta = meta
        self.after(0, self._populate_if_current, meta, selection_id)
        populated = sum(1 for value in meta.values() if value)
        self.after(0, self._status,
                   "Loaded {0} fields from {1}. Review and edit them as needed.".format(
                       populated, "Book Cave" if source == "bookcave" else source.replace("_", " ").title()))

    def _populate_if_current(self, meta, selection_id):
        if selection_id == self._selection_id:
            self._populate(meta)

    def _populate(self, meta):
        """Fill metadata while retaining values measured from selected media.

        Args:
            meta: Provider metadata selected from the search results.

        Returns:
            None.
        """
        for key, entry in self._flds.items():
            if key in self._analysis_fields:
                continue
            entry.delete(0, "end")
            v = (meta.get(key) or "").strip()
            # Strip Amazon image resize suffix
            if key == "cover_url" and v:
                v = re.sub(r"\._[A-Z0-9,_]+_\.", ".", v)
            # Fall back duration to file analysis if API had none
            if key == "duration" and not v:
                v = (self._fi.get("duration_str") or "").strip()
            if v:
                entry.insert(0, v)
        # Description (separate Text widget)
        self._desc.delete("1.0", "end")
        d = (meta.get("description") or "").strip()
        if d:
            self._desc.insert("1.0", d)
        # One cover download supplies preview bytes and the Catbox upload.
        cover = self._flds["cover_url"].get().strip()
        self._cover_bytes = b""
        self._cover_source_url = ""
        self._catbox_lbl.configure(text="")
        self._status("Metadata loaded. Uploading cover to Catbox automatically ...")
        if cover:
            if not HAS_PIL:
                self._cover_lbl.configure(text="Install Pillow\nfor preview", image="")
            threading.Thread(target=self._t_cover, args=(cover,), daemon=True).start()
        else:
            self._status("Metadata loaded. No cover is available to upload.")

    def _update_field(self, key, value):
        """Update a field only if currently blank."""
        e = self._flds.get(key)
        if e and not e.get().strip():
            e.delete(0, "end")
            e.insert(0, value)

    def _update_field_if_current(self, key, value, selection_id):
        """Fill a blank field only for the result that started the request."""
        if selection_id == self._selection_id:
            self._update_field(key, value)

    def _update_desc_if_blank(self, text, selection_id):
        """Use fetched description when blank or when it is more complete."""
        if selection_id != self._selection_id or not text:
            return
        current = self._desc.get("1.0", "end").strip()
        incoming = text.strip()
        if not current or len(incoming) > len(current):
            self._desc.delete("1.0", "end")
            self._desc.insert("1.0", incoming)

    # ── cover image ────────────────────────────────────────────────────────
    def _extract_cover(self):
        """Start reading embedded art from the selected source without uploading it."""
        if self._catbox_uploading:
            self._status("Wait for the current cover upload to finish before extracting another.")
            return
        path = _resolve_media_path(self._path_var.get())
        if not HAS_MUTAGEN:
            messagebox.showinfo("Extract Cover", "Install Mutagen to read embedded covers.")
            return
        if not path or not os.path.exists(path):
            messagebox.showinfo("Extract Cover", "Select an audio file or folder first.")
            return
        self._status("Looking for an embedded audio cover ...")
        threading.Thread(target=self._t_extract_cover, args=(path,), daemon=True).start()

    def _t_extract_cover(self, path):
        """Read artwork and prepare its thumbnail off the Tk thread."""
        raw = extract_embedded_cover(path)
        thumbnail = None
        if raw and HAS_PIL:
            try:
                with Image.open(_io.BytesIO(raw)) as image:
                    thumbnail = image.copy()
                    thumbnail.thumbnail((254, 254))
            except OSError:
                raw = b""
        self.after(0, self._on_extracted_cover, path, raw, thumbnail)

    def _on_extracted_cover(self, path, raw, thumbnail):
        """Make the extracted cover available for manual upload if the source is current."""
        if path != _resolve_media_path(self._path_var.get()):
            return
        if self._catbox_uploading:
            self._status("Wait for the current cover upload to finish, then extract the cover again.")
            return
        if not raw:
            self._status("No readable embedded cover found.")
            return
        self._flds["cover_url"].delete(0, "end")
        self._cover_bytes = raw
        self._cover_source_url = ""
        if thumbnail is not None:
            self._set_cover(thumbnail)
        else:
            self._cover_lbl.configure(text="Embedded cover extracted", image="")
        self._catbox_lbl.configure(text="Ready to upload")
        self._status("Embedded cover extracted. Click Upload Cover to Catbox to publish it.")

    def _t_cover(self, url):
        """Download cover once for its preview and automatic Catbox upload."""
        LOG.info("Cover image download started: url=%s", url)
        raw, _ = http_get_bytes(url)
        if not raw:
            LOG.warning("Cover image download returned no data: url=%s", url)
            return
        LOG.info("Cover image downloaded: url=%s bytes=%s", url, len(raw))
        disp = None
        try:
            if HAS_PIL:
                img = Image.open(_io.BytesIO(raw))
                # Google Books can respond with a successful PNG containing only
                # its "image not available" artwork. Match the pixels, not the encoding.
                if (urlsplit(url).hostname in ("books.google.com", "www.google.com")
                        and img.size == (128, 170)
                        and hashlib.sha256(img.convert("RGB").tobytes()).hexdigest() ==
                        "e2e1a3147ddf8dc424d58bce0681b08da9643a75b21aa2c0a230f3a0602aca23"):
                    self.after(0, self._show_google_cover_unavailable, url)
                    return
                disp = img.copy()
                disp.thumbnail((254, 254))
        except Exception:
            LOG.exception("Could not decode downloaded cover image: url=%s", url)
        self.after(0, self._on_cover_download, url, raw, disp)

    def _on_cover_download(self, url, raw, thumbnail):
        """Apply a remote cover only if its URL is still selected."""
        if self._flds["cover_url"].get().strip() != url:
            return
        self._cover_bytes = raw
        self._cover_source_url = url
        if thumbnail is not None:
            self._set_cover(thumbnail)
        self._auto_catbox_upload(url, raw)

    def _show_google_cover_unavailable(self, url):
        """Clear Google's placeholder URL while preserving any newer cover selection."""
        entry = self._flds["cover_url"]
        if entry.get().strip() != url:
            return
        entry.delete(0, "end")
        self._cover_bytes = b""
        self._cover_source_url = ""
        self._cover_photo = None
        self._cover_lbl.image = None
        self._cover_lbl.configure(text="No cover from Google Books", image="")
        self._catbox_lbl.configure(text="")
        self._status("Google Books has no cover for this edition.")

    def _set_cover(self, img):
        photo = ImageTk.PhotoImage(img)
        self._cover_photo = photo          # keep ref on self
        self._cover_lbl.image = photo      # keep ref on widget (prevents GC)
        self._cover_lbl.configure(image=photo, text="")

    # ── Catbox ──────────────────────────────────────────────────────────────
    def _toggle_direct_cover(self):
        """Save Direct Link and restore the original URL when switching to direct mode."""
        enabled = self._direct_cover.get()
        try:
            save_upload_json(COVER_SETTINGS_FILE, enabled)
        except OSError:
            LOG.warning("Could not save the Direct Link preference", exc_info=True)
            self._status("Direct Link changed for this session. The preference could not be saved.")
        if not enabled:
            self._catbox_lbl.configure(text="")
            return
        hosted, original = self._hosted_cover_pair
        entry = self._flds["cover_url"]
        if original and entry.get().strip() == hosted:
            entry.delete(0, "end")
            entry.insert(0, original)
        self._catbox_lbl.configure(text="Direct link")

    def _is_catbox_url(self, url):
        """Return whether a URL already points to a hosted Catbox file."""
        return bool(re.match(r"^https://files\.catbox\.moe/[A-Za-z0-9._-]+$", url or "", re.I))

    def _auto_catbox_upload(self, url, image_bytes):
        """Upload a newly loaded remote cover automatically and silently."""
        if self._flds["cover_url"].get().strip() != url:
            return
        if self._is_catbox_url(url):
            self._catbox_lbl.configure(text="✓ Catbox")
            self._status("Metadata loaded. Cover is already hosted on Catbox.")
            return
        self._start_catbox_upload(show_errors=False, image_bytes=image_bytes)

    def _catbox_upload(self):
        """Manually retry uploading the current cover to Catbox."""
        url = self._flds["cover_url"].get().strip()
        if not url and not self._cover_bytes:
            messagebox.showinfo("Catbox", "Load a book first (search + double-click).")
            return
        self._start_catbox_upload(show_errors=True)

    def _start_catbox_upload(self, show_errors=False, image_bytes=None):
        """Start a Catbox upload in a worker so the GUI stays responsive."""
        if self._direct_cover.get():
            self._status("Direct Link is enabled. The Cover URL will be used as entered.")
            self._catbox_lbl.configure(text="Direct link")
            return
        if self._catbox_uploading:
            return
        url = self._flds["cover_url"].get().strip()
        if self._is_catbox_url(url):
            self._catbox_lbl.configure(text="✓ Catbox")
            self._status("Cover is already hosted on Catbox.")
            return
        if image_bytes is None:
            if self._cover_source_url == url or not url:
                image_bytes = self._cover_bytes
            else:
                image_bytes = b""
        self._catbox_uploading = True
        self._catbox_lbl.configure(text="Uploading ...")
        self._status("Uploading cover to Catbox ...")
        threading.Thread(target=self._t_catbox,
                         args=(url, image_bytes, show_errors), daemon=True).start()

    def _t_catbox(self, url, image_bytes, show_errors):
        """Upload captured image bytes and return its response to the GUI."""
        LOG.info("Catbox worker started: source_url=%s cached_bytes=%s manual=%s",
                 url, len(image_bytes or b""), show_errors)
        download_error = ""
        if not image_bytes and url:
            image_bytes, download_error = http_get_bytes(url, timeout=30)
        if image_bytes:
            parsed_url = urlsplit(url) if url else None
            filename = os.path.basename(parsed_url.path) if parsed_url else "cover-image"
            catbox_url, error = catbox_upload_bytes(image_bytes, filename or "cover-image")
        else:
            catbox_url, error = "", download_error or "No cover image is available"
        LOG.info("Catbox worker finished: success=%s error=%s",
                 bool(catbox_url), error or "none")
        self.after(0, self._on_catbox, catbox_url, error, url, show_errors)



    def _t_post_to_forum(self, board_url, subject, body, username, password):
        """Open current forum composer through its JavaScript browser UI.

        The embedded browser signs in through the modern login dialog and
        prefills the compose modal. User reviews and submits the post.
        """
        LOG.info("Forum compose worker started: board=%s subject_chars=%s body_chars=%s", board_url, len(subject), len(body))
        if os.environ.get("ABOOK_TEST_BREAK_LOGIN") == "1":
            LOG.warning("Forum compose worker using forced login failure test hook")
            self.after(0, lambda: self._post_fallback("login broken by test", board_url))
            return

        browser = os.environ.get("ABOOK_BROWSER", "") or getattr(self, "_forum_browser", "") or "auto"
        kind = _detect_browser_kind(_resolve_browser_choice(browser))["kind"]
        board_page = _compose_url_for_board(board_url)
        LOG.info("Forum route resolved: configured=%s selected_engine=%s board_page=%s", browser, kind, board_page)
        if not board_page:
            LOG.error("Forum board URL is unsupported by current site: %s", board_url)
            self.after(0, lambda: self._post_fallback("Unknown or obsolete forum board URL", FORUM_HOME))
            return
        if kind == "clipboard":
            LOG.warning("Forum compose using clipboard fallback forced by configuration")
            self.after(0, lambda: self._post_fallback("clipboard forced by config", board_page))
            return

        if not _webview_available():
            runtime = "Microsoft Edge WebView2" if IS_WINDOWS else "WebKitGTK"
            err = "Embedded browser unavailable; install pywebview and " + runtime
            LOG.error("Modern forum composer requires WebView; legacy Selenium login is incompatible")
            self.after(0, lambda: self._post_fallback(err, board_page))
            return
        if os.environ.get("ABOOK_TEST_BREAK_WEBVIEW") == "1":
            err = "webview broken by test"
            LOG.error("Embedded compose browser launch forced to fail by test hook")
            self.after(0, lambda: self._post_fallback(err, board_page))
            return
        ok, err = _open_compose_webview(board_page, subject, body, username, password)
        if ok:
            LOG.info("Modern forum compose browser launched successfully")
            self.after(0, lambda: self._status("Forum compose opened. Review post, then click Post Discussion."))
        else:
            LOG.error("Modern forum compose browser launch failed: %s", err)
            self.after(0, lambda: self._post_fallback(err, board_page))

    def _post_fallback(self, err, board_url):
        """On failure, copy the BBCode to clipboard and open the board for manual paste."""
        board_page = _compose_url_for_board(board_url) or board_url
        LOG.error("Forum compose fallback invoked: board=%s error=%s", board_page, err)
        messagebox.showerror("Could not open compose page", err +
            "\n\nBBCode copied to clipboard; opening board for manual paste.")
        self._status("Posting failed: " + err)
        text = self._out.get("1.0", "end").strip()
        if text:
            _clipboard_and_open(text, board_page)

    def _on_catbox(self, catbox_url, err, source_url, show_errors):
        """Apply Catbox response while discarding results from stale selections."""
        self._catbox_uploading = False
        if self._direct_cover.get():
            return
        # Ignore a late result if the user loaded another book meanwhile.
        current_url = self._flds["cover_url"].get().strip()
        if current_url not in (source_url, catbox_url):
            # Start queued current-cover work after the earlier upload releases the slot.
            if current_url and self._cover_source_url == current_url and self._cover_bytes:
                self.after(0, self._auto_catbox_upload, current_url, self._cover_bytes)
            return
        if catbox_url:
            self._hosted_cover_pair = (catbox_url, source_url)
            self._flds["cover_url"].delete(0, "end")
            self._flds["cover_url"].insert(0, catbox_url)
            self._catbox_lbl.configure(text="✓ Catbox")
            self._cover_source_url = catbox_url
            self._status("Cover uploaded automatically: " + catbox_url)
        else:
            self._catbox_lbl.configure(text="Upload failed")
            self._status("Catbox upload failed; original cover URL kept. " + err)
            if show_errors:
                messagebox.showerror("Catbox Error",
                    "Upload failed:\n" + err + "\n\nOriginal URL kept.")

    # ── generate ───────────────────────────────────────────────────────────
    def _generate(self):
        """Generate forum post with server formatter when credentials are available.

        Args:
            self: Application window containing metadata, credentials and controls.

        Returns:
            None.
        """
        LOG.info("BBCode generation started")
        meta = {}
        for key, entry in self._flds.items():
            meta[key] = entry.get().strip()
        meta["description"] = self._desc.get("1.0", "end").strip()
        filename = self._filename.get().strip()
        password = self._password.get().strip()
        footer_lines = ["[LIKE]", ""]
        if filename:
            footer_lines.extend(["[color=white]Search:[/color]", "", "```", filename, "```", ""])
        if password:
            footer_lines.extend(["[color=white]Password:[/color]", "```", password, "```", ""])
        footer_lines.append("[/LIKE]")
        meta["footer"] = "\n".join(footer_lines) if (filename or password) else ""
        foot_idx = self._footer_combo.current()
        meta["footer_line"] = ""
        if foot_idx > 0 and getattr(self, "_footer_lines", []):
            meta["footer_line"] = self._footer_lines[foot_idx - 1].strip()
        self._save_footer()   # persist password only
        path = _resolve_media_path(self._path_var.get())
        # Only auto-analyze real audio/folders — never treat .nzb as media.
        if path and not self._fi and not path.lower().endswith(".nzb"):
            self._fi = get_file_info(path)
            # Push analysis into form when those fields are still blank.
            self._on_analyzed(self._fi)
            # Re-read form after fill so meta has File Info values.
            for key, entry in self._flds.items():
                if key in ("media_format", "total_files", "total_size", "encoded_at"):
                    meta[key] = entry.get().strip()
        local_bbcode = generate_bbcode(meta, self._fi or {}, include_image=True)
        username = (getattr(self, "_mem_username", "") or
                    getattr(self, "_forum_username", "") or "")
        forum_password = (getattr(self, "_mem_password", "") or
                          getattr(self, "_forum_password", "") or "")
        api_payload = {
            "title": _strip_duplicate_series_suffix(
                meta.get("title", ""), meta.get("series", ""),
                meta.get("book_number", "")),
            "author": meta.get("author", ""),
        }
        if filename:
            api_payload["searchString"] = filename
        if password:
            api_payload["password"] = password
        series_number = re.sub(r"(?i)^\s*(?:book\s*|#\s*)", "",
                               meta.get("book_number", "")).strip()
        optional_fields = {
            "narrator": meta.get("narrator", ""),
            "series": meta.get("series", ""),
            "seriesNumber": series_number,
            "format": meta.get("media_format", ""),
            "duration": meta.get("duration", ""),
            "description": meta.get("description", ""),
            "audiobookCopyright": meta.get("audio_copyright", ""),
            "publisher": meta.get("publisher", ""),
            "chapters": meta.get("chapters", ""),
            "fileCount": meta.get("total_files", ""),
            "fileSize": meta.get("total_size", ""),
            "encodedAt": meta.get("encoded_at", ""),
            "coverUrl": meta.get("cover_url", ""),
        }
        api_payload.update({key: value for key, value in optional_fields.items()
                            if value not in (None, "")})
        self._last_forum_api_release = dict(api_payload)
        if meta.get("footer_line"):
            api_notes = _api_plain_notes(meta["footer_line"])
            if api_notes:
                self._last_forum_api_release["notes"] = api_notes
        formatted, format_error = (None, "Forum credentials are not configured")
        if username and forum_password:
            formatted, format_error = _forum_format_release(
                api_payload, username, forum_password)
        if formatted:
            api_body = formatted["body"]
            if meta.get("footer_line"):
                footer_text = meta["footer_line"]
                marker = re.search(
                    r"(?im)^(?:Audible Link:?|\[b\]Audible Link\[/b\]|\*\*Audible Link\*\*)",
                    api_body)
                if marker:
                    api_body = (api_body[:marker.start()] + footer_text + "\n\n" +
                                api_body[marker.start():])
                else:
                    api_body = api_body.rstrip() + "\n\n" + footer_text
            bbcode = formatted["subject"] + "\n\n" + api_body
            LOG.info("Using abook.link API formatter output")
        else:
            bbcode = local_bbcode
            LOG.warning("Forum API formatter unavailable; using local formatter: %s",
                        format_error)
        LOG.info("BBCode generation finished: chars=%s metadata_fields=%s", len(bbcode), len(meta))
        self._out.configure(state="normal")
        self._out.delete("1.0", "end")
        self._out.insert("1.0", bbcode)
        self._status("BBCode generated with abook.link formatter." if formatted else
                     "BBCode generated with local formatter.")

    # ── copy / save ────────────────────────────────────────────────────────
    def _copy(self):
        text = self._out.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Nothing to copy", "Generate BBCode first.")
            return
        LOG.info("BBCode copied to clipboard: chars=%s", len(text))
        self.clipboard_clear()
        self.clipboard_append(text)
        self._status("Copied to clipboard!")

    def _save(self):
        text = self._out.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo("Nothing to save", "Generate BBCode first.")
            return
        author = self._flds["author"].get().strip()
        title  = self._flds["title"].get().strip() or "untitled"
        year   = (self._flds["audio_copyright"].get().strip() or
                  self._flds["release_date"].get().strip()[:4])
        base   = ("{0} - {1}".format(author, title) if author else title)
        if year: base += " ({0})".format(year)
        safe   = re.sub(r'[\\/:*?"<>|]', "_", base)
        path   = filedialog.asksaveasfilename(
            title="Save BBCode",
            initialfile=safe + ".nfo",
            defaultextension=".nfo",
            filetypes=[("NFO files", "*.nfo"), ("All files", "*.*")])
        if not path: return
        LOG.info("Saving BBCode file: path=%s chars=%s", path, len(text))
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except TypeError:
            with open(path, "w") as fh:
                fh.write(text.encode("utf-8"))
        except Exception as e:
            LOG.exception("Saving BBCode failed: path=%s", path)
            messagebox.showerror("Save Error", text_type(e))
            return
        self._status("Saved: " + path)

    def _open_config_file(self, path):
        """Open a config file in a platform text editor.

        Launches the platform text editor in a detached process so the GUI is
        never blocked; errors surface in the status bar instead of a modal."""
        try:
            if not os.path.exists(path):
                raise IOError("missing config file: " + path)
            subprocess.Popen(["notepad.exe" if IS_WINDOWS else "xdg-open", path])
            self._status("Opened in editor: " + path)
        except Exception as e:
            LOG.exception("Could not open config file %s", path)
            self._status("Could not open editor: " + text_type(e))

    def _edit_footers(self):
        """Manage the footer text list in a modal dialog.

        Left pane lists each entry as a one-line preview with Up/Down reorder;
        the right pane edits the full multi-line BBCode of the selected entry.
        Only Save writes footers.json (newlines escaped automatically); Cancel
        discards any in-memory edits made in the dialog."""
        dialog = tk.Toplevel(self)
        dialog.title("Edit Footer Entries")
        dialog.configure(bg=DARK)
        dialog.geometry("700x400")
        dialog.transient(self)
        try:
            dialog.grab_set()
        except Exception:
            pass

        entries = list(getattr(self, "_footer_lines", []) or [])
        current = {"idx": -1}

        wrap = tk.Frame(dialog, bg=DARK)
        wrap.pack(fill="both", expand=True, padx=12, pady=10)

        # bottom action bar — packed first so it keeps its height
        bbar = tk.Frame(wrap, bg=DARK)
        bbar.pack(side="bottom", fill="x", pady=(10, 0))
        self._btn(bbar, "Cancel", dialog.destroy, bg=MUTED_BTN, fg=MUTED).pack(
            side="left", padx=(0, 6))
        self._btn(bbar, "Save & Close", lambda: save(), bg=ACCENT, fg=WHITE).pack(side="right")

        # left pane: entry list + reorder
        lf = tk.Frame(wrap, bg=DARK)
        lf.pack(side="left", fill="both", expand=True, padx=(0, 10))
        tk.Label(lf, text="Entries", bg=DARK, fg=ACCENT,
                 font=("Verdana", 8, "bold"), anchor="w").pack(fill="x")
        lb = tk.Listbox(lf, width=36, height=12, bg=PANEL, fg=FG,
                        selectbackground=ACCENT, relief="flat",
                        font=("Verdana", 8), activestyle="none")
        lbb = tk.Scrollbar(lf, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=lbb.set)
        lb.pack(side="left", fill="both", expand=True)
        lbb.pack(side="right", fill="y")
        reorder = tk.Frame(lf, bg=DARK)
        reorder.pack(fill="x", pady=(4, 0))
        self._btn(reorder, "▲ Up", lambda: move(-1), bg=SUBTLE_BTN,
                  fg=GREEN, pady=2).pack(side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(reorder, "▼ Down", lambda: move(1), bg=SUBTLE_BTN,
                  fg=GREEN, pady=2).pack(side="left", fill="x", expand=True)

        # right pane: full-text editor
        rf = tk.Frame(wrap, bg=DARK)
        rf.pack(side="left", fill="both", expand=True)
        tk.Label(rf, text="Full text — BBCode allowed, multiple lines ok",
                 bg=DARK, fg=MUTED, font=("Verdana", 8)).pack(anchor="w")
        ar = tk.Frame(rf, bg=DARK)
        ar.pack(side="bottom", fill="x", pady=(6, 0))
        self._btn(ar, "Add New", lambda: add_new(), bg=COVER_BTN, fg=YELLOW, pady=2).pack(
            side="left", fill="x", expand=True, padx=(0, 3))
        self._btn(ar, "Delete Selected", lambda: delete_selected(), bg="#3e1a1a",
                  fg="#ff6666", pady=2).pack(side="left", fill="x", expand=True)
        ed = tk.Text(rf, height=12, bg=PANEL, fg=FG, insertbackground=WHITE,
                     relief="flat", font=("Verdana", 9), wrap="word", bd=3, undo=True)
        esc = tk.Scrollbar(rf, orient="vertical", command=ed.yview)
        ed.configure(yscrollcommand=esc.set)
        ed.pack(side="left", fill="both", expand=True)
        esc.pack(side="right", fill="y")

        def refresh():
            lb.delete(0, "end")
            for e in entries:
                preview = (e or "").strip().replace("\n", " ") or "(empty)"
                lb.insert("end", preview[:44])
            if 0 <= current["idx"] < len(entries):
                lb.selection_clear(0, "end")
                lb.selection_set(current["idx"])
                lb.see(current["idx"])

        def flush():
            if 0 <= current["idx"] < len(entries):
                entries[current["idx"]] = ed.get("1.0", "end").rstrip("\n")

        def on_select(event):
            flush()
            sel = lb.curselection()
            current["idx"] = sel[0] if sel else -1
            ed.delete("1.0", "end")
            if current["idx"] >= 0:
                ed.insert("1.0", entries[current["idx"]])

        def move(delta):
            flush()
            i = current["idx"]
            j = i + delta
            if i < 0 or j < 0 or j >= len(entries):
                return
            entries[i], entries[j] = entries[j], entries[i]
            current["idx"] = j
            refresh()

        def add_new():
            flush()
            entries.append("")
            current["idx"] = len(entries) - 1
            refresh()
            ed.delete("1.0", "end")
            ed.focus_set()

        def delete_selected():
            flush()
            i = current["idx"]
            if i < 0 or i >= len(entries):
                return
            del entries[i]
            current["idx"] = -1
            ed.delete("1.0", "end")
            refresh()

        def save():
            flush()
            clean = [e for e in entries if e and e.strip()]
            try:
                with open(FOOTER_LINES_FILE, "w", encoding="utf-8") as fh:
                    json.dump(clean, fh, indent=2)
                os.chmod(FOOTER_LINES_FILE, 0o600)
                self._load_footer_entries()
                self._status("Footer entries saved.")
            except Exception:
                LOG.exception("Could not save footer entries")
                self._status("Could not save footer entries.")
            dialog.destroy()

        lb.bind("<<ListboxSelect>>", on_select)
        # Window ✕ saves just like "Save & Close"; Cancel is the only discard.
        dialog.protocol("WM_DELETE_WINDOW", lambda: save())
        refresh()
        if entries:
            lb.selection_set(0)
            current["idx"] = 0
            ed.insert("1.0", entries[0])
            ed.focus_set()

    # ── open URL ───────────────────────────────────────────────────────────
    def _open_url(self):
        """Open selected result URL in the user's default browser."""
        sel = self._lb.curselection()
        if not sel:
            messagebox.showinfo("Open URL", "Select a result first.")
            return
        r = self._results[sel[0]]
        url = r.get("url", "")
        if not url:
            messagebox.showinfo("Open URL", "No URL for this result.")
            return
        import webbrowser
        LOG.info("Opening selected result URL: %s", url)
        webbrowser.open(url)

    # ── post to forum ────────────────────────────────────────────────────
    def _post_to_forum(self):
        """Regenerate the current book post and open the selected board composer.

        Args:
            self: Application window containing current metadata and controls.

        Returns:
            None.
        """
        if not self._upload_post_fields_valid():
            return
        LOG.info("Post to Forum clicked")
        # Always rebuild from current form fields; output pane may belong to prior book.
        LOG.info("Regenerating forum post from current book fields")
        self._generate()
        text = self._out.get("1.0", "end").strip()
        if not text:
            LOG.warning("Post cancelled: current form produced empty forum post")
            messagebox.showinfo("Nothing to post", "Current book information produced an empty post.")
            return

        # Get selected board
        idx = self._board_combo.current()
        if idx < 0 or not hasattr(self, "_boards") or not self._boards:
            LOG.warning("Post cancelled: no forum board is selected")
            messagebox.showinfo("No board selected", "Select a forum board first.")
            return
        board = self._boards[idx]
        url = board.get("url", "")
        if not url:
            LOG.error("Post cancelled: selected board has no URL")
            messagebox.showinfo("Invalid board", "Selected board has no URL.")
            return

        # Split BBCode into subject (first line) and body (rest)
        lines = text.split('\n')
        subject = lines[0].strip() if lines else "No Subject"
        body = '\n'.join(lines[1:]).strip() if len(lines) > 1 else ""

        # Get credentials: session-only (never saved) first, then config.
        username = getattr(self, '_mem_username', '') or getattr(self, '_forum_username', '') or ''
        password = getattr(self, '_mem_password', '') or getattr(self, '_forum_password', '') or ''
        if not username or not password:
            LOG.warning("Post has no configured credentials; opening clipboard fallback")
            messagebox.showinfo("No credentials", "Forum username/password not configured in boards.json")
            # Fallback: clipboard + browser
            self._status("Copied BBCode to clipboard. Opening forum...")
            _clipboard_and_open(text, url)
            return

        self._last_board_url = url
        LOG.info("Post dispatch: board=%s username=%s subject_chars=%s body_chars=%s", url, username, len(subject), len(body))
        self._status("Logging in to forum...")
        threading.Thread(target=self._t_post_to_forum, args=(url, subject, body, username, password), daemon=True).start()

    # ── registry ───────────────────────────────────────────────────────────
    def _set_forum_api_key(self, parent=None):
        """Validate a developer API key, save it, and refresh its board list.

        Returns:
            True when a key was saved, otherwise False.
        """
        parent = self if parent is None else parent
        api_key = simpledialog.askstring(
            "Set abook.link API Key",
            "Paste your developer API key. It will be saved in your user config "
            "with owner-only file permissions and reused after restarts.",
            parent=parent, show="*", initialvalue=_forum_upload_api_key())
        if api_key is None:
            return False
        api_key = api_key.strip()
        if not _valid_forum_upload_api_key(api_key):
            messagebox.showerror(
                "Invalid API key",
                "Developer keys start with abook_. No key was saved.", parent=parent)
            return False
        try:
            boards = _discover_api_boards(api_key)
        except ValueError as error:
            messagebox.showerror("API board discovery", str(error), parent=parent)
            return False
        if not _save_forum_upload_api_key(api_key):
            messagebox.showerror(
                "Could not save API key",
                "The key could not be saved to your private app settings. Check file permissions.",
                parent=parent)
            return False
        try:
            save_upload_json(API_BOARDS_FILE, {"key_id": _api_board_cache_id(api_key), "boards": boards})
        except OSError:
            self._reload_configs()
            messagebox.showerror("API board discovery",
                                 "The key was saved, but the board list could not be saved. Try again.",
                                 parent=parent)
            return False
        LOG.info("Forum developer API key saved to private user config")
        self._reload_configs()
        self._status("API key saved. Loaded {} boards.".format(len(boards)))
        return True

    def _publish_to_forum_api(self):
        """Validate and publish current release immediately through developer API.

        Args:
            self: Application window holding current book fields and board choice.

        Returns:
            None.
        """
        if not self._upload_post_fields_valid():
            return
        api_key = _forum_upload_api_key()
        if not api_key:
            if not self._set_forum_api_key():
                return
            api_key = _forum_upload_api_key()
            if not api_key:
                messagebox.showerror(
                    "API key unavailable",
                    "The API key was not available after saving. Try Set API Key again.", parent=self)
                return
        self._generate()
        idx = self._board_combo.current()
        if idx < 0 or not getattr(self, "_boards", None):
            messagebox.showinfo("No board selected", "Select a forum board first.")
            return
        board = self._boards[idx]
        board_page = _compose_url_for_board(board.get("url", "")) or ""
        slug_match = re.search(r"/t/([^/?#]+)", board_page)
        if not slug_match:
            messagebox.showerror("Invalid board", "Selected board has no current abook.link slug.")
            return
        release = dict(getattr(self, "_last_forum_api_release", {}) or {})
        if not release.get("title") or not release.get("author"):
            messagebox.showerror("Missing release fields", "Author and title are required to publish.")
            return
        if not release.get("searchString"):
            messagebox.showerror(
                "Search string required",
                "The direct publishing API requires a Search String. Enter one before publishing.")
            return
        payload = {"destination": {"boardSlug": slug_match.group(1)},
                   "release": release}
        subject = self._out.get("1.0", "end").splitlines()[0].strip()
        board_label = board.get("label", slug_match.group(1))
        if not messagebox.askyesno(
                "Publish directly to forum?",
                "Publish this release now to {0}?\n\n{1}\n\n"
                "This uses the API and does not open the review composer.".format(
                    board_label, subject)):
            return
        LOG.info("Direct API publish requested: board_slug=%s", slug_match.group(1))
        self._status("Validating direct API release...")
        threading.Thread(target=self._t_publish_to_forum_api,
                         args=(payload, api_key, self._upload_review if self._upload_review
                               and _resolve_media_path(self._path_var.get()) == self._upload_review["folder"]
                               else None), daemon=True).start()

    def _t_publish_to_forum_api(self, payload, api_key, upload_job=None):
        """Call API validation and publication away from the GUI thread.

        Args:
            payload: Destination and release fields for the selected board.
            api_key: Developer key with release publishing permission.
            upload_job: Queue item associated with this submission, if any.

        Returns:
            None.
        """
        receipt, error = _forum_publish_release(payload, api_key)
        self.after(0, self._on_forum_api_publish, receipt, error, upload_job)

    def _on_forum_api_publish(self, receipt, error, upload_job=None):
        """Show direct publish receipt or API refusal in the application window.

        Args:
            receipt: API publish receipt, or None when request failed.
            error: Safe error summary without credentials, keys or post body.
            upload_job: Queue item associated with this submission, if any.

        Returns:
            None.
        """
        if error:
            LOG.error("Direct API publish failed: %s", error.split(":", 1)[0])
            self._status("Direct API publish failed: " + error)
            messagebox.showerror("Forum API publish failed", error)
            return
        moderation = receipt.get("moderation", "published")
        result_text = ("Release submitted for moderator approval." if
                       moderation == "pending_approval" else "Release published successfully.")
        post_url = receipt.get("url", "")
        if post_url:
            result_text += "\n\n" + post_url
        LOG.info("Direct API publish completed: discussion_id=%s moderation=%s",
                 receipt.get("discussionId"), moderation)
        self._status(result_text.splitlines()[0])
        messagebox.showinfo("Forum API publish complete", result_text)
        if upload_job is not None and self._upload_review is upload_job:
            self._complete_upload_post(upload_job)

    def _install(self):
        if install_context_menu():
            messagebox.showinfo("Done",
                "Linux integration installed!\n\n"
                "Application launcher and supported file-manager\n"
                "right-click actions are now available.")
        else:
            messagebox.showerror("Error", "Installation failed. Check the program folder's log/abook.log for details.")

    def _uninstall(self):
        if uninstall_context_menu():
            messagebox.showinfo("Done", "Linux integration removed.")


# ══════════════════════════════════════════════════════════════════════════
def _record_linux_config_path():
    """Record the actual GUI config path for a later full purge."""
    directory = os.path.expanduser("~/.local/state/abook-nfo-install")
    path = os.path.join(directory, "config-paths")
    config = os.path.abspath(CONFIG_DIR)
    if "\n" in config or "\r" in config:
        return
    try:
        os.makedirs(directory, mode=0o700, exist_ok=True)
        with open(path, "a+", encoding="utf-8") as registry:
            registry.seek(0)
            if config not in registry.read().splitlines():
                registry.write(config + "\n")
    except OSError:
        LOG.warning("Could not record the config path for Linux purge")


def main():
    """Dispatch command-line modes or start the main GUI event loop."""
    args = sys.argv[1:]
    LOG.info("Program entry: script=%s cwd=%s args=%r capabilities=requests:%s selenium:%s webview:%s pillow:%s", __file__, os.getcwd(), args, HAS_REQUESTS, HAS_SELENIUM, HAS_WEBVIEW, HAS_PIL)
    if args and args[0].lower() == "install":
        LOG.info("Running Linux integration install command")
        sys.exit(0 if install_context_menu() else 1)
    if args and args[0].lower() == "uninstall":
        LOG.info("Running Linux integration uninstall command")
        sys.exit(0 if uninstall_context_menu() else 1)
    if args and args[0] == "--compose-webview":
        LOG.info("Running embedded browser subprocess mode")
        _run_compose_webview(args[1] if len(args) > 1 else "")
        sys.exit(0)
    try:
        if not IS_WINDOWS:
            _record_linux_config_path()
        app = App()
        if not app._run_initial_setup():
            app.destroy()
            return
        if args:
            app._path_var.set(args[0])
            app.after(350, app._analyze)
        app.mainloop()
    except Exception:
        LOG.exception("Unhandled application exception")
        raise


if __name__ == "__main__":
    main()
