"""Upload completed strips to private Supabase Storage for temporary sharing."""
import io
import json
import uuid
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    import cloud_config
except ImportError:
    cloud_config = None

HOURS = 6


class CloudError(Exception):
    pass


def settings():
    return (getattr(cloud_config, "SUPABASE_URL", "").rstrip("/"),
            getattr(cloud_config, "SUPABASE_SERVICE_ROLE_KEY", ""),
            getattr(cloud_config, "SUPABASE_BUCKET", "booth-photos"))


def configured():
    url, key, bucket = settings()
    return bool(url.startswith("https://") and key and bucket)


def request(method, endpoint, data=None, content_type="application/json"):
    url, key, _ = settings()
    if not configured():
        raise CloudError("Online downloads are not configured.")
    req = urllib.request.Request(url + endpoint, data=data, method=method, headers={
        "apikey": key, "Authorization": "Bearer " + key, "Content-Type": content_type,
    })
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise CloudError("Online download service is unavailable.") from exc


def publish(image):
    _, _, bucket = settings()
    name = uuid.uuid4().hex + ".png"
    bucket_path = urllib.parse.quote(bucket, safe="")
    expires = (datetime.now(timezone.utc) + timedelta(hours=HOURS)).isoformat()
    # Record expiry before upload so the hosted cleanup can also handle interrupted uploads.
    request("POST", "/rest/v1/booth_download_expirations",
            json.dumps({"object_path": name, "expires_at": expires}).encode())
    buf = io.BytesIO()
    image.save(buf, format="PNG", dpi=(300, 300))
    request("POST", f"/storage/v1/object/{bucket_path}/{name}", buf.getvalue(), "image/png")
    raw = request("POST", f"/storage/v1/object/sign/{bucket_path}/{name}",
                  json.dumps({"expiresIn": HOURS * 3600}).encode())
    try:
        signed = json.loads(raw)["signedURL"]
        url, _, _ = settings()
        if signed.startswith("https://"):
            link = signed
        elif signed.startswith("/"):
            link = url + "/storage/v1" + signed
        else:
            raise ValueError("Unexpected download URL")
        return link + ("&" if "?" in link else "?") + "download=Ahouba-photo-strip.png"
    except (KeyError, ValueError, TypeError) as exc:
        raise CloudError("The download link could not be created.") from exc
