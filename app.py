import argparse
import os
import pandas as pd
import numpy as np
from config import Config


def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Linux2rest System Dashboard")
    parser.add_argument(
        "--logdir",
        type=str,
        default=Config.DEFAULT_SYSTEM_LOGS_DIR,
        help="Path to the system_logs parent folder (e.g., ./data/tony)",
    )
    parser.add_argument(
        "--state",
        type=str,
        default=None,
        help="Path to a .json dashboard state file to load on startup",
    )
    return parser.parse_args()


def validate_directories(args):
    """Validate required directories exist and return paths."""
    linux2rest_dir = os.path.join(args.logdir, "linux2rest")
    bootstrap_dir = os.path.join(args.logdir, "bootstrap")
    ardupilot_dir = os.path.join(args.logdir, "ardupilot-manager")

    if not os.path.exists(linux2rest_dir):
        print(f"Error: linux2rest folder not found at {linux2rest_dir}")
        return None, None, None

    return linux2rest_dir, bootstrap_dir, ardupilot_dir


def build_patterns(linux2rest_dir, bootstrap_dir, ardupilot_dir):
    """Build glob patterns for log files."""
    return (
        os.path.join(linux2rest_dir, Config.LINUX2REST_PATTERN),
        os.path.join(bootstrap_dir, Config.BOOTSTRAP_PATTERN),
        os.path.join(ardupilot_dir, Config.ARDUPILOT_PATTERN),
    )


def load_and_validate_data(linux2rest_pattern):
    """Load and validate the main DataFrame."""
    from data_loader import load_linux2rest_logs

    print(f"Loading metric logs from: {linux2rest_pattern}")
    df_local = load_linux2rest_logs(linux2rest_pattern)
    print("Loaded DataFrame shape:", df_local.shape)

    if df_local.empty or "key" not in df_local.columns:
        print("No log data found or no valid log files. Exiting.")
        return None

    # Sanitize column names
    df_local.columns = [c.replace("-", "_") for c in df_local.columns]

    # Add derived metrics
    df_local = add_derived_metrics(df_local)

    return df_local


def add_derived_metrics(df):
    """Add computed metrics to the DataFrame."""
    if "ram_used_kB" in df.columns and "ram_total_kB" in df.columns:
        try:
            df["ram_used_kB"] = pd.to_numeric(df["ram_used_kB"], errors="coerce")
            df["ram_total_kB"] = pd.to_numeric(df["ram_total_kB"], errors="coerce")
            df["ram_used_percent"] = np.where(
                df["ram_total_kB"] > 0,
                (df["ram_used_kB"] / df["ram_total_kB"]) * 100,
                np.nan,
            )
        except Exception as e:
            print(f"Warning: Could not calculate 'ram_used_percent': {e}")
    return df


def parse_all_events(bootstrap_pattern, ardupilot_pattern):
    """Parse all event types and return a combined list."""
    from log_parser import parse_bootstrap_logs, parse_mavlink_router_logs

    all_events = []

    # Parse BlueOS events
    if os.path.exists(os.path.dirname(bootstrap_pattern)):
        print(f"Parsing BlueOS start events from: {bootstrap_pattern}")
        blueos_events = parse_bootstrap_logs(bootstrap_pattern)
        all_events.extend(blueos_events)
        print(f"Found {len(blueos_events)} BlueOS start events.")
    else:
        print(f"Bootstrap folder not found.")

    # Parse MAVLink router events
    if os.path.exists(os.path.dirname(ardupilot_pattern)):
        print(f"Parsing MAVLink router start events from: {ardupilot_pattern}")
        mavlink_events = parse_mavlink_router_logs(ardupilot_pattern)
        all_events.extend(mavlink_events)
        print(f"Found {len(mavlink_events)} MAVLink router start events.")
    else:
        print(f"ArduPilot manager folder not found.")

    return all_events


def assign_event_end_times(all_events, max_time):
    """Assign end times to events by type: next event's start or max_time."""
    if not all_events:
        return

    if max_time.tz is None:
        max_time = max_time.tz_localize("UTC")

    events_by_type = {}
    for event in all_events:
        events_by_type.setdefault(event["type"], []).append(event)

    for event_type, events_list in events_by_type.items():
        events_list.sort(key=lambda x: x["start"])
        for i in range(len(events_list)):
            events_list[i]["end"] = (
                events_list[i + 1]["start"] if i < len(events_list) - 1 else max_time
            )
        # Final fallback
        for event in events_list:
            if "end" not in event or event["end"] is None:
                event["end"] = event["start"]


def print_event_summary(all_events, df):
    """Print a formatted summary of detected events."""
    print(f"📈 Log data range: {df.index.min()} to {df.index.max()}")
    if not all_events:
        print("📭 No events found.")
        return

    print("📊 Detected Events:")
    for i, event in enumerate(all_events):
        start_str = event["start"].strftime("%Y-%m-%d %H:%M:%S")
        end_str = (
            event["end"].strftime("%Y-%m-%d %H:%M:%S")
            if pd.notna(event.get("end"))
            else "N/A"
        )
        event_type = event.get("type", "unknown")
        if event_type == "blueos_core_startup":
            print(f"  🔵 Event {i}: {start_str} → {end_str} | {event['image']}")
        elif event_type == "mavlink_router_startup":
            print(f"  📡 Event {i}: {start_str} → {end_str} | {event['router_type']}")
        else:
            print(
                f"  🟠 Event {i}: {start_str} → {end_str} | {event.get('label', 'Unknown')}"
            )


def main():
    args = parse_arguments()

    # Validate directories
    linux2rest_dir, bootstrap_dir, ardupilot_dir = validate_directories(args)
    if linux2rest_dir is None:
        return

    # Build patterns
    linux2rest_pattern, bootstrap_pattern, ardupilot_pattern = build_patterns(
        linux2rest_dir, bootstrap_dir, ardupilot_dir
    )

    # Load and validate data
    df_local = load_and_validate_data(linux2rest_pattern)
    if df_local is None:
        return

    # Parse events
    all_events = parse_all_events(bootstrap_pattern, ardupilot_pattern)
    all_events.sort(key=lambda x: x["start"])

    # Assign end times
    if all_events and not df_local.empty:
        max_time = df_local.index.max()
        assign_event_end_times(all_events, max_time)
        print("✅ Event end times assigned by type.")

    # Print summary
    print_event_summary(all_events, df_local)

    # Create and run app
    from dashboard_app.app_factory import create_app

    app, _, _ = create_app(df_local, all_events, args.state)
    print("Dash is running on http://127.0.0.1:8050/")
    app.run(debug=True)


if __name__ == "__main__":
    main()
