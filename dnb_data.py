import pandas as pd
import polars as pl

from data import build_combined_df

DATE_COLS = [
    "date_of_joining",
    "topic_discussion",
    "sac",
    "iec",
    "kobo",
    "last_entered",
    "data_analysis",
    "manuscript_review",
    "submission",
    "result",
    "deadline",
]

DATE_FORMATS = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%y/%m/%d",
    "%y-%m-%d",
    "%d/%m/%y",
    "%d-%m-%y",
]

DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S%.f",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S%.f",
    "%Y-%m-%dT%H:%M:%S",
    "%d/%m/%Y %H:%M:%S",
]

MILESTONE_OFFSETS_DAYS = {
    "topic_discussion": 56,            # +8 weeks
    "protocol_submission": 84,         # +4 weeks
    "sac_approval": 105,               # +3 weeks
    "iec_approval": 154,               # +7 weeks
    "data_collection_start": 210,      # +8 weeks
    "data_collection_end": 504,        # +42 weeks
    "data_given_for_analysis": 504,    # +0 weeks
    "analysis_completion": 546,        # +6 weeks
    "final_thesis_writing": 574,       # +4 weeks
    "submitted_to_research_dept": 616, # +6 weeks
    "approved_by_research_dept": 630,  # +2 weeks
    "submission_to_nb": 742,           # +16 weeks
    "soft_copy_submission": 749,       # +1 week
}

COLUMN_ALIASES = {
    "sac": "sac_approval",
    "iec": "iec_approval",
    "kobo": "data_collection_start",
    "last_entered": "data_collection_end",
    "data_analysis": "analysis_completion",
    "submission": "submission_to_nb",
}


def parse_messy_date(col_name: str) -> pl.Expr:
    cleaned = pl.col(col_name).cast(pl.String).str.strip_chars()
    candidates = [
        *(cleaned.str.to_datetime(fmt, strict=False).dt.date() for fmt in DATETIME_FORMATS),
        *(cleaned.str.to_date(fmt, strict=False) for fmt in DATE_FORMATS),
        cleaned.str.slice(0, 10).str.to_date("%Y-%m-%d", strict=False),
    ]
    return pl.coalesce(candidates).alias(col_name)


def get_dnb_tracked_df() -> pd.DataFrame:
    dnb_df, _sheets_by_name = build_combined_df()

    # -------------------------------------------------------------------------
    # 1. POLARS CLEANING & FEATURE ENGINEERING
    # -------------------------------------------------------------------------
    if "yrs" in dnb_df.columns and "course_type" not in dnb_df.columns:
        dnb_df = dnb_df.with_columns(
            pl.when(pl.col("yrs") == 2)
            .then(pl.lit("Secondary"))
            .when(pl.col("yrs") >= 3)
            .then(pl.lit("Primary"))
            .otherwise(None)
            .alias("course_type")
        )

    schema = dnb_df.schema
    exprs = []

    for c in DATE_COLS:
        if c not in schema:
            continue

        dtype = schema[c]
        if dtype == pl.Date:
            continue
        if isinstance(dtype, pl.Datetime):
            exprs.append(pl.col(c).dt.date())
        elif dtype == pl.String:
            exprs.append(parse_messy_date(c))
        else:
            exprs.append(
                pl.col(c)
                .cast(pl.String)
                .str.strip_chars()
                .str.to_date("%Y-%m-%d", strict=False)
            )

    if exprs:
        dnb_df = dnb_df.with_columns(exprs)

    cols_to_drop = ["s_no", "source_sheet"]
    existing_drop_cols = [c for c in cols_to_drop if c in dnb_df.columns]
    if existing_drop_cols:
        dnb_df = dnb_df.drop(existing_drop_cols)

    if {"deadline", "date_of_joining"}.issubset(dnb_df.columns):
        dnb_df = dnb_df.with_columns(
            (
                pl.col("deadline").cast(pl.Date) - pl.col("date_of_joining").cast(pl.Date)
            )
            .dt.total_days()
            .alias("window_period")
        )

    # -------------------------------------------------------------------------
    # 2. MILESTONE OFFSETS & PREDICTION (POLARS -> PANDAS)
    # -------------------------------------------------------------------------
    rename_map = {
        old: new
        for old, new in COLUMN_ALIASES.items()
        if old in dnb_df.columns and new not in dnb_df.columns
    }
    if rename_map:
        dnb_df = dnb_df.rename(mapping=rename_map)

    milestones = list(MILESTONE_OFFSETS_DAYS.keys())

    if "course_years" not in dnb_df.columns:
        if "yrs" in dnb_df.columns:
            dnb_df = dnb_df.with_columns(
                pl.when(pl.col("yrs") == 2)
                .then(2)
                .when(pl.col("yrs") >= 3)
                .then(3)
                .otherwise(3)
                .cast(pl.Int64)
                .alias("course_years")
            )
        else:
            course_col = next(
                (
                    c
                    for c in ["course_type", "course", "program", "course_duration"]
                    if c in dnb_df.columns
                ),
                None,
            )
            if course_col is not None:
                s = (
                    pl.col(course_col)
                    .cast(pl.String)
                    .str.to_lowercase()
                    .str.strip_chars()
                    .fill_null("")
                )
                is_two_year = s.str.contains(r"secondary|post\s*diploma|2[\s\-]*year|^2$")
                dnb_df = dnb_df.with_columns(
                    pl.when(is_two_year).then(2).otherwise(3).cast(pl.Int64).alias("course_years")
                )
            else:
                dnb_df = dnb_df.with_columns(pl.lit(3).cast(pl.Int64).alias("course_years"))

    df = dnb_df.to_pandas()

    tracked_date_cols = [c for c in ["date_of_joining"] + milestones if c in df.columns]
    for col in tracked_date_cols:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    if "date_of_joining" not in df.columns:
        df["date_of_joining"] = pd.NaT

    for stage, offset_days in MILESTONE_OFFSETS_DAYS.items():
        df[f"{stage}_predicted"] = df["date_of_joining"] + pd.to_timedelta(offset_days, unit="D")

    id_cols = [
        c
        for c in ["trainee_id", "name_of_the_candidate", "name", "course_years", "date_of_joining"]
        if c in df.columns
    ]
    ordered_cols = list(id_cols)
    for stage in milestones:
        if stage in df.columns:
            ordered_cols.append(stage)
        ordered_cols.append(f"{stage}_predicted")

    extra_cols = [c for c in df.columns if c not in ordered_cols]
    return df[ordered_cols + extra_cols]


if __name__ == "__main__":
    pd.set_option("display.max_columns", None)
    dnb_tracked_df = get_dnb_tracked_df()
    print(dnb_tracked_df.head())
