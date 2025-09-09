import dash
from dash import Input, Output, State, MATCH
import pandas as pd
import numpy as np

from dashboard_app.options_store import (
    metric_options,
    metric_to_names,
    metric_name_to_columns,
)


def register_callbacks(app):
    """Registers all dropdown update callbacks with the app."""

    @app.callback(
        Output({"type": "metric-dropdown", "index": MATCH}, "options"),
        Input("start-event-selector", "value"),  # Harmless input that always exists
        prevent_initial_call=False,
    )
    def update_metric_options(_):
        print(f"update_metric_options was called")

        if not metric_options:
            print("❌ Metric options not initialized!")
        return metric_options

    @app.callback(
        Output({"type": "name-dropdown", "index": MATCH}, "options"),
        Input({"type": "metric-dropdown", "index": MATCH}, "value"),
    )
    def update_name_options(selected_metric):
        print(f"update_name_options was called")

        if not selected_metric:
            return []
        names = metric_to_names.get(selected_metric, [])
        print(f"DEBUG: Name options for metric '{selected_metric}': {names}")
        return [{"label": n, "value": n} for n in names]

    @app.callback(
        Output({"type": "column-dropdown", "index": MATCH}, "options"),
        Input({"type": "metric-dropdown", "index": MATCH}, "value"),
        Input({"type": "name-dropdown", "index": MATCH}, "value"),
    )
    def update_column_options(selected_metric, selected_names):
        print(f"update_column_options was called")

        if not selected_metric or not selected_names:
            return []

        # Get columns for each name
        all_cols = set()
        for name in selected_names:
            cols = metric_name_to_columns.get((selected_metric, name), [])
            all_cols.update(cols)

        valid_cols = sorted(all_cols)
        print(
            f"DEBUG: Column options for metric '{selected_metric}', names {selected_names}: {valid_cols}"
        )
        return [{"label": col, "value": col} for col in valid_cols]
