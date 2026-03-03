from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime
from math import ceil
from pathlib import Path
from typing import Any

import requests

from .url_utils import extract_instagram_shortcode

PARENT_QUERY_HASH = "97b41c52301f77ce508f55e66d17620e"
COMMENTS_PER_PAGE = 50

API_URL = "https://i.instagram.com/api/{version}/"
V = "v1"
USER_AGENT = "Instagram 123.0.0.0 Android (30/11; 420dpi; 1080x1920; Google; Pixel; sailfish; qcom; en_US)"
IG_SIG_KEY = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
SIG_KEY_VERSION = "4"
IG_CAPABILITIES = "3brTvw"
APPLICATION_ID = "567067343352427"
FB_HTTP_ENGINE = "Liger"


class InstagramError(RuntimeError):
    pass


def _extract_shortcode(url: str) -> str | None:
    return extract_instagram_shortcode(url)


def _cookies_string(sessionid: str, csrftoken: str, mid: str, dsuserid: str) -> str:
    return f"sessionid={sessionid}; ds_user_id={dsuserid}; csrftoken={csrftoken}; mid={mid}"


def _build_headers(shortcode: str, cookies_str: str) -> dict[str, str]:
    return {
        "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-A125F) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "X-Requested-With": "XMLHttpRequest",
        "X-IG-App-ID": "936619743392459",
        "Referer": f"https://www.instagram.com/reel/{shortcode}/",
        "Cookie": cookies_str,
    }


def _generate_uuid(return_hex: bool = False, seed: str | None = None) -> str:
    if seed:
        md5_hash = hashlib.md5()
        md5_hash.update(seed.encode("utf-8"))
        new_uuid = uuid.UUID(md5_hash.hexdigest())
    else:
        new_uuid = uuid.uuid1()
    return new_uuid.hex if return_hex else str(new_uuid)


def _generate_device_id(seed: str | None = None) -> str:
    return f"android-{_generate_uuid(True, (seed or '')[:16])}"


def _generate_adid(
    seed: str | None = None, username: str | None = None, dsuser: str | None = None
) -> str:
    modified_seed = seed or dsuser or username or _generate_uuid()
    sha2 = hashlib.sha256()
    sha2.update(modified_seed.encode("utf-8"))
    return _generate_uuid(False, sha2.hexdigest())


def _default_headers() -> dict[str, str]:
    return {
        "User-Agent": USER_AGENT,
        "Connection": "close",
        "Accept": "*/*",
        "Accept-Language": "en-US",
        "Accept-Encoding": "gzip, deflate",
        "X-IG-Capabilities": IG_CAPABILITIES,
        "X-IG-Connection-Type": "WIFI",
        "X-IG-App-ID": APPLICATION_ID,
        "X-FB-HTTP-Engine": FB_HTTP_ENGINE,
    }


def _sign_params(params: dict[str, Any]) -> dict[str, str]:
    json_params = json.dumps(params, separators=(",", ":"))
    mac = hmac.new(
        IG_SIG_KEY.encode("ascii"),
        json_params.encode("ascii"),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return {
        "ig_sig_key_version": SIG_KEY_VERSION,
        "signed_body": f"{mac}.{json_params}",
    }


def _get_cookie_value(
    cookie_jar: requests.cookies.RequestsCookieJar,
    key: str,
    domain: str = "instagram.com",
) -> str | None:
    now = int(time.time())
    eternity = now + 100 * 365 * 24 * 60 * 60
    for cookie in sorted(cookie_jar, key=lambda c: c.expires or eternity, reverse=True):
        if cookie.expires and cookie.expires < now:
            continue
        cookie_domain = (
            cookie.domain[1:] if cookie.domain.startswith(".") else cookie.domain
        )
        if not domain.endswith(cookie_domain):
            continue
        if cookie.name.lower() == key.lower():
            return cookie.value
    return None


def _cookie_file(state_dir: Path) -> Path:
    state_dir.mkdir(parents=True, exist_ok=True)
    return state_dir / "instagram_cookie.json"


def _read_cookie_json(state_dir: Path) -> dict[str, Any] | None:
    file_path = _cookie_file(state_dir)
    if not file_path.exists():
        return None
    return json.loads(file_path.read_text(encoding="utf-8"))


def _write_cookie_json(
    state_dir: Path, sessionid: str, csrftoken: str, mid: str, ds_user_id: str
) -> None:
    now = int(time.time())
    payload = {
        "iat": now,
        "overall_expiry": now + 25 * 24 * 60 * 60,
        "cookies": {
            "sessionid": sessionid,
            "csrftoken": csrftoken,
            "mid": mid,
            "ds_user_id": ds_user_id,
        },
    }
    _cookie_file(state_dir).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _cookie_json_valid(cookie_json: dict[str, Any] | None) -> bool:
    if not isinstance(cookie_json, dict):
        return False
    now = int(time.time())
    overall = cookie_json.get("overall_expiry")
    cookies = cookie_json.get("cookies") or {}
    required_ok = all(
        key in cookies and isinstance(cookies.get(key), str) and cookies.get(key)
        for key in ("sessionid", "csrftoken", "mid", "ds_user_id")
    )
    return bool(required_ok and isinstance(overall, int) and overall > now)


def _login_instagram(username: str, password: str) -> tuple[str, str, str, str]:
    session = requests.Session()
    session.headers.update(_default_headers())

    prelogin_url = API_URL.format(version=V) + "si/fetch_headers/"
    prelogin_query = {"challenge_type": "signup", "guid": _generate_uuid(True)}
    response = session.post(
        prelogin_url,
        params=prelogin_query,
        headers={"Content-type": "application/x-www-form-urlencoded; charset=UTF-8"},
        timeout=15,
    )
    if response.status_code >= 400:
        raise InstagramError(f"Pre-login failed (HTTP {response.status_code})")

    csrftoken = _get_cookie_value(session.cookies, "csrftoken")
    if not csrftoken:
        raise InstagramError(
            "Could not obtain csrftoken from Instagram pre-login response"
        )

    device_id = _generate_device_id()
    login_params = {
        "device_id": device_id,
        "guid": _generate_uuid(False),
        "adid": _generate_adid(username=username),
        "phone_id": _generate_uuid(False, seed=device_id),
        "csrftoken": csrftoken,
        "username": username,
        "password": password,
        "login_attempt_count": 0,
    }

    login_url = API_URL.format(version=V) + "accounts/login/"
    response = session.post(
        login_url,
        data=_sign_params(login_params),
        headers={"Content-type": "application/x-www-form-urlencoded; charset=UTF-8"},
        timeout=20,
    )

    try:
        payload = response.json()
    except ValueError:
        payload = {"raw": response.text}

    if response.status_code != 200:
        raise InstagramError(f"Login failed (HTTP {response.status_code}): {payload}")

    if payload.get("two_factor_required"):
        raise InstagramError("Two-factor auth is required; unsupported in this flow")
    if payload.get("challenge_required"):
        raise InstagramError(
            "Instagram challenge required; complete it in-app and retry"
        )
    if not payload.get("logged_in_user", {}).get("pk"):
        raise InstagramError(f"Instagram login unsuccessful: {payload}")

    sessionid = _get_cookie_value(session.cookies, "sessionid")
    csrftoken = _get_cookie_value(session.cookies, "csrftoken")
    mid = _get_cookie_value(session.cookies, "mid")
    ds_user_id = _get_cookie_value(session.cookies, "ds_user_id")

    if not all([sessionid, csrftoken, mid, ds_user_id]):
        raise InstagramError("Login succeeded but required cookies are missing")

    return sessionid, csrftoken, mid, ds_user_id


def _request_graphql_page(
    session: requests.Session,
    query_hash: str,
    variables: dict[str, Any],
) -> dict[str, Any]:
    response = session.get(
        "https://www.instagram.com/graphql/query/",
        params={
            "query_hash": query_hash,
            "variables": json.dumps(variables, separators=(",", ":")),
        },
        timeout=20,
        allow_redirects=False,
    )

    if response.status_code in (301, 302, 303, 307, 308):
        raise InstagramError("Instagram redirected request (likely unauthorized)")
    if response.status_code == 401:
        raise InstagramError("Instagram returned unauthorized (401)")
    if response.status_code != 200:
        text = response.text[:240]
        raise InstagramError(
            f"Instagram request failed (HTTP {response.status_code}): {text}"
        )

    try:
        return response.json()
    except ValueError as exc:
        raise InstagramError("Instagram returned invalid JSON") from exc


def _parse_comment_payload(
    payload: dict[str, Any],
) -> tuple[list[dict[str, Any]], bool, str | None, int]:
    media = payload.get("data", {}).get("shortcode_media")
    if not media:
        raise InstagramError(
            "Unexpected Instagram response shape: missing shortcode_media"
        )

    edge_info = media.get("edge_media_to_parent_comment") or media.get(
        "edge_media_to_comment"
    )
    if not edge_info:
        raise InstagramError("Instagram response missing comment edge info")

    page_info = edge_info.get("page_info", {})
    edges = edge_info.get("edges", [])

    comments = []
    for edge in edges:
        node = edge.get("node", {})
        comments.append(
            {
                "username": (node.get("owner") or {}).get("username"),
                "text": node.get("text"),
                "created_at": node.get("created_at"),
                "created_at_iso": datetime.utcfromtimestamp(
                    node["created_at"]
                ).isoformat()
                + "Z"
                if isinstance(node.get("created_at"), int)
                else None,
            }
        )

    total_count = edge_info.get("count")
    if not isinstance(total_count, int):
        total_count = len(comments)

    return (
        comments,
        bool(page_info.get("has_next_page")),
        page_info.get("end_cursor"),
        total_count,
    )


def _export_comments(
    comments: list[dict[str, Any]], export_dir: Path
) -> dict[str, str]:
    export_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = export_dir / f"instagram_comments_{stamp}.json"
    txt_path = export_dir / f"instagram_comments_{stamp}.txt"

    json_path.write_text(
        json.dumps(
            {
                "generated_at": int(time.time()),
                "count": len(comments),
                "comments": comments,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    txt_path.write_text(
        "\n".join(
            f"{(item.get('username') or 'unknown')}: {item.get('text') or ''}"
            for item in comments
        ),
        encoding="utf-8",
    )

    return {
        "json": str(json_path),
        "txt": str(txt_path),
    }


def _get_session_cookies(
    state_dir: Path,
    username: str | None,
    password: str | None,
) -> tuple[str, str, str, str]:
    cookie_json = _read_cookie_json(state_dir)
    if _cookie_json_valid(cookie_json):
        cookies = cookie_json["cookies"]
        return (
            cookies["sessionid"],
            cookies["csrftoken"],
            cookies["mid"],
            cookies["ds_user_id"],
        )

    if not username or not password:
        raise InstagramError(
            "No valid saved Instagram cookie found. Provide username and password once to create a saved session."
        )

    cookie_tuple = _login_instagram(username=username, password=password)
    _write_cookie_json(state_dir, *cookie_tuple)
    return cookie_tuple


def scrape_instagram_comments(
    reel_url: str,
    state_dir: Path,
    export_dir: Path,
    username: str | None = None,
    password: str | None = None,
    cookie: str | None = None,
    rps: float = 4.0,
    max_pages: int | None = None,
) -> dict[str, Any]:
    shortcode = _extract_shortcode(reel_url)
    if not shortcode:
        raise InstagramError(
            "Invalid Instagram URL. Expected /reel/<shortcode> or /p/<shortcode>"
        )

    rps = max(0.2, float(rps))
    max_pages = max_pages if (isinstance(max_pages, int) and max_pages > 0) else None

    if cookie and cookie.strip():
        cookie_str = cookie.strip()
    else:
        sessionid, csrftoken, mid, ds_user_id = _get_session_cookies(
            state_dir, username, password
        )
        cookie_str = _cookies_string(sessionid, csrftoken, mid, ds_user_id)

    session = requests.Session()
    session.headers.update(_build_headers(shortcode=shortcode, cookies_str=cookie_str))

    variables = {"shortcode": shortcode, "first": COMMENTS_PER_PAGE}
    payload = _request_graphql_page(
        session, query_hash=PARENT_QUERY_HASH, variables=variables
    )

    comments, has_next, cursor, total_count = _parse_comment_payload(payload)
    pages_fetched = 1
    target_pages = ceil(max(total_count, 1) / COMMENTS_PER_PAGE)

    while has_next and cursor:
        if max_pages is not None and pages_fetched >= max_pages:
            break
        time.sleep(1.0 / rps)

        variables = {
            "shortcode": shortcode,
            "first": COMMENTS_PER_PAGE,
            "after": cursor,
        }

        try:
            payload = _request_graphql_page(
                session, query_hash=PARENT_QUERY_HASH, variables=variables
            )
        except InstagramError:
            # Retry once with fresh login if credentials were provided.
            if cookie or not username or not password:
                raise
            sessionid, csrftoken, mid, ds_user_id = _login_instagram(
                username=username, password=password
            )
            _write_cookie_json(state_dir, sessionid, csrftoken, mid, ds_user_id)
            session.headers.update(
                _build_headers(
                    shortcode, _cookies_string(sessionid, csrftoken, mid, ds_user_id)
                )
            )
            payload = _request_graphql_page(
                session, query_hash=PARENT_QUERY_HASH, variables=variables
            )

        page_comments, has_next, cursor, fresh_total_count = _parse_comment_payload(
            payload
        )
        comments.extend(page_comments)
        total_count = max(total_count, fresh_total_count, len(comments))
        target_pages = max(target_pages, ceil(max(total_count, 1) / COMMENTS_PER_PAGE))
        pages_fetched += 1

    exported_files = _export_comments(comments=comments, export_dir=export_dir)

    return {
        "shortcode": shortcode,
        "count": len(comments),
        "estimated_total": total_count,
        "pages_fetched": pages_fetched,
        "estimated_pages": target_pages,
        "comments": comments,
        "exports": exported_files,
    }
