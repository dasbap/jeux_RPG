from .simulation_copy import clone_simulation_tree

EVENT_FORMAT_VERSION = 1


PUBLIC_EVENTS = ("raid_warning", "raid_start", "raid_end")
REPORT_SOURCES = ("adventurer", "bard", "caravan", "world")
REPORT_CONFIDENCE = ("observed", "reported", "rumour")


def _recent(reports, limit):
    unique = {}
    for report in reports:
        unique.setdefault(report["id"], report)
    return sorted(unique.values(), key=lambda item: (item["at"], item["id"]))[-limit:]


def local_reports(state, town, limit):
    direct = [
        {
            **event,
            "received_at": event["at"],
            "confidence": "observed",
            "source": "world",
            "audience": "public",
        }
        for event in state["events"]
        if event["town"] == town and event["kind"] in PUBLIC_EVENTS
    ]
    imported = [
        report
        for report in state.get("news", {}).get(town, [])
        if report.get("audience") == "public"
    ]
    return clone_simulation_tree(_recent([*imported, *direct], limit))


def publish(state, town, report):
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("id"), str)
        or not report["id"]
        or type(report.get("at")) not in (int, float)
        or report["at"] < 0
        or report.get("town") != town
        or not isinstance(report.get("message"), str)
        or not report["message"].strip()
        or report.get("source") not in REPORT_SOURCES
        or report.get("confidence", "reported") not in REPORT_CONFIDENCE
        or report.get("audience", "public") != "public"
    ):
        raise ValueError("Rapport public invalide.")
    item = {
        "id": report["id"],
        "at": report["at"],
        "kind": report.get("kind", "story"),
        "town": town,
        "origin": town,
        "received_at": report.get("received_at", report["at"]),
        "message": report["message"].strip(),
        "source": report["source"],
        "confidence": report.get("confidence", "reported"),
        "audience": "public",
    }
    news = state.setdefault("news", {})
    news[town] = _recent([*news.get(town, []), item], 100)
    return clone_simulation_tree(item)


def relay_depart(state, carrier, source, limit):
    if carrier not in {"adventurer", "bard"}:
        raise ValueError("Relais de nouvelles inconnu.")
    state.setdefault("news_cargo", {})[carrier] = {
        "source": source,
        "reports": local_reports(state, source, limit),
    }


def relay_arrive(state, carrier, destination, at, limit):
    cargo = state.get("news_cargo", {}).pop(carrier, None)
    if not cargo:
        return []
    existing = {report["id"] for report in local_reports(state, destination, limit)}
    delivered = [
        {
            **report,
            "received_at": at,
            "carrier": carrier,
            "origin": report.get("town", cargo["source"]),
        }
        for report in cargo["reports"]
        if report.get("town") != destination and report["id"] not in existing
    ]
    news = state.setdefault("news", {})
    news[destination] = _recent([*news.get(destination, []), *delivered], limit)
    return clone_simulation_tree(delivered)


def bard_tell(state, town, at, limit):
    reports = local_reports(state, town, limit)
    existing = {report["id"] for report in reports}
    told = []
    for report in reports:
        if (
            report.get("source") == "bard"
            or report.get("audience") != "public"
            or f"bard:{report['id']}" in existing
        ):
            continue
        told.append(
            publish(
                state,
                town,
                {
                    "id": f"bard:{report['id']}",
                    "at": at,
                    "town": town,
                    "kind": "song",
                    "message": report["message"],
                    "source": "bard",
                    "confidence": "rumour"
                    if report.get("confidence") == "rumour"
                    else "reported",
                },
            )
        )
    return told


def depart(state, limit):
    merchant = state["merchant"]
    merchant["news_cargo"] = local_reports(state, merchant["town"], limit)


def arrive(state, town, at, limit):
    cargo = state["merchant"].pop("news_cargo", [])
    if not cargo:
        return
    news = state.setdefault("news", {})
    previous = news.get(town, [])
    existing = {report["id"] for report in local_reports(state, town, limit)}
    delivered = [
        {
            **report,
            "received_at": at,
            "carrier": "caravan",
            "origin": report.get("town", state["merchant"]["town"]),
        }
        for report in cargo
        if report["town"] != town and report["id"] not in existing
    ]
    news[town] = _recent([*previous, *delivered], limit)
