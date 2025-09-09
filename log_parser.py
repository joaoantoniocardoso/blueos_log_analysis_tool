import re
import pandas as pd
import json
import gzip
import glob
from datetime import timezone


# Patterns
LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d+Z) +INFO +[^ ]+ +[^ ]+ +[^ ]+: +(?P<key>[^:]+): (?P<json>.+)$"
)
BOOTSTRAP_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) \| INFO .*? - core \((?P<image>[^\)]+)\) started$"
)
MAVLINK_ROUTER_PATTERN = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) \| DEBUG .*? - Calling router using following command: '(?P<command>[^']+)'.$"
)


def flatten_dict(d, prefix=""):
    if not isinstance(d, dict):
        return {}
    flat = {}
    for k, v in d.items():
        if isinstance(v, dict):
            flat.update(flatten_dict(v, prefix + k + "_"))
        else:
            flat[prefix + k] = v
    return flat


def resolve_service_names(df: pd.DataFrame) -> pd.DataFrame:
    """
    Identifies true service workers and assigns clean, unified names.
    - Merges variants of same service
    - Normalizes naming scheme
    - Preserves all leaf processes
    - DEBUG MODE: Added verbose logging
    """
    print("✅ resolve_service_names() was called")
    if "system-process" not in df["key"].unique():
        return df

    proc_rows = df[df["key"] == "system-process"]
    if proc_rows.empty:
        return df

    resolved_rows = []
    dropped_entries = []

    # Truly transient tools — safe to drop
    TRANSIENT_NAMES = {
        "pgrep",
        "lsof",
        "timeout",
        "nmap",
        "ping",
        "cat",
        "ls",
        "ps",
        "dhclient",
        "dhcpcd",
    }

    # Known system services (normalize to canonical name)
    KNOWN_SERVICES = {
        "nginx": "nginx",
        "ttyd": "ttyd",
        "iperf3": "iperf3",
        "dnsmasq": "dnsmasq",
        "hostapd": "hostapd",
        "zenohd": "zenohd",
        "filebrowser": "filebrowser",
        "blueos-recorder": "blueos-recorder",
        "linux2rest": "linux2rest",
        "mavlink2rest": "mavlink2rest",
        "mavlink-routerd": "mavlink-routerd",
        "ardupilot_navigator": "ardupilot_manager",
    }

    print("\n🔍 Starting to process system-process rows...")
    print(f"📊 Total input: {len(proc_rows)} entries")

    seen_service_names = set()

    for ts, row in proc_rows.iterrows():
        raw = row.get("raw")
        if not isinstance(raw, dict):
            dropped_entries.append({"ts": ts, "reason": "no_raw_dict"})
            continue

        try:
            pid = int(raw["pid"])
            name = str(raw["name"])
            command = raw.get("command") or []
            if not isinstance(command, list):
                command = [str(command)] if command is not None else []
        except Exception:
            dropped_entries.append({"ts": ts, "reason": "parse_failed"})
            continue

        cmd_parts = [
            str(c).strip() for c in command if c is not None and str(c).strip()
        ]
        cmd_str = " ".join(cmd_parts)

        service_name = None

        # Case 1: ANY main.py under /services/<name>
        for arg in command:
            arg_str = str(arg)
            match = re.search(r"/services/([^/]+)/.+main\.py", arg_str)
            if match:
                svc = match.group(1).replace("-", "_")
                service_name = f"service:{svc}"
                print(
                    f"🎯 PID {pid:>4} | main.py match → '{service_name}' from: {arg_str}"
                )
                break

        # Case 2: ANY other script under /services/<name>
        if not service_name:
            for arg in command:
                arg_str = str(arg)
                match = re.search(r"/services/([^/]+)/", arg_str)
                if match:
                    svc = match.group(1).replace("-", "_")
                    service_name = f"service:{svc}"
                    print(
                        f"📁 PID {pid:>4} | script match → '{service_name}' from: {arg_str}"
                    )
                    break

        # Case 3: Known system binaries
        if not service_name:
            exe = raw.get("executable_path", "")
            if isinstance(exe, str) and exe.strip():
                exe_base = exe.split("/")[-1]
                if exe_base in KNOWN_SERVICES:
                    service_name = KNOWN_SERVICES[exe_base]
                    print(
                        f"⚡ PID {pid:>4} | KNOWN binary → '{service_name}' ({exe_base})"
                    )

        # Case 4: Command contains a known service binary
        if not service_name:
            for token in cmd_parts:
                base = token.split("/")[-1].split()[0]
                if base in KNOWN_SERVICES:
                    service_name = KNOWN_SERVICES[base]
                    print(
                        f"⚡ PID {pid:>4} | KNOWN in cmd → '{service_name}' from: {token}"
                    )
                    break

        # Case 5: Fallback — long-running process not matched
        if not service_name:
            if name in TRANSIENT_NAMES:
                dropped_entries.append(
                    {
                        "ts": ts,
                        "pid": pid,
                        "name": name,
                        "cmd": cmd_str,
                        "reason": "transient_tool",
                    }
                )
                print(f"🗑️  PID {pid:>4} | DROPPED (transient): {name} | {cmd_str}")
                continue

            # Normalize fallbacks
            if name == "python3":
                for c in cmd_parts:
                    if "services" in c:
                        match = re.search(r"/services/([^/]+)", c)
                        if match:
                            svc = match.group(1).replace("-", "_")
                            service_name = f"service:{svc}"
                            print(
                                f"🐍 PID {pid:>4} | python3 fallback → '{service_name}' from: {c}"
                            )
                            break
            if not service_name:
                base_name = (raw.get("executable_path") or "").split("/")[-1] or name
                canonical = KNOWN_SERVICES.get(base_name, None)
                service_name = canonical or f"service:{base_name.replace('-', '_')}"
                print(
                    f"❓ PID {pid:>4} | FINAL fallback → '{service_name}' (from: {base_name})"
                )

        # Final normalization
        if (
            service_name.startswith("service:")
            or service_name in KNOWN_SERVICES.values()
        ):
            flat_raw = flatten_dict(raw)
            flat_raw["key"] = "system-process"
            flat_raw["name"] = service_name
            flat_raw["service_role"] = "primary"
            flat_raw["original_pid"] = pid
            resolved_rows.append((ts, flat_raw))
            seen_service_names.add(service_name)
        else:
            dropped_entries.append(
                {
                    "ts": ts,
                    "pid": pid,
                    "name": name,
                    "cmd": cmd_str,
                    "reason": "invalid_normalized_name",
                }
            )
            print(
                f"❌ PID {pid:>4} | INVALID name → '{service_name}' | {name} | {cmd_str}"
            )

    print(f"\n🔍 FINAL RESOLUTION REPORT")
    print(f"  Input entries: {len(proc_rows)}")
    print(f"  Resolved: {len(resolved_rows)} ({len(resolved_rows)/len(proc_rows):.1%})")

    from collections import Counter

    reasons = Counter(item.get("reason", "unknown") for item in dropped_entries)
    print(f"\n📉 Drop Reasons:")
    for r, c in reasons.most_common():
        print(f"  {c:6d} × {r}")

    print(f"\n📋 Unique resolved service names ({len(seen_service_names)}):")
    for name in sorted(seen_service_names):
        print(f"  • {name}")

    if not resolved_rows:
        print("⚠️ No services resolved!")
        return df

    # Build output
    resolved_df = pd.DataFrame([r[1] for r in resolved_rows])
    resolved_df.index = pd.DatetimeIndex([r[0] for r in resolved_rows], tz="UTC")

    non_proc_df = df[df["key"] != "system-process"]
    combined_df = pd.concat([non_proc_df, resolved_df]).sort_index()

    print(f"🎯 Final shape: {combined_df.shape}")
    return combined_df


def parse_log_file(filepath):
    """Parses a single linux2rest metric log file."""
    rows = []
    open_func = gzip.open if filepath.endswith(".gz") else open
    mode = "rt" if filepath.endswith(".gz") else "r"

    try:
        with open_func(filepath, mode) as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                m = LOG_PATTERN.match(line)
                if not m:
                    continue
                ts = pd.to_datetime(m.group("timestamp"), utc=True)
                key = m.group("key").strip()
                json_data = m.group("json").strip()
                try:
                    data = json.loads(json_data)
                except json.JSONDecodeError:
                    continue

                if isinstance(data, list):
                    for entry in data:
                        if isinstance(entry, dict):
                            if key == "system-process":
                                rows.append((ts, {"key": key, "raw": entry}))
                            else:
                                flat_entry = flatten_dict(entry)
                                flat_entry["key"] = key
                                rows.append((ts, flat_entry))
                        else:
                            rows.append((ts, {"key": key, "value": entry}))
                elif isinstance(data, dict):
                    if key == "system-process":
                        rows.append((ts, {"key": key, "raw": data}))
                    else:
                        flat_entry = flatten_dict(data)
                        flat_entry["key"] = key
                        rows.append((ts, flat_entry))
                else:
                    rows.append((ts, {"key": key, "value": data}))
    except Exception as e:
        print(f"Error: {e}")
        return pd.DataFrame()

    if not rows:
        return pd.DataFrame()

    timestamps, data = zip(*rows)
    df = pd.DataFrame(data)
    df.index = pd.to_datetime(timestamps, utc=True)
    df.index.name = "timestamp"
    return df.sort_index()


def parse_bootstrap_logs(bootstrap_pattern):
    events = []
    for filepath in sorted(glob.glob(bootstrap_pattern)):
        with (
            gzip.open(filepath, "rt") if filepath.endswith(".gz") else open(filepath)
        ) as f:
            for line in f:
                m = BOOTSTRAP_PATTERN.match(line)
                if m:
                    ts = pd.to_datetime(
                        m.group("timestamp"), format="%Y-%m-%d %H:%M:%S.%f", utc=True
                    )
                    events.append((ts, m.group("image")))
    events.sort(key=lambda x: x[0])
    return [
        {
            "id": f"blueos_{start.strftime('%Y%m%d_%H%M%S_%f')}",
            "start": start,
            "end": events[i + 1][0] if i + 1 < len(events) else None,
            "image": image,
            "label": f"{image} @ {start}",
            "label_short": f"🔵 {image}",
            "type": "blueos_core_startup",
        }
        for i, (start, image) in enumerate(events)
    ]


def parse_mavlink_router_logs(ardupilot_pattern):
    events = []
    for filepath in sorted(glob.glob(ardupilot_pattern, recursive=True)):
        with (
            gzip.open(filepath, "rt") if filepath.endswith(".gz") else open(filepath)
        ) as f:
            for line in f:
                m = MAVLINK_ROUTER_PATTERN.match(line)
                if m:
                    ts = pd.to_datetime(
                        m.group("timestamp"), format="%Y-%m-%d %H:%M:%S.%f", utc=True
                    )
                    events.append((ts, "mavlink-router", m.group("command")))
    events.sort(key=lambda x: x[0])
    return [
        {
            "id": f"mavlink_{start.strftime('%Y%m%d_%H%M%S_%f')}",
            "start": start,
            "end": events[i + 1][0] if i + 1 < len(events) else None,
            "router_type": typ,
            "command": cmd,
            "label": f"Router ({typ}) @ {start}",
            "label_short": "📡 Router",
            "type": "mavlink_router_startup",
        }
        for i, (start, typ, cmd) in enumerate(events)
    ]
