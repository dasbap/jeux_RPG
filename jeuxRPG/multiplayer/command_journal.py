import base64
import json
import zlib

RETENTION_SECONDS = 900


def compact_receipt(result):
    """Keep the original acknowledgement and metadata, without a world snapshot."""
    session = result.get("session") if isinstance(result, dict) else None
    if not isinstance(session, dict) or "id" not in session:
        return result
    return {
        **result,
        "session": {
            **{
                key: session[key]
                for key in ("id", "state", "revision", "owner", "me")
                if key in session
            },
            "acknowledged": True,
        },
    }


def encode_receipt(result):
    raw = json.dumps(result, separators=(",", ":")).encode()
    if len(raw) <= 4096:
        return raw.decode()
    encoded = "zlib:" + base64.b64encode(zlib.compress(raw)).decode()
    return encoded if len(encoded) < len(raw) else raw.decode()


def decode_receipt(value):
    if not value.startswith("zlib:"):
        return json.loads(value)
    decompressor = zlib.decompressobj()
    raw = decompressor.decompress(
        base64.b64decode(value[5:], validate=True), 8 * 1024 * 1024
    )
    if not decompressor.eof:
        raise ValueError("receipt too large or incomplete")
    return json.loads(raw)


