def run(inputs, materials):
    blocked = {"report": {"status": "blocked"}}
    packet = inputs["packet"]
    # A record in K0's JSON domain has a non-text value with a leading brace.
    if packet == str(packet) or not str(packet).startswith("{"):
        return blocked
    if packet.keys() != {"n", "seeds", "env", "base", "final"}:
        return blocked
    if packet["n"] != 1024 or str(packet["n"]) != "1024":
        return blocked

    base = packet["base"]
    final = packet["final"]
    for controller in [base, final]:
        if controller == str(controller) or not str(controller).startswith("{"):
            return blocked
        if controller.keys() != {"policy", "standard", "thick"}:
            return blocked
        for pen in ["standard", "thick"]:
            row = controller[pen]
            if row == str(row) or not str(row).startswith("{"):
                return blocked
            if row.keys() != {"safe", "pass"}:
                return blocked
            for bits in row.values():
                if bits != str(bits) or len(bits) != 1024 or bits.strip("01"):
                    return blocked
            for i in range(1024):
                if row["pass"][i] > row["safe"][i]:
                    return blocked
    for value in [packet["seeds"], packet["env"], base["policy"], final["policy"]]:
        if value != str(value) or len(value) != 64 or value.strip("0123456789abcdef"):
            return blocked
    if base["policy"] == final["policy"] and base != final:
        return blocked

    report = {"status": "ok"}
    for pen in ["standard", "thick", "both"]:
        report[pen] = {}
        for metric in ["safe", "pass"]:
            counts = {"retained": 0, "gained": 0, "lost": 0, "failed": 0}
            for i in range(1024):
                if pen == "both":
                    old = base["standard"][metric][i] == base["thick"][metric][i] == "1"
                    new = final["standard"][metric][i] == final["thick"][metric][i] == "1"
                else:
                    old = base[pen][metric][i] == "1"
                    new = final[pen][metric][i] == "1"
                if old:
                    outcome = "retained" if new else "lost"
                else:
                    outcome = "gained" if new else "failed"
                counts[outcome] += 1
            counts["initial"] = counts["retained"] + counts["lost"]
            counts["final"] = counts["retained"] + counts["gained"]
            report[pen][metric] = counts
    for metric in ["safe", "pass"]:
        paired = report["both"][metric]["final"]
        report["near_" + metric] = paired >= 1014
        report["all_" + metric] = paired == 1024
    return {"report": report}
