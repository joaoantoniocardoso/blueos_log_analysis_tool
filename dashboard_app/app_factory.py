import dash
from dashboard_app.layout import create_layout


def create_app(df, all_events, initial_state_path=None):
    """Factory function to create the Dash app."""
    app = dash.Dash(__name__, suppress_callback_exceptions=True)
    app.title = "Linux2rest System Dashboard"

    # Set global variables for callbacks to access
    # In a more advanced refactor, you might use a State object or Flask's g object
    global df_global, all_events_global
    df_global = df
    all_events_global = all_events

    # ✅ Initialize static metric options
    from dashboard_app.options_store import initialize_options

    initialize_options(df)

    app.layout = create_layout(all_events_global)

    # Register callbacks from modules
    # Pass the app instance so callbacks can be attached
    import dashboard_app.callbacks.state_callbacks as state_callbacks
    import dashboard_app.callbacks.plot_management as plot_management
    import dashboard_app.callbacks.dropdown_updates as dropdown_updates
    import dashboard_app.callbacks.plot_generation as plot_generation

    state_callbacks.register_callbacks(app)
    plot_management.register_callbacks(app)
    dropdown_updates.register_callbacks(app)
    plot_generation.register_callbacks(app)

    # Note: Initial state loading logic needs careful handling.
    # The original code tried to manipulate the layout directly.
    # In Dash, this is usually done by triggering a callback or using clientside callbacks.
    # For now, we rely on the `populate_plot_from_state` callback to handle loaded states.
    # If you need to apply state on initial load differently, that logic would go here
    # or be handled by a dedicated initialization callback triggered by the app itself.

    return app, df_global, all_events_global  # Return for potential use in app.py
