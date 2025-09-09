from dash import html, dcc


def create_plot_card(index_str):
    """Creates the layout for a single plot card."""
    return html.Div(
        [
            html.Div(
                [
                    html.Details(
                        [
                            html.Summary(
                                "Configure Plot",
                                style={
                                    "fontWeight": "bold",
                                    "cursor": "pointer",
                                    "padding": "5px",
                                    "backgroundColor": "#f1f1f1",
                                    "borderRadius": "5px",
                                    "marginBottom": "10px",
                                },
                            ),
                            html.Div(
                                [
                                    html.Label(
                                        "Metric:",
                                        style={
                                            "display": "block",
                                            "fontWeight": "bold",
                                        },
                                    ),
                                    dcc.Dropdown(
                                        id={
                                            "type": "metric-dropdown",
                                            "index": index_str,
                                        },
                                        options=[],
                                        placeholder="Select metric",
                                        style={"width": "100%", "marginBottom": "10px"},
                                    ),
                                    html.Label(
                                        "Name:",
                                        style={
                                            "display": "block",
                                            "fontWeight": "bold",
                                        },
                                    ),
                                    dcc.Dropdown(
                                        id={
                                            "type": "name-dropdown",
                                            "index": index_str,
                                        },
                                        options=[],
                                        placeholder="Select name(s)",
                                        multi=True,
                                        style={"width": "100%", "marginBottom": "10px"},
                                    ),
                                    html.Label(
                                        "Column:",
                                        style={
                                            "display": "block",
                                            "fontWeight": "bold",
                                        },
                                    ),
                                    dcc.Dropdown(
                                        id={
                                            "type": "column-dropdown",
                                            "index": index_str,
                                        },
                                        options=[],
                                        placeholder="Select data column",
                                        style={"width": "100%", "marginBottom": "10px"},
                                    ),
                                    html.Div(
                                        html.Button(
                                            "✕ Remove Plot",
                                            id={
                                                "type": "remove-plot-btn",
                                                "index": index_str,
                                            },
                                            n_clicks=0,
                                            style={
                                                "padding": "5px 10px",
                                                "backgroundColor": "#dc3545",
                                                "color": "white",
                                                "border": "none",
                                                "borderRadius": "3px",
                                                "cursor": "pointer",
                                                "fontSize": "14px",
                                            },
                                        ),
                                        style={
                                            "textAlign": "right",
                                            "marginBottom": "15px",
                                            "marginTop": "10px",
                                        },
                                    ),
                                ],
                                style={
                                    "padding": "10px",
                                    "border": "1px solid #ddd",
                                    "borderRadius": "5px",
                                },
                            ),
                        ],
                        open=(index_str == "0"),
                    ),
                    dcc.Graph(
                        id={"type": "plot", "index": index_str},
                        style={"height": "400px"},
                    ),
                ],
                style={
                    "border": "1px solid gray",
                    "padding": "15px",
                    "borderRadius": "10px",
                    "marginBottom": "20px",
                    "backgroundColor": "white",
                },
            ),
        ],
        id={
            "type": "plot-card-container",
            "index": index_str,
        },  # Add ID for easy removal
        style={"marginBottom": "20px"},  # Add margin for spacing
    )
