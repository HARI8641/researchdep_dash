import importlib
import logging
import re
from typing import Iterable

import pandas as pd
import polars as pl
import gsheet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Sheet names (case-insensitive) to drop BEFORE concat
EXCLUDE_SHEETS: set[str] = {
    "Overall"
}
EXCLUDE_CONTAINS: bool = True  # Set False for exact sheet-name matching only


def normalize_sheet_name(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).lower().strip())


def clean_col_name(col: str) -> str:
    """Strip, lowercase, and replace spaces/special characters with underscores."""
    cleaned = str(col).strip().lower()
    cleaned = re.sub(r"\W+", "_", cleaned)  # replace spaces & non-alphanumeric chars
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or "unnamed"


def clean_and_dedupe_columns(
    df: pl.DataFrame,
    *,
    drop_duplicate_cols: bool = False,
) -> pl.DataFrame:
    """Clean column names and resolve any duplicate names created by cleaning."""
    seen: dict[str, int] = {}
    new_cols: list[str] = []
    keep_indices: list[int] = []

    for idx, col in enumerate(df.columns):
        base = clean_col_name(col)
        if base in seen:
            if drop_duplicate_cols:
                logger.warning("Dropping duplicate column after cleaning: '%s' -> '%s'", col, base)
                continue
            seen[base] += 1
            new_name = f"{base}_{seen[base]}"
        else:
            seen[base] = 0
            new_name = base

        new_cols.append(new_name)
        keep_indices.append(idx)

    if drop_duplicate_cols:
        df = df[:, keep_indices]
    df.columns = new_cols
    return df


def should_exclude_sheet(
    name: str,
    excluded: Iterable[str],
    *,
    contains: bool = True,
) -> bool:
    norm_name = normalize_sheet_name(name)
    targets = [normalize_sheet_name(s) for s in excluded if str(s).strip()]
    if not targets:
        return False
    if contains:
        return any(t in norm_name for t in targets)
    return norm_name in set(targets)


def to_polars_safe(df: pd.DataFrame) -> pl.DataFrame:
    if df.empty:
        return pl.DataFrame({str(col): [] for col in df.columns})
    data = {
        str(col): [None if pd.isna(v) else v for v in df[col].tolist()]
        for col in df.columns
    }
    return pl.DataFrame(data, strict=False)


def exclude_sheets_df(
    df: pl.DataFrame,
    sheets: Iterable[str],
    *,
    contains: bool = True,
    source_col: str = "source_sheet",
) -> pl.DataFrame:
    """Optional downstream helper to drop sheets from an already-concatenated DataFrame."""
    if df.is_empty() or source_col not in df.columns:
        return df
    targets = [normalize_sheet_name(s) for s in sheets if str(s).strip()]
    if not targets:
        return df

    norm_col = (
        pl.col(source_col)
        .cast(pl.Utf8)
        .str.to_lowercase()
        .str.strip_chars()
        .fill_null("")
    )
    if contains:
        pattern = "|".join(re.escape(t) for t in targets)
        mask = norm_col.str.contains(pattern, literal=False)
    else:
        mask = norm_col.is_in(targets)
    return df.filter(~mask)


def build_combined_df(
    exclude_sheets: Iterable[str] = EXCLUDE_SHEETS,
    *,
    contains: bool = EXCLUDE_CONTAINS,
    keep_source_sheet: bool = True,
    drop_duplicate_cols: bool = False,
    drop_duplicate_rows: bool = True,
    reload_gsheet: bool = False,
) -> tuple[pl.DataFrame, dict[str, pl.DataFrame]]:
    if reload_gsheet:
        importlib.reload(gsheet)

    raw_sheets: dict[str, pd.DataFrame] = gsheet.load_sheets_as_dfs()
    if not raw_sheets:
        logger.warning("No sheets returned from gsheet.load_sheets_as_dfs().")
        return pl.DataFrame(), {}

    kept_dfs: dict[str, pl.DataFrame] = {}
    to_concat: list[pl.DataFrame] = []
    skipped: list[str] = []

    for sheet_name, pdf in raw_sheets.items():
        if should_exclude_sheet(sheet_name, exclude_sheets, contains=contains):
            skipped.append(sheet_name)
            continue

        clean_key = re.sub(r"\W|^(?=\d)", "_", normalize_sheet_name(sheet_name)).strip("_") or "sheet"
        pl_df = to_polars_safe(pdf)

        # Clean column names (strip, lower, replace) before concat
        pl_df = clean_and_dedupe_columns(pl_df, drop_duplicate_cols=drop_duplicate_cols)

        # Avoid column collision if a sheet already has a `source_sheet` column
        if keep_source_sheet:
            if "source_sheet" in pl_df.columns:
                pl_df = pl_df.rename({"source_sheet": "sheet_source_raw"})
            pl_df = pl_df.with_columns(pl.lit(sheet_name).alias("source_sheet"))

        kept_dfs[clean_key] = pl_df
        to_concat.append(pl_df)

    logger.info("Excluded before concat (%d): %s", len(skipped), skipped)
    logger.info("Included for concat (%d): %s", len(kept_dfs), list(kept_dfs.keys()))

    if not to_concat:
        logger.warning("All sheets were excluded; returning empty DataFrame.")
        return pl.DataFrame(), kept_dfs

    dnb_df = pl.concat(to_concat, how="diagonal_relaxed", rechunk=True)

    # Remove duplicate rows across concatenated sheets
    if drop_duplicate_rows:
        before_rows = dnb_df.height
        # Exclude `source_sheet` from duplicate check so identical rows from different sheets are deduplicated
        dedupe_subset = (
            [c for c in dnb_df.columns if c != "source_sheet"]
            if keep_source_sheet
            else None
        )
        dnb_df = dnb_df.unique(subset=dedupe_subset, maintain_order=True)
        logger.info("Dropped %d duplicate rows after concat.", before_rows - dnb_df.height)

    logger.info("Combined shape: %s", dnb_df.shape)
    return dnb_df, kept_dfs


if __name__ == "__main__":
    dnb_df, sheets_by_name = build_combined_df(
        exclude_sheets=EXCLUDE_SHEETS,
        contains=EXCLUDE_CONTAINS,
        keep_source_sheet=True,
        drop_duplicate_cols=False,  # Set True to drop duplicate columns within the same sheet instead of renaming
        drop_duplicate_rows=True,   # Deduplicate rows after concat
        reload_gsheet=False,
    )

    # Optional downstream drop + final cleanup:
    # dnb_df = exclude_sheets_df(dnb_df, ["archive_2025"], contains=False)
    # dnb_df = dnb_df.drop("source_sheet")
