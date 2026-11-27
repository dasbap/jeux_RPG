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


def compact_solo_receipts(connection):
    """Preserve live IDs/fingerprints/expiry while shrinking older solo caches."""
    rows = connection.execute("SELECT player_id,request_id,response FROM receipts")
    for player, request, response in rows:
        previous = decode_receipt(response)
        result = compact_receipt(previous)
        if result == previous:
            continue
        encoded = encode_receipt(result)
        if len(encoded) < len(response):
            connection.execute(
                "UPDATE receipts SET response=? WHERE player_id=? AND request_id=?",
                (encoded, player, request),
            )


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


def prune_receipts(connection, now):
    connection.execute(
        "DELETE FROM receipts WHERE (player_id,request_id) IN (SELECT player_id,request_id FROM receipt_expiry WHERE expires<=?)",
        (now,),
    )
    connection.execute("DELETE FROM receipt_expiry WHERE expires<=?", (now,))
