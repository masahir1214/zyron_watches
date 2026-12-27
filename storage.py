"""Images live in the public Supabase Storage bucket `uploads`."""
import os, urllib.request, uuid

def _base():
    return os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/object"

def _request(method, name, data=None, content_type=None):
    key = os.environ["SUPABASE_SERVICE_KEY"]
    headers = {"apikey": key, "Authorization": f"Bearer {key}"}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(f"{_base()}/uploads/{name}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=20):
        pass

def upload(data, ext):
    name = f"{uuid.uuid4().hex}.{ext}"
    try:
        _request("POST", name, data, "image/jpeg" if ext == "jpg" else f"image/{ext}")
    except OSError:
        raise ValueError("Image upload failed. Please try again.")
    return name

def delete(name):
    try:
        _request("DELETE", name)
    except OSError:
        pass  # a leftover file must not block deleting the record

def url(name):
    return f"{_base()}/public/uploads/{name}"
