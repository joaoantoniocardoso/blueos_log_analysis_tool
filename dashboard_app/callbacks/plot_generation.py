import dash
from dash import Input, Output, State, MATCH
import plotly.graph_objs as go
import pandas as pd
import numpy as np


def register_callbacks(app):
    """Registers the main plotting callback with the app."""

    @app.callback(
        Output({"type": "plot", "index": MATCH}, "figure"),
        [
            Input("start-event-selector", "value"),
            Input("end-event-selector", "value"),
            Input("event-toggle", "value"),
            Input({"type": "metric-dropdown", "index": MATCH}, "value"),
            Input({"type": "name-dropdown", "index": MATCH}, "value"),
            Input({"type": "column-dropdown", "index": MATCH}, "value"),
        ],
        prevent_initial_call=True,
    )
    def update_plot(
        start_event_id, end_event_id, enabled_event_types, metric, names, y_col
    ):
        """Generates the plot figure for a single plot card."""

        # --- Access global data directly from the module namespace ---
        import dashboard_app.app_factory

        df = dashboard_app.app_factory.df_global
        all_events = dashboard_app.app_factory.all_events_global
        # --- End of accessing global data ---

        if (
            df is None
            or all_events is None
            or df.empty
            or not metric
            or not names
            or not y_col
        ):
            fig = go.Figure()
            fig.update_layout(
                title="Select metric, name(s), and column to plot",
                xaxis={"visible": False},
                yaxis={"visible": False},
                annotations=[
                    {
                        "text": "Awaiting selections...",
                        "x": 0.5,
                        "y": 0.5,
                        "showarrow": False,
                        "xref": "paper",
                        "yref": "paper",
                    }
                ],
            )
            return fig

        data_start = df.index.min() if not df.empty else pd.NaT
        data_end = df.index.max() if not df.empty else pd.NaT
        data_start_str = (
            data_start.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(data_start) else "N/A"
        )
        data_end_str = (
            data_end.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(data_end) else "N/A"
        )

        start_time = data_start
        end_time = data_end

        if start_event_id != "unfiltered":
            start_event = next(
                (e for e in all_events if e["id"] == start_event_id), None
            )
            if start_event:
                start_time = start_event["start"]
        if end_event_id != "unfiltered":
            end_event = next((e for e in all_events if e["id"] == end_event_id), None)
            if end_event:
                end_time = end_event.get("end") or end_event.get("start")

        filtered_df = df[(df["key"] == metric) & (df["name"].isin(names))].copy()

        if pd.notna(start_time):
            filtered_df = filtered_df[filtered_df.index >= start_time]
        if pd.notna(end_time):
            filtered_df = filtered_df[filtered_df.index <= end_time]

        if filtered_df.empty:
            fig = go.Figure()
            fig.update_layout(
                title="No data found for selected criteria",
                xaxis={"visible": False},
                yaxis={"visible": False},
                annotations=[
                    {
                        "text": "No matching data.",
                        "x": 0.5,
                        "y": 0.5,
                        "showarrow": False,
                        "xref": "paper",
                        "yref": "paper",
                    }
                ],
            )
            return fig

        fig = go.Figure()

        y_min = float("inf")
        y_max = float("-inf")

        for name in names:
            name_data = filtered_df[filtered_df["name"] == name]
            if name_data.empty or y_col not in name_data.columns:
                continue

            y_data = name_data[y_col]
            x_data = name_data.index

            # Filter out NaNs and prepare valid (x, y) pairs (keep timezone-aware)
            x_valid = []
            y_valid = []
            for x_val, y_val in zip(x_data, y_data):
                if pd.notna(y_val) and pd.notna(x_val):
                    x_valid.append(x_val)
                    y_valid.append(y_val)
                    # Update global y-axis range
                    y_min = min(y_min, y_val)
                    y_max = max(y_max, y_val)

            if not x_valid:
                continue

            # Compute threshold for gap detection
            if len(x_valid) >= 2:
                try:
                    seconds_list = [x.timestamp() for x in x_valid]
                    diffs = [
                        seconds_list[i] - seconds_list[i - 1]
                        for i in range(1, len(seconds_list))
                    ]

                    # Use median instead of mean to resist outliers
                    avg_interval = np.median(diffs)  # ← More robust than mean!

                    relative_threshold = 3 * avg_interval
                    absolute_threshold = 60

                    threshold = max(relative_threshold, absolute_threshold, 60)

                except Exception as e:
                    print(f"⚠️ Failed to compute time intervals for gap detection: {e}")
                    threshold = 60
            else:
                threshold = 60  # Even single points — use safe default

            # Build x_new, y_new with None inserted at large gaps
            x_new, y_new = [], []
            if x_valid:
                x_new.append(x_valid[0])
                y_new.append(y_valid[0])

                for i in range(1, len(x_valid)):
                    try:
                        gap = x_valid[i].timestamp() - x_valid[i - 1].timestamp()
                    except Exception as e:
                        print(f"⚠️ Failed to compute gap at index {i}: {e}")
                        gap = threshold + 1  # Assume large gap on error

                    if gap > threshold:
                        x_new.append(None)
                        y_new.append(None)

                    x_new.append(x_valid[i])
                    y_new.append(y_valid[i])

            # Convert x_new to ISO strings for Plotly (with None preserved)
            x_plot = [x.isoformat() if x is not None else None for x in x_new]

            fig.add_trace(
                go.Scatter(
                    x=x_plot,
                    y=y_new,
                    mode="lines+markers",
                    name=f"{metric} - {name} ({y_col})",
                    hovertemplate="<b>Time</b>: %{x}<br>"
                    + f"<b>{y_col}</b>: %{{y}}<br>"
                    + f"<b>Name</b>: {name}<extra></extra>",
                )
            )

        if enabled_event_types and all_events:
            shapes = []
            annotations = []

            # Current plot's visible time range
            plot_start = start_time if pd.notna(start_time) else data_start
            plot_end = end_time if pd.notna(end_time) else data_end

            # Collect valid events that overlap with view
            visible_events = []

            for event in all_events:
                event_type = event.get("type", "unknown")
                if event_type not in enabled_event_types:
                    continue

                event_start = event["start"]
                event_end = event.get("end")

                # Ensure timezone-aware
                if event_start.tzinfo is None:
                    event_start = event_start.tz_localize("UTC")
                if event_end is not None and event_end.tzinfo is None:
                    event_end = event_end.tz_localize("UTC")

                # Clamp to visible window
                region_start = max(event_start, plot_start)
                region_end = event_end if event_end is not None else plot_end
                region_end = min(region_end, plot_end)

                if region_start >= region_end:
                    continue  # No overlap

                # Extract meaningful label
                if event_type == "blueos_core_startup":
                    label = event.get("image", "BlueOS")
                elif event_type == "mavlink_router_startup":
                    label = event.get("router_type", event.get("command", "Router"))
                else:
                    label = event.get(
                        "label_short", event.get("label", event_type.title())
                    )

                # Determine color
                color_map = {
                    "blueos_core_startup": "LightBlue",
                    "mavlink_router_startup": "LightGreen",
                    "session": "Khaki",
                }
                fillcolor = color_map.get(event_type, "LightSalmon")

                visible_events.append(
                    {
                        "start": region_start,
                        "end": region_end,
                        "label": label,
                        "color": fillcolor,
                        "type": event_type,
                    }
                )

            if not visible_events:
                fig.update_layout(shapes=shapes, annotations=annotations)
            else:
                # Sort events by start time for consistent stacking
                visible_events.sort(key=lambda x: x["start"])

                # Get Y-axis bounds from filtered data
                y_min_plot = filtered_df[y_col].min() if not filtered_df.empty else 0
                y_max_plot = filtered_df[y_col].max() if not filtered_df.empty else 1
                if y_min_plot == y_max_plot:
                    y_min_plot -= 0.5
                    y_max_plot += 0.5

                # Total height available for annotations
                total_height = y_max_plot - y_min_plot
                band_height = total_height * 0.08  # Each band takes ~8% of Y range
                base_y = y_max_plot + total_height * 0.02  # Start slightly above plot

                # Add one shape + annotation per event, stacked vertically
                for idx, ev in enumerate(visible_events):
                    y0 = base_y - idx * band_height
                    y1 = y0 - band_height * 0.9  # Slight gap between bands

                    # Background shaded band
                    shapes.append(
                        dict(
                            type="rect",
                            x0=ev["start"],
                            x1=ev["end"],
                            xref="x",
                            y0=y0,
                            y1=y1,
                            yref="y",
                            fillcolor=ev["color"],
                            opacity=0.4,
                            layer="below",
                            line=dict(width=1, color=ev["color"]),
                        )
                    )

                    # Annotation (text label)
                    annotations.append(
                        dict(
                            x=ev["start"],
                            y=y1 + (y0 - y1) * 0.1,  # Near bottom of band
                            xref="x",
                            yref="y",
                            text=ev["label"],
                            showarrow=False,
                            xanchor="left",
                            yanchor="bottom",
                            font=dict(size=9, color="darkslategray"),
                            bgcolor="rgba(255,255,255,0.7)",
                            bordercolor=ev["color"],
                            borderwidth=1,
                            standoff=5,
                        )
                    )

                fig.update_layout(shapes=shapes, annotations=annotations)

        fig.update_layout(
            title=f"{metric} - {', '.join(names)} ({y_col})",
            xaxis_title="Timestamp (UTC)",
            yaxis_title=y_col,
            hovermode="closest",
            legend_title_text="Series",
        )

        return fig
