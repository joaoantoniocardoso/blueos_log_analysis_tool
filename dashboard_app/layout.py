import dash
from dash import dcc, html
import uuid
from dashboard_app.components.plot_card import create_plot_card  # Import component


def create_layout(all_events):
    """Creates the main app layout."""
    # --- Event Dropdown Options ---
    event_options = [{"label": "Unfiltered (Full Data Range)", "value": "unfiltered"}]
    if all_events:
        for event in all_events:
            event_options.append({"label": event["label"], "value": event["id"]})
    else:
        event_options.append({"label": "No events found", "value": "none"})

    # --- Event Type Toggle Options ---
    event_types = set(event.get("type", "unknown") for event in all_events)
    event_type_labels = {
        "blueos_core_startup": "BlueOS Core Startup Events",
        "mavlink_router_startup": "MAVLink Router Startup Events",
        # Add more labels as needed
    }
    event_type_options = []
    for event_type in event_types:
        label = event_type_labels.get(
            event_type, f"{event_type.replace('_', ' ').title()} Events"
        )
        event_type_options.append({"label": label, "value": event_type})

    # --- Main Layout ---
    return html.Div(
        [
            dcc.Store(id="loaded-state-data-store", data=None),
            html.H1(
                "Linux2rest System Dashboard",
                style={"textAlign": "center", "marginBottom": "20px"},
            ),
            # State Management Section
            html.Div(
                [
                    html.Div(
                        [
                            html.Label(
                                "Save/Load State:",
                                style={"fontWeight": "bold", "marginBottom": "5px"},
                            ),
                            html.Div(
                                [
                                    html.Button(
                                        "Save State",
                                        id="save-state-btn",
                                        n_clicks=0,
                                        style={
                                            "marginRight": "10px",
                                            "padding": "5px 10px",
                                            "backgroundColor": "#28a745",
                                            "color": "white",
                                            "border": "none",
                                            "borderRadius": "3px",
                                            "cursor": "pointer",
                                        },
                                    ),
                                    dcc.Upload(
                                        id="upload-state",
                                        children=html.Button(
                                            "Load State",
                                            style={
                                                "padding": "5px 10px",
                                                "backgroundColor": "#007bff",
                                                "color": "white",
                                                "border": "none",
                                                "borderRadius": "3px",
                                                "cursor": "pointer",
                                            },
                                        ),
                                        multiple=False,
                                        accept=".json",
                                    ),
                                    html.Div(
                                        id="state-status",
                                        style={
                                            "marginLeft": "10px",
                                            "fontSize": "0.9em",
                                            "color": "#28a745",
                                        },
                                    ),
                                    dcc.Download(id="download-state"),
                                ],
                                style={"display": "flex", "alignItems": "center"},
                            ),
                        ],
                        style={"padding": "0 20px", "marginBottom": "15px"},
                    )
                ]
            ),
            # Event Selection Section
            html.Div(
                [
                    html.Div(
                        [
                            html.Label(
                                "Start Event:",
                                style={"fontWeight": "bold", "marginBottom": "5px"},
                            ),
                            dcc.Dropdown(
                                id="start-event-selector",
                                options=event_options,
                                value="unfiltered",
                                clearable=False,
                                style={"width": "100%", "marginBottom": "15px"},
                            ),
                        ],
                        style={"flex": "1", "padding": "0 10px"},
                    ),
                    html.Div(
                        [
                            html.Label(
                                "End Event:",
                                style={"fontWeight": "bold", "marginBottom": "5px"},
                            ),
                            dcc.Dropdown(
                                id="end-event-selector",
                                options=event_options,
                                value="unfiltered",
                                clearable=False,
                                style={"width": "100%", "marginBottom": "15px"},
                            ),
                        ],
                        style={"flex": "1", "padding": "0 10px"},
                    ),
                ],
                style={"display": "flex", "padding": "0 20px", "marginBottom": "10px"},
            ),
            # Event Toggle Section
            html.Div(
                [
                    html.Label(
                        "Show Events:",
                        style={
                            "fontWeight": "bold",
                            "marginBottom": "5px",
                            "textAlign": "center",
                        },
                    ),
                    html.Div(
                        [
                            dcc.Checklist(
                                id="event-toggle",
                                options=event_type_options,
                                value=list(event_types),
                                inline=True,
                                style={
                                    "display": "flex",
                                    "justifyContent": "center",
                                    "gap": "20px",
                                },
                                labelStyle={"display": "flex", "alignItems": "center"},
                            )
                        ],
                        style={"padding": "0 20px", "marginBottom": "10px"},
                    ),
                ]
            ),
            # Time Range Display (Triggered by event selectors)
            html.Div(
                id="time-range-display",
                style={
                    "fontSize": "0.9em",
                    "color": "#555",
                    "marginBottom": "10px",
                    "textAlign": "center",
                },
            ),
            # Plots Container (Initial plot added)
            html.Div(
                id="plots-container", children=[create_plot_card(str(uuid.uuid4()))]
            ),
            # Add Plot Button
            html.Div(
                [
                    html.Button(
                        "Add Plot",
                        id="add-plot-btn",
                        n_clicks=0,
                        style={
                            "position": "fixed",
                            "bottom": "20px",
                            "right": "20px",
                            "zIndex": "1000",
                            "backgroundColor": "#007bff",
                            "color": "white",
                            "border": "none",
                            "padding": "10px 20px",
                            "borderRadius": "30px",
                            "boxShadow": "0 2px 5px rgba(0,0,0,0.2)",
                            "fontSize": "16px",
                        },
                    )
                ]
            ),
        ],
        style={"backgroundColor": "#f8f9fa", "minHeight": "100vh"},
    )
