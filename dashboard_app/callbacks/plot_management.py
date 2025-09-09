from dash import Input, Output, State, ctx, ALL
import json
import uuid
from dashboard_app.components.plot_card import create_plot_card


def register_callbacks(app):
    @app.callback(
        Output("plots-container", "children", allow_duplicate=True),
        Input("add-plot-btn", "n_clicks"),
        State("plots-container", "children"),
        prevent_initial_call="initial_duplicate",
    )
    def manage_plots(add_clicks, children):
        # Logic from your original manage_plots callback for adding
        if children is None:
            children = []
        # Check if the callback was actually triggered by the add button
        if not ctx.triggered or ctx.triggered[0].get("prop_id", ".") == ".":
            return children

        triggered_id = ctx.triggered[0]["prop_id"].split(".")[0]
        if triggered_id == "add-plot-btn":
            new_idx = str(uuid.uuid4())
            new_card = create_plot_card(new_idx)
            children.append(new_card)
        return children

    @app.callback(
        Output("plots-container", "children", allow_duplicate=True),
        Input({"type": "remove-plot-btn", "index": ALL}, "n_clicks"),
        State("plots-container", "children"),
        prevent_initial_call=True,
    )
    def remove_plot(n_clicks_list, children):
        # Logic from your CORRECTED remove_plot callback
        if not children:
            return children

        if not ctx.triggered:
            return children

        # Get the n_clicks value of the triggered button
        triggered_n_clicks = ctx.triggered[0].get("value", 0)
        if triggered_n_clicks == 0:
            # Button was just added, not clicked
            return children

        # Get the ID of the button that was clicked
        triggered_id_str = ctx.triggered[0]["prop_id"].split(".")[0]

        try:
            # Safely parse the button's id dictionary

            triggered_id_dict = json.loads(triggered_id_str.replace("'", '"'))
            index_to_remove = triggered_id_dict.get("index")

            if index_to_remove is None:
                print(
                    "Warning: Could not determine index to remove (index missing from button id)."
                )
                return children

        except (json.JSONDecodeError, ValueError) as e:
            print(f"Error parsing triggered button ID: {e}")
            return children

        # Filter children: Keep cards whose container id does NOT match the index_to_remove
        new_children = [
            child
            for child in children
            if not (
                isinstance(child, dict)
                and child.get("type") == "Div"
                and isinstance(child.get("props"), dict)
                and isinstance(child["props"].get("id"), dict)
                and child["props"]["id"].get("type") == "plot-card-container"
                and child["props"]["id"].get("index") == index_to_remove
            )
        ]

        if len(new_children) == len(children):
            print(
                f"Warning: No plot card found with container index '{index_to_remove}' to remove."
            )

        return new_children
