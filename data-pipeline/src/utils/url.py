from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

_TRACKING_PARAM_PREFIXES = ("utm_",)
_TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "dclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "igshid",
    "si",
    "spm",
}


def normalize_url(url: str) -> str:
    """Chuẩn hóa URL để dedup chính xác hơn (`canonical_url`).

    - Lowercase scheme & host, bỏ cổng mặc định (`:80`, `:443`).
    - Bỏ fragment (`#...`) và các query param tracking (`utm_*`, `fbclid`, `ref`, ...).
    - Sắp xếp query params còn lại để đảm bảo thứ tự ổn định.
    - Bỏ trailing slash (trừ path gốc `/`).
    """
    raw = url.strip()
    if not raw:
        return raw

    parts = urlsplit(raw)
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return raw

    scheme = parts.scheme.lower()
    hostname = (parts.hostname or "").lower()
    port = parts.port
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        netloc = f"{hostname}:{port}"
    else:
        netloc = hostname

    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/") or "/"

    filtered_params = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=False)
        if key.lower() not in _TRACKING_PARAMS
        and not key.lower().startswith(_TRACKING_PARAM_PREFIXES)
    ]
    filtered_params.sort()
    query = urlencode(filtered_params, doseq=True)

    return urlunsplit((scheme, netloc, path, query, ""))
