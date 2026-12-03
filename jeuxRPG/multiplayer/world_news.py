from copy import deepcopy


PUBLIC_EVENTS = ("raid_warning", "raid_start", "raid_end")


def _recent(reports, limit):
    unique = {report["id"]: report for report in reports}
    return sorted(unique.values(), key=lambda item: (item["at"], item["id"]))[-limit:]


def local_reports(state, town, limit):
    direct = [
        {**event, "received_at": event["at"]}
        for event in state["events"]
        if event["town"] == town and event["kind"] in PUBLIC_EVENTS
    ]
    imported = state.get("news", {}).get(town, [])
    return deepcopy(_recent([*imported, *direct], limit))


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
        {**report, "received_at": at}
        for report in cargo
        if report["town"] != town and report["id"] not in existing
    ]
    news[town] = _recent([*previous, *delivered], limit)
