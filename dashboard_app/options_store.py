from typing import Dict, List
import pandas as pd

"""
Central store for precomputed dropdown options.
Initialized at app startup.
"""

# [{"label": "system-cpu", "value": "system-cpu"}, ...]
metric_options: List[dict] = []

# {metric: [name1, name2, ...]}
metric_to_names: Dict[str, List[str]] = {}

# {(metric, name): [col1, col2, ...]}
metric_name_to_columns: Dict[tuple, List[str]] = {}


def initialize_options(df):
    """Precompute all name and column options from the full dataset."""
    from collections import defaultdict
    import pandas as pd
    import numpy as np

    print("initialize_options was called")

    # Clear existing
    metric_to_names.clear()
    metric_name_to_columns.clear()
    metric_options.clear()

    if df is None or df.empty or "key" not in df.columns:
        print("⚠️ Failed to initialize metric options: invalid DataFrame")
        return

    # Build metric options
    unique_keys = sorted(df["key"].dropna().unique())
    metric_options.extend(
        [{"label": str(key), "value": str(key)} for key in unique_keys]
    )
    print(f"✅ Initialized metric options: {unique_keys}")

    # Populate per-metric names and columns
    for metric in unique_keys:
        sub_df = df[df["key"] == metric]
        if "name" in sub_df.columns and sub_df["name"].notna().any():
            names = sorted(sub_df["name"].dropna().astype(str).unique())
            metric_to_names[metric] = names
            for name in names:
                data = sub_df[sub_df["name"] == name]
                excluded = {
                    "timestamp",
                    "key",
                    "name",
                    "event_type",
                    "event_id",
                    "raw",
                    "service_role",
                }
                cols = [
                    col
                    for col in data.columns
                    if col not in excluded
                    and pd.api.types.is_numeric_dtype(data[col])
                    and data[col].notna().any()
                ]
                metric_name_to_columns[(metric, name)] = sorted(cols)
        else:
            # Handle metrics without 'name'
            metric_to_names[metric] = [""]
            excluded = {"timestamp", "key", "event_type", "event_id", "raw"}
            cols = [
                col
                for col in sub_df.columns
                if col not in excluded
                and pd.api.types.is_numeric_dtype(sub_df[col])
                and sub_df[col].notna().any()
            ]
            metric_name_to_columns[(metric, "")] = sorted(cols)

    print("✅ Initialized dropdown options:")
    for metric, names in metric_to_names.items():
        print(f"  {metric}: names={names}")
        for name in names:
            cols = metric_name_to_columns.get((metric, name), [])
            print(f"    {name}: {cols}")
