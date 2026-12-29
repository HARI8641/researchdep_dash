import pandas as pd
from dash import Dash, Input, Output, dcc, html

from dnb_data import get_dnb_tracked_df

MILESTONES = [
    ("Topic", "topic_discussion", "topic_discussion_predicted"),
    ("SAC", "sac_approval", "sac_approval_predicted"),
    ("IEC", "iec_approval", "iec_approval_predicted"),
    ("Data Start", "data_collection_start", "data_collection_start_predicted"),
    ("Data End", "data_collection_end", "data_collection_end_predicted"),
    ("Analysis", "analysis_completion", "analysis_completion_predicted"),
    ("NB Sub", "submission_to_nb", "submission_to_nb_predicted"),
]


def _normalize_tracker_df(source_df: pd.DataFrame) -> pd.DataFrame:
    out = source_df.copy()

    for _, act_col, pred_col in MILESTONES:
        if act_col in out.columns:
            out[act_col] = pd.to_datetime(out[act_col], errors="coerce")
        if pred_col in out.columns:
            out[pred_col] = pd.to_datetime(out[pred_col], errors="coerce")

    if "dept" not in out.columns:
        out["dept"] = "Unknown"
    else:
        out["dept"] = out["dept"].fillna("Unknown").astype(str)

    if "course_type" not in out.columns:
        out["course_type"] = "Unknown"
    else:
        out["course_type"] = out["course_type"].fillna("Unknown").astype(str)

    if "name_of_the_candidate" not in out.columns:
        fallback = out["name"] if "name" in out.columns else "Unnamed"
        out["name_of_the_candidate"] = pd.Series(fallback, index=out.index).fillna("Unnamed").astype(str)
    else:
        out["name_of_the_candidate"] = out["name_of_the_candidate"].fillna("Unnamed").astype(str)

    return out


# Load cleaned and predicted dataset for direct imports
df = _normalize_tracker_df(get_dnb_tracked_df())


def build_sticky_header():
    return html.Div(
        style={
            "position": "sticky",
            "top": "0",
            "zIndex": "10",
            "backgroundColor": "#f8fafc",
            "border": "1px solid #e2e8f0",
            "borderRadius": "10px",
            "padding": "12px 18px",
            "marginBottom": "10px",
            "boxShadow": "0 2px 6px rgba(15, 23, 42, 0.06)",
            "display": "flex",
            "flexWrap": "wrap",
            "alignItems": "center",
            "gap": "16px",
        },
        children=[
            html.Div(
                "Candidate",
                style={
                    "minWidth": "210px",
                    "flex": "0 0 220px",
                    "fontSize": "0.8rem",
                    "fontWeight": "700",
                    "color": "#334155",
                    "textTransform": "uppercase",
                    "letterSpacing": "0.04em",
                },
            ),
            html.Div(
                style={"flex": "1", "overflowX": "auto"},
                children=[
                    html.Div(
                        style={"display": "flex", "alignItems": "center", "minWidth": "660px"},
                        children=[
                            html.Div(
                                short_label,
                                style={
                                    "flex": "1",
                                    "minWidth": "95px",
                                    "textAlign": "center",
                                    "fontSize": "1rem",
                                    "fontWeight": "700",
                                    "color": "#0b5ada",
                                },
                            )
                            for short_label, _, _ in MILESTONES
                        ],
                    )
                ],
            ),
        ],
    )


def build_tracker_row(row):
    nodes = []
    done_count = 0
    delayed_count = 0

    for i, (short_label, act_col, pred_col) in enumerate(MILESTONES):
        act = row.get(act_col, pd.NaT)
        pred = row.get(pred_col, pd.NaT)

        if pd.notna(act) and pd.notna(pred):
            done_count += 1
            diff = (act - pred).days
            if diff <= 0:
                color = "#16a34a"
                bg = "#16a34a"
                txt_color = "#ffffff"
                icon = "✓"
                sub = "On time" if diff == 0 else f"{abs(diff)}d early"
                line_color = "#16a34a"
            else:
                delayed_count += 1
                color = "#dc2626"
                bg = "#dc2626"
                txt_color = "#ffffff"
                icon = "!"
                sub = f"+{diff}d late"
                line_color = "#dc2626"
            date_line = f"{act.strftime('%d %b %y')}"
            tooltip = (
                f"{short_label} | Actual: {act.strftime('%d %b %Y')} | "
                f"Predicted: {pred.strftime('%d %b %Y')} ({sub})"
            )
        elif pd.isna(act) and pd.notna(pred):
            color = "#d97706"
            bg = "#fef3c7"
            txt_color = "#b45309"
            icon = "●"
            sub = "Pending"
            date_line = f"Due {pred.strftime('%d %b %y')}"
            line_color = "#cbd5e1"
            tooltip = f"{short_label} | Pending | Predicted: {pred.strftime('%d %b %Y')}"
        else:
            color = "#94a3b8"
            bg = "#f1f5f9"
            txt_color = "#64748b"
            icon = "–"
            sub = "No pred"
            date_line = act.strftime("%d %b %y") if pd.notna(act) else "—"
            line_color = "#e2e8f0"
            tooltip = f"{short_label} | No predicted date"

        left_line = html.Div(
            style={
                "flex": "1",
                "height": "4px",
                "backgroundColor": line_color if i > 0 else "transparent",
                "borderRadius": "2px",
            }
        )
        right_line = html.Div(
            style={
                "flex": "1",
                "height": "4px",
                "backgroundColor": "#cbd5e1" if i < len(MILESTONES) - 1 else "transparent",
                "borderRadius": "2px",
            }
        )

        step = html.Div(
            title=tooltip,
            style={
                "flex": "1",
                "minWidth": "95px",
                "display": "flex",
                "flexDirection": "column",
                "alignItems": "center",
                "textAlign": "center",
            },
            children=[
                html.Div(
                    style={"display": "flex", "alignItems": "center", "width": "100%"},
                    children=[
                        left_line,
                        html.Div(
                            icon,
                            style={
                                "width": "28px",
                                "height": "28px",
                                "borderRadius": "50%",
                                "backgroundColor": bg,
                                "border": f"2px solid {color}",
                                "color": txt_color,
                                "fontSize": "0.85rem",
                                "fontWeight": "700",
                                "display": "flex",
                                "alignItems": "center",
                                "justifyContent": "center",
                                "flexShrink": "0",
                                "boxShadow": "0 1px 4px rgba(0,0,0,0.08)",
                            },
                        ),
                        right_line,
                    ],
                ),
                html.Div(
                    sub,
                    style={
                        "fontSize": "0.74rem",
                        "fontWeight": "700",
                        "color": color,
                        "marginTop": "6px",
                    },
                ),
                html.Div(
                    date_line,
                    style={"fontSize": "0.68rem", "color": "#64748b", "marginTop": "1px"},
                ),
            ],
        )
        nodes.append(step)

    return html.Div(
        style={
            "backgroundColor": "#ffffff",
            "border": "1px solid #e2e8f0",
            "borderRadius": "12px",
            "padding": "16px 18px",
            "boxShadow": "0 2px 8px rgba(15, 23, 42, 0.04)",
            "display": "flex",
            "flexWrap": "wrap",
            "alignItems": "center",
            "gap": "16px",
        },
        children=[
            html.Div(
                style={"minWidth": "210px", "flex": "0 0 220px"},
                children=[
                    html.Div(
                        row["name_of_the_candidate"],
                        style={"fontWeight": "700", "fontSize": "1rem", "color": "#0f172a"},
                    ),
                    html.Div(
                        f"{row['dept']}  •  {row['course_type']}",
                        style={"fontSize": "0.8rem", "color": "#64748b", "marginTop": "2px"},
                    ),
                    html.Div(
                        style={"display": "flex", "gap": "8px", "marginTop": "8px", "flexWrap": "wrap"},
                        children=[
                            html.Span(
                                f"{done_count}/{len(MILESTONES)} Done",
                                style={
                                    "fontSize": "0.72rem",
                                    "fontWeight": "600",
                                    "padding": "2px 8px",
                                    "borderRadius": "999px",
                                    "backgroundColor": "#f1f5f9",
                                    "color": "#334155",
                                },
                            ),
                            html.Span(
                                f"{delayed_count} Delayed" if delayed_count > 0 else "On Track",
                                style={
                                    "fontSize": "0.72rem",
                                    "fontWeight": "600",
                                    "padding": "2px 8px",
                                    "borderRadius": "999px",
                                    "backgroundColor": "#fee2e2" if delayed_count > 0 else "#dcfce7",
                                    "color": "#b91c1c" if delayed_count > 0 else "#15803d",
                                },
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                style={"flex": "1", "overflowX": "auto", "paddingBottom": "4px"},
                children=[
                    html.Div(
                        style={"display": "flex", "alignItems": "flex-start", "minWidth": "660px"},
                        children=nodes,
                    )
                ],
            ),
        ],
    )


def build_tracker_layout(data: pd.DataFrame = df):
    tracker_data = _normalize_tracker_df(data)
    initial_rows = [build_tracker_row(row) for _, row in tracker_data.iterrows()]

    return html.Div(
        style={
            "fontFamily": "'Inter', 'Segoe UI', Roboto, Arial, sans-serif",
            "backgroundColor": "#f8fafc",
            "minHeight": "100vh",
            "padding": "clamp(14px, 2.5vw, 28px)",
            "boxSizing": "border-box",
        },
        children=[
            html.Div(
                style={"marginBottom": "16px"},
                children=[
                    html.H2(
                        "DNB Thesis Milestone Tracker",
                        style={
                            "margin": "0 0 4px 0",
                            "color": "#0f172a",
                            "fontSize": "clamp(1.3rem, 2vw, 1.75rem)",
                        },
                    ),
                    html.P(
                        "Track every candidate along their thesis journey. Hover over any circle for exact actual vs. predicted dates.",
                        style={"margin": 0, "color": "#64748b", "fontSize": "0.92rem"},
                    ),
                ],
            ),
            html.Div(
                style={
                    "display": "grid",
                    "gridTemplateColumns": "repeat(auto-fit, minmax(220px, 1fr))",
                    "gap": "14px",
                    "backgroundColor": "#ffffff",
                    "padding": "14px 16px",
                    "borderRadius": "12px",
                    "border": "1px solid #e2e8f0",
                    "marginBottom": "16px",
                },
                children=[
                    dcc.Dropdown(
                        id="dept-filter",
                        options=[{"label": d, "value": d} for d in sorted(tracker_data["dept"].unique())],
                        multi=True,
                        placeholder="All Departments",
                    ),
                    dcc.Dropdown(
                        id="course-filter",
                        options=[
                            {"label": c, "value": c}
                            for c in sorted(tracker_data["course_type"].unique())
                        ],
                        multi=True,
                        placeholder="All Course Types",
                    ),
                    dcc.Input(
                        id="search-candidate",
                        type="text",
                        placeholder="Search candidate name...",
                        style={
                            "padding": "7px 12px",
                            "border": "1px solid #cbd5e1",
                            "borderRadius": "4px",
                            "fontSize": "0.9rem",
                        },
                    ),
                ],
            ),
            html.Div(
                style={
                    "display": "flex",
                    "flexWrap": "wrap",
                    "gap": "18px",
                    "fontSize": "0.84rem",
                    "color": "#334155",
                    "marginBottom": "14px",
                    "paddingLeft": "4px",
                },
                children=[
                    html.Span([html.Span("✓ ", style={"color": "#16a34a", "fontWeight": "bold"}), "On Time / Early"]),
                    html.Span([html.Span("! ", style={"color": "#dc2626", "fontWeight": "bold"}), "Delayed"]),
                    html.Span([html.Span("● ", style={"color": "#d97706", "fontWeight": "bold"}), "Pending"]),
                    html.Span([html.Span("– ", style={"color": "#94a3b8", "fontWeight": "bold"}), "No Predicted Date"]),
                ],
            ),
            build_sticky_header(),
            html.Div(
                id="tracker-container",
                style={"display": "flex", "flexDirection": "column", "gap": "12px"},
                children=initial_rows
                or [
                    html.Div(
                        "No candidates available.",
                        style={"padding": "24px", "color": "#64748b", "textAlign": "center"},
                    )
                ],
            ),
        ],
    )


def register_tracker_callbacks(app: Dash, data: pd.DataFrame = df):
    tracker_data = _normalize_tracker_df(data)

    @app.callback(
        Output("tracker-container", "children"),
        Input("dept-filter", "value"),
        Input("course-filter", "value"),
        Input("search-candidate", "value"),
    )
    def update_tracker(depts, courses, search_text):
        dff = tracker_data.copy()
        if depts:
            dff = dff[dff["dept"].isin(depts)]
        if courses:
            dff = dff[dff["course_type"].isin(courses)]
        if search_text:
            dff = dff[
                dff["name_of_the_candidate"].str.contains(search_text, case=False, na=False)
            ]

        if dff.empty:
            return [
                html.Div(
                    "No candidates match the selected filters.",
                    style={"padding": "24px", "color": "#64748b", "textAlign": "center"},
                )
            ]

        return [build_tracker_row(row) for _, row in dff.iterrows()]


if __name__ == "__main__":
    standalone_app = Dash(__name__, url_base_pathname="/dashboard/")
    standalone_app.layout = build_tracker_layout(df)
    register_tracker_callbacks(standalone_app, df)
    standalone_app.run(jupyter_mode="external", debug=True)
