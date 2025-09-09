import dash
from dash import dcc, html, Input, Output, State, ctx, no_update, ALL, MATCH
import json
import datetime
import base64
import uuid

from dashboard_app.components.plot_card import create_plot_card
from dashboard_app.options_store import metric_name_to_columns


def is_plot_card(child):
    print(f"is_plot_card was called")

    return (
        isinstance(child, dict)
        and child.get("props", {}).get("id", {}).get("type") == "plot-card-container"
    )


def register_callbacks(app):
    print(f"register_callbacks was called")

    """Registers all state-related callbacks with the app."""

    @app.callback(
        [
            Output("download-state", "data"),
            Output("state-status", "children", allow_duplicate=True),
        ],
        Input("save-state-btn", "n_clicks"),
        [
            State("start-event-selector", "value"),
            State("end-event-selector", "value"),
            State("event-toggle", "value"),
            State({"type": "metric-dropdown", "index": ALL}, "value"),
            State({"type": "name-dropdown", "index": ALL}, "value"),
            State({"type": "column-dropdown", "index": ALL}, "value"),
        ],
        prevent_initial_call=True,
    )
    def save_state(
        n_clicks,
        start_event_id,
        end_event_id,
        enabled_events,
        metrics,
        names_list,
        columns,
    ):
        """Callback to save the current dashboard state."""
        print(f"save_state was called")

        if n_clicks > 0 and n_clicks is not None:
            plot_configs = []
            num_plots = len(metrics)
            for i in range(num_plots):
                plot_configs.append(
                    {
                        "metric": metrics[i],
                        "names": names_list[i] if names_list[i] else [],
                        "column": columns[i],
                    }
                )

            state_data = {
                "start_event_id": start_event_id,
                "end_event_id": end_event_id,
                "enabled_events": enabled_events,
                "plot_configs": plot_configs,
                "timestamp": datetime.datetime.now().isoformat(),
            }

            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"dashboard_state_{timestamp}.json"
            return (
                dcc.send_string(json.dumps(state_data, indent=2), filename),  # type: ignore
                "State saved successfully!",
            )
        return None, ""

    # Handle uploaded state file
    @app.callback(
        [
            Output("loaded-state-data-store", "data"),
            Output("start-event-selector", "value"),
            Output("end-event-selector", "value"),
            Output("event-toggle", "value"),
            Output("plots-container", "children"),
            Output("state-status", "children", allow_duplicate=True),
        ],
        Input("upload-state", "contents"),
        prevent_initial_call=True,
    )
    def load_state(contents):
        print(f"load_state was called")

        if contents is None:
            return None, no_update, no_update, no_update, no_update, ""

        try:
            content_type, content_string = contents.split(",")
            decoded = base64.b64decode(content_string)
            state_data = json.loads(decoded)

            start_event_id = state_data.get("start_event_id", "unfiltered")
            end_event_id = state_data.get("end_event_id", "unfiltered")
            enabled_events = state_data.get("enabled_events", [])
            plot_configs = state_data.get("plot_configs", [])

            # --- Rebuild Plots ---
            new_children = []
            for config in plot_configs:
                new_index = str(uuid.uuid4())
                new_card = create_plot_card(new_index)
                new_children.append(new_card)

            # Return state data + new layout
            return (
                state_data,
                start_event_id,
                end_event_id,
                enabled_events,
                new_children,
                "State loaded successfully!",
            )

        except Exception as e:
            print(f"Error in load_state callback: {e}")
            import traceback

            traceback.print_exc()
            return (
                None,
                no_update,
                no_update,
                no_update,
                no_update,
                "Error loading state",
            )

    @app.callback(
        Output({"type": "metric-dropdown", "index": ALL}, "value"),
        Input("plots-container", "children"),
        State("loaded-state-data-store", "data"),
        prevent_initial_call=True,
    )
    def restore_metric_values(children, state_data):
        print(f"restore_metric_values was called")

        if not state_data or not state_data.get("plot_configs"):
            return [no_update] * len(children) if children else []

        num_cards = sum(1 for c in children or [] if is_plot_card(c))
        configs = state_data["plot_configs"]
        metrics = [c["metric"] for c in configs]
        return (metrics + [None] * num_cards)[:num_cards]

    @app.callback(
        Output({"type": "name-dropdown", "index": ALL}, "value"),
        Input({"type": "metric-dropdown", "index": ALL}, "value"),
        Input(
            {"type": "name-dropdown", "index": ALL}, "options"
        ),  # ← Wait for options!
        State("loaded-state-data-store", "data"),
        prevent_initial_call=True,
    )
    def restore_name_values(metrics, name_options_list, state_data):
        print(f"restore_name_values was called")
        if not state_data or not state_data.get("plot_configs"):
            return [no_update] * len(metrics)

        configs = state_data["plot_configs"]
        num_cards = len(metrics)
        names_list = []

        for i in range(num_cards):
            if i >= len(configs):
                names_list.append([])
                continue

            config = configs[i]
            saved_names = config.get("names", [])
            metric = metrics[i]

            # Only restore names if:
            # 1. Metric matches
            # 2. Options are ready and contain the saved names
            if metric == config["metric"] and i < len(name_options_list):
                available_names = [opt["value"] for opt in name_options_list[i]]
                # Keep only saved names that are available
                valid_names = [n for n in saved_names if n in available_names]
                if valid_names:
                    names_list.append(valid_names)
                else:
                    names_list.append([])
            else:
                names_list.append([])

        print(f"🔁 Restoring names: {names_list}")
        return names_list

    @app.callback(
        Output({"type": "column-dropdown", "index": ALL}, "value"),
        Input({"type": "name-dropdown", "index": ALL}, "value"),
        State("loaded-state-data-store", "data"),
        prevent_initial_call=True,
    )
    def restore_column_values(names_list, state_data):
        print(f"\n🔧 restore_column_values was called")
        print(f"  names_list = {names_list}")
        print(f"  state_data keys: {list(state_data.keys()) if state_data else None}")

        if not state_data or not state_data.get("plot_configs"):
            print("  ❌ No valid state data")
            return [no_update] * len(names_list) if names_list else []

        configs = state_data["plot_configs"]
        print(f"  plot_configs = {configs}")

        num_cards = len(names_list)
        columns = []

        for i in range(num_cards):
            print(f"\n  🔹 Card {i}:")
            if i >= len(configs):
                print(f"    Index {i} >= len(configs)={len(configs)} → appending None")
                columns.append(None)
                continue

            config = configs[i]
            saved_column = config.get("column")
            saved_metric = config["metric"]
            names = names_list[i]

            print(
                f"    Saved: metric='{saved_metric}', names={names}, column='{saved_column}'"
            )

            if not saved_column:
                print("    ❌ No saved column")
                columns.append(None)
                continue

            if not names:
                print("    ❌ No names selected")
                columns.append(None)
                continue

            # Check if column exists for any (metric, name) pair
            valid = False
            reasons = []
            for name in names:
                key = (saved_metric, name)
                available = metric_name_to_columns.get(key, [])
                if saved_column in available:
                    valid = True
                    print(
                        f"    ✅ Found '{saved_column}' in metric_name_to_columns[{key}] = {available}"
                    )
                else:
                    reasons.append(f"missing '{saved_column}' in {key} → {available}")

            if valid:
                print(f"    ✅ Column '{saved_column}' is valid → appending")
                columns.append(saved_column)
            else:
                print(f"    ❌ Column '{saved_column}' not valid. Reasons: {reasons}")
                columns.append(None)

        print(f"\n✅ Final columns output: {columns}")
        return columns
