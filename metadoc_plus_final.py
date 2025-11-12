# metadoc_plus_v3.py
"""
MetaDoc+ v3
Full-featured Streamlit app for analysts.
Save as: metadoc_plus_v3.py
Run:
    streamlit run metadoc_plus_v3.py

Dependencies:
    pip install streamlit pandas numpy matplotlib openpyxl
"""

import streamlit as st
import pandas as pd
import numpy as np
import io
import matplotlib.pyplot as plt
from datetime import datetime

# -----------------------
# Basic setup
# -----------------------
st.set_page_config(page_title="MetaDoc+ v3", layout="wide")

# Backward compatibility for rerun
if not hasattr(st, "rerun"):
    st.rerun = st.experimental_rerun

# -----------------------
# Session state defaults
# -----------------------
defaults = {
    "df": None,
    "orig_df": None,
    "df_merged": None,
    "history": [],
    "redo_stack": [],
    "actions_log": [],
    "metadata": pd.DataFrame(columns=["Column", "Detected Type", "Suggested Type", "Issue", "Confidence"]),
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# -----------------------
# Utility functions
# -----------------------
def push_history(action_desc: str):
    """Save snapshot for undo and record action."""
    if st.session_state.df is not None:
        st.session_state.history.append(st.session_state.df.copy())
        st.session_state.redo_stack.clear()
        st.session_state.actions_log.append(f"{datetime.now().isoformat()} - {action_desc}")

def undo():
    if st.session_state.history:
        st.session_state.redo_stack.append(st.session_state.df.copy())
        st.session_state.df = st.session_state.history.pop()
        st.session_state.actions_log.append(f"{datetime.now().isoformat()} - UNDO")
    else:
        st.warning("Nothing to undo.")

def redo():
    if st.session_state.redo_stack:
        st.session_state.history.append(st.session_state.df.copy())
        st.session_state.df = st.session_state.redo_stack.pop()
        st.session_state.actions_log.append(f"{datetime.now().isoformat()} - REDO")
    else:
        st.warning("Nothing to redo.")

def sample_for_display(df: pd.DataFrame, max_rows: int = 5000):
    """Return a sample or head for faster visuals on large datasets."""
    n = df.shape[0]
    if n > max_rows:
        st.info(f"Dataset large ({n} rows). Sampling {max_rows} rows for visuals.")
        return df.sample(n=max_rows, random_state=42)
    return df

def infer_column_type(series: pd.Series):
    """Infer suggested type for a series."""
    s = series.dropna().astype(str).head(300)
    if s.shape[0] == 0:
        return "unknown"
    # datetime heuristic
    dt_ok = 0
    for v in s:
        try:
            pd.to_datetime(v, errors="raise")
            dt_ok += 1
        except Exception:
            pass
    if dt_ok / len(s) >= 0.9:
        return "datetime"
    # numeric heuristic
    num_ok = 0
    int_like = True
    for v in s:
        try:
            f = float(v)
            num_ok += 1
            if not float(v).is_integer():
                int_like = False
        except Exception:
            int_like = False
    if num_ok / len(s) >= 0.9:
        return "integer" if int_like else "float"
    # categorical vs string
    if s.nunique() < max(5, len(s) * 0.3):
        return "categorical"
    return "string"

def build_quality_report(df: pd.DataFrame):
    rows = []
    for col in df.columns:
        detected = str(df[col].dtype)
        suggested = infer_column_type(df[col])
        issue = ""
        if suggested == "datetime" and "datetime" not in detected:
            issue = "String looks like datetime"
        elif suggested in ("integer", "float") and not np.issubdtype(df[col].dtype, np.number):
            issue = "Numeric-like text detected"
        elif suggested == "categorical" and df[col].nunique() > 50:
            issue = "Many categories (maybe id/continuous)"
        elif suggested == "string" and np.issubdtype(df[col].dtype, np.number):
            issue = "Numeric type but has anomalies"
        confidence = "High" if issue else "OK"
        rows.append({
            "Column": col,
            "Detected Type": detected,
            "Suggested Type": suggested,
            "Issue": issue or "None",
            "Confidence": confidence
        })
    return pd.DataFrame(rows)

def df_to_bytes(df: pd.DataFrame, fmt: str, metadata_df: pd.DataFrame = None):
    if fmt == "csv":
        return df.to_csv(index=False).encode("utf-8"), "metadoc_output.csv"
    elif fmt == "json":
        return df.to_json(orient="records", date_format="iso").encode("utf-8"), "metadoc_output.json"
    elif fmt == "excel":
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Data")
            if metadata_df is not None and not metadata_df.empty:
                metadata_df.to_excel(writer, index=False, sheet_name="Metadata")
        return output.getvalue(), "metadoc_output.xlsx"
    else:
        raise ValueError("Unknown format")

# -----------------------
# Sidebar navigation
# -----------------------
st.sidebar.title("MetaDoc+ v3")
page = st.sidebar.radio(
    "Module",
    ["Upload & Profile", "Data Operations", "Merge Datasets", "Metadata", "Export", "Logs"],
    key="nav_v3"
)

if st.sidebar.button("Reset Session", key="reset_session_v3"):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    st.rerun()

# -----------------------
# Upload & Profile
# -----------------------
if page == "Upload & Profile":
    st.header("Upload & Profile")
    uploaded = st.file_uploader("Upload CSV or Excel (primary dataset)", type=["csv", "xls", "xlsx"], key="upload_primary")
    if uploaded:
        try:
            if uploaded.name.lower().endswith(".csv"):
                df = pd.read_csv(uploaded)
            else:
                df = pd.read_excel(uploaded)
            st.session_state.df = df.copy()
            st.session_state.orig_df = df.copy()
            st.session_state.actions_log.append(f"{datetime.now().isoformat()} - Uploaded {uploaded.name}")
            # build quality report
            st.session_state.metadata = build_quality_report(st.session_state.df)
            st.success(f"Loaded {uploaded.name} ({df.shape[0]} rows, {df.shape[1]} cols)")
        except Exception as e:
            st.error(f"Failed to load file: {e}")

    if st.session_state.df is not None:
        df = st.session_state.df
        st.subheader("Preview (first 10 rows)")
        st.dataframe(df.head(10), use_container_width=True)

        st.subheader("Auto Data Quality Report")
        st.dataframe(st.session_state.metadata, use_container_width=True)

        st.subheader("Quick Visuals")
        c1, c2 = st.columns(2)
        with c1:
            st.text("Missing values heatmap")
            sample = sample_for_display(df)
            fig, ax = plt.subplots(figsize=(6, max(3, 0.1*len(df.columns))))
            ax.imshow(sample.isna().astype(int).T, aspect="auto", interpolation="none")
            ax.set_yticks(range(len(df.columns)))
            ax.set_yticklabels(df.columns)
            ax.set_xticks([])
            st.pyplot(fig)
        with c2:
            st.text("Column types count")
            counts = pd.Series([str(x) for x in df.dtypes]).value_counts()
            fig2, ax2 = plt.subplots()
            ax2.bar(counts.index.astype(str), counts.values)
            plt.xticks(rotation=45)
            st.pyplot(fig2)

# -----------------------
# Merge Datasets
# -----------------------
if page == "Merge Datasets":
    st.header("Merge / Join Two Datasets")
    st.write("Upload a second dataset to merge with the primary dataset currently in session.")
    if st.session_state.df is None:
        st.info("Upload the primary dataset first in Upload & Profile.")
    else:
        df_left = st.session_state.df
        upload2 = st.file_uploader("Upload CSV or Excel (secondary dataset)", type=["csv", "xls", "xlsx"], key="upload_secondary")
        if upload2:
            try:
                if upload2.name.lower().endswith(".csv"):
                    df_right = pd.read_csv(upload2)
                else:
                    df_right = pd.read_excel(upload2)
                st.success(f"Loaded {upload2.name} ({df_right.shape[0]} rows, {df_right.shape[1]} cols)")
                st.subheader("Secondary preview")
                st.dataframe(df_right.head(5), use_container_width=True)

                left_key = st.selectbox("Select key column from primary (left)", options=list(df_left.columns), key="merge_left_key")
                right_key = st.selectbox("Select key column from secondary (right)", options=list(df_right.columns), key="merge_right_key")
                how = st.selectbox("Join type", options=["inner", "left", "right", "outer"], key="merge_how")
                save_as_new = st.checkbox("Save merged as new dataset (do not replace primary)", key="merge_save_new")
                if st.button("Preview Join", key="merge_preview_btn"):
                    try:
                        preview = df_left.merge(df_right, left_on=left_key, right_on=right_key, how=how, suffixes=("_L","_R"))
                        st.dataframe(preview.head(10), use_container_width=True)
                    except Exception as e:
                        st.error(f"Join preview failed: {e}")
                if st.button("Apply Join", key="merge_apply_btn"):
                    try:
                        merged = df_left.merge(df_right, left_on=left_key, right_on=right_key, how=how, suffixes=("_L","_R"))
                        push_history(f"Merge: left[{left_key}] right[{right_key}] how={how}")
                        if save_as_new:
                            st.session_state.df_merged = merged
                            st.session_state.actions_log.append(f"{datetime.now().isoformat()} - Saved merged dataset to session_state.df_merged")
                            st.success("Merged dataset saved as new dataset (df_merged). Use Merge Datasets or Data Operations to view.")
                        else:
                            st.session_state.df = merged
                            st.session_state.metadata = build_quality_report(st.session_state.df)
                            st.session_state.actions_log.append(f"{datetime.now().isoformat()} - Merged and replaced primary dataset")
                            st.success("Merge applied and primary dataset replaced.")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Join failed: {e}")
            except Exception as e:
                st.error(f"Failed to load secondary dataset: {e}")

# -----------------------
# Data Operations
# -----------------------
if page == "Data Operations":
    st.header("Data Operations (guided & safe)")
    if st.session_state.df is None:
        st.info("Upload a dataset first in Upload & Profile.")
    else:
        df = st.session_state.df

        # top controls
        c_undo, c_redo, c_reset = st.columns(3)
        if c_undo.button("Undo", key="ops_undo_btn"):
            undo(); st.rerun()
        if c_redo.button("Redo", key="ops_redo_btn"):
            redo(); st.rerun()
        if c_reset.button("Reset to original", key="ops_reset_btn"):
            if st.session_state.orig_df is not None:
                st.session_state.df = st.session_state.orig_df.copy()
                st.session_state.history.clear(); st.session_state.redo_stack.clear()
                st.session_state.actions_log.append(f"{datetime.now().isoformat()} - Reset to original")
                st.success("Reset to uploaded original.")
                st.rerun()

        st.markdown("---")

        # ---- Data Cleaning Assistant ----
        st.subheader("Data Cleaning Assistant")

        # 1. Fill Missing Values
        with st.expander("Fill Missing Values (Preview + Apply)"):
            fill_col = st.selectbox("Choose column", options=list(df.columns), key="fill_col_v3")
            fill_method = st.radio("Method", options=["mean", "median", "mode", "custom", "drop rows"], index=0, key="fill_method_v3")
            fill_custom = st.text_input("Custom value (used if 'custom')", key="fill_custom_v3")
            if st.button("Preview Fill", key="preview_fill_btn"):
                preview = df.copy()
                before_missing = preview[fill_col].isna().sum()
                try:
                    if fill_method == "mean":
                        preview[fill_col] = preview[fill_col].fillna(preview[fill_col].mean())
                    elif fill_method == "median":
                        preview[fill_col] = preview[fill_col].fillna(preview[fill_col].median())
                    elif fill_method == "mode":
                        try:
                            preview[fill_col] = preview[fill_col].fillna(preview[fill_col].mode(dropna=True).iloc[0])
                        except Exception:
                            preview[fill_col] = preview[fill_col].fillna("")
                    elif fill_method == "custom":
                        preview[fill_col] = preview[fill_col].fillna(fill_custom)
                    elif fill_method == "drop rows":
                        preview = preview[preview[fill_col].notna()]
                    after_missing = preview[fill_col].isna().sum()
                    st.write(f"Missing before: {before_missing} | Missing after (preview): {after_missing}")
                    st.dataframe(preview.head(10), use_container_width=True)
                except Exception as e:
                    st.error(f"Preview failed: {e}")
            if st.button("Apply Fill", key="apply_fill_btn"):
                push_history(f"Fill missing in {fill_col} method={fill_method}")
                try:
                    if fill_method == "mean":
                        st.session_state.df[fill_col] = df[fill_col].fillna(df[fill_col].mean())
                    elif fill_method == "median":
                        st.session_state.df[fill_col] = df[fill_col].fillna(df[fill_col].median())
                    elif fill_method == "mode":
                        try:
                            st.session_state.df[fill_col] = df[fill_col].fillna(df[fill_col].mode(dropna=True).iloc[0])
                        except Exception:
                            st.session_state.df[fill_col] = df[fill_col].fillna("")
                    elif fill_method == "custom":
                        st.session_state.df[fill_col] = df[fill_col].fillna(fill_custom)
                    elif fill_method == "drop rows":
                        st.session_state.df = df[df[fill_col].notna()].reset_index(drop=True)
                    st.session_state.metadata = build_quality_report(st.session_state.df)
                    st.success("Fill applied.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Apply failed: {e}")

        # 2. Detect & Cap Outliers (IQR)
        with st.expander("Detect & Cap Outliers (IQR)"):
            num_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
            if not num_cols:
                st.info("No numeric columns available.")
            else:
                cap_col = st.selectbox("Select numeric column", options=num_cols, key="cap_col_v3")
                iqr_mult = st.slider("IQR multiplier (caps at Q1 - k*IQR, Q3 + k*IQR)", min_value=1.0, max_value=4.0, value=1.5, step=0.1, key="iqr_mult_v3")
                show_plots = st.checkbox("Show before/after distribution", key="cap_show_plots_v3")
                if st.button("Preview Cap", key="preview_cap_btn"):
                    try:
                        preview = df.copy()
                        s = preview[cap_col].dropna()
                        q1, q3 = s.quantile(0.25), s.quantile(0.75)
                        iqr = q3 - q1
                        lower = q1 - iqr_mult * iqr
                        upper = q3 + iqr_mult * iqr
                        preview[cap_col] = preview[cap_col].clip(lower=lower, upper=upper)
                        st.write(f"Cap range: [{lower}, {upper}]")
                        st.dataframe(preview[[cap_col]].describe().T, use_container_width=True)
                        if show_plots:
                            figA, axA = plt.subplots()
                            axA.hist(df[cap_col].dropna(), bins=30)
                            axA.set_title("Before - histogram")
                            st.pyplot(figA)
                            figB, axB = plt.subplots()
                            axB.hist(preview[cap_col].dropna(), bins=30)
                            axB.set_title("After - histogram")
                            st.pyplot(figB)
                    except Exception as e:
                        st.error(f"Preview cap failed: {e}")
                if st.button("Apply Cap", key="apply_cap_btn"):
                    try:
                        push_history(f"Cap outliers in {cap_col} k={iqr_mult}")
                        s = st.session_state.df[cap_col].dropna()
                        q1, q3 = s.quantile(0.25), s.quantile(0.75)
                        iqr = q3 - q1
                        lower = q1 - iqr_mult * iqr
                        upper = q3 + iqr_mult * iqr
                        st.session_state.df[cap_col] = st.session_state.df[cap_col].clip(lower=lower, upper=upper)
                        st.session_state.metadata = build_quality_report(st.session_state.df)
                        st.success("Outliers capped.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Apply cap failed: {e}")

        # 3. Standardize Text
        with st.expander("Standardize Text (case / trim)"):
            text_cols = [c for c in df.columns if df[c].dtype == object or df[c].dtype == "string"]
            if not text_cols:
                st.info("No text/object columns detected.")
            else:
                text_col = st.selectbox("Text column", options=text_cols, key="std_text_col")
                std_action = st.radio("Action", ["lowercase", "uppercase", "title", "trim spaces"], key="std_text_action")
                if st.button("Preview Text Standardize", key="preview_std_text_btn"):
                    try:
                        preview = df.copy()
                        if std_action == "lowercase":
                            preview[text_col] = preview[text_col].astype(str).str.lower()
                        elif std_action == "uppercase":
                            preview[text_col] = preview[text_col].astype(str).str.upper()
                        elif std_action == "title":
                            preview[text_col] = preview[text_col].astype(str).str.title()
                        elif std_action == "trim spaces":
                            preview[text_col] = preview[text_col].astype(str).str.strip()
                        st.dataframe(pd.DataFrame({"before": df[text_col].astype(str).head(10), "after": preview[text_col].head(10)}), use_container_width=True)
                    except Exception as e:
                        st.error(f"Preview failed: {e}")
                if st.button("Apply Text Standardize", key="apply_std_text_btn"):
                    try:
                        push_history(f"Standardize text {text_col} -> {std_action}")
                        if std_action == "lowercase":
                            st.session_state.df[text_col] = st.session_state.df[text_col].astype(str).str.lower()
                        elif std_action == "uppercase":
                            st.session_state.df[text_col] = st.session_state.df[text_col].astype(str).str.upper()
                        elif std_action == "title":
                            st.session_state.df[text_col] = st.session_state.df[text_col].astype(str).str.title()
                        elif std_action == "trim spaces":
                            st.session_state.df[text_col] = st.session_state.df[text_col].astype(str).str.strip()
                        st.session_state.metadata = build_quality_report(st.session_state.df)
                        st.success("Text standardization applied.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Apply failed: {e}")

        st.markdown("---")

        # ---- Quick Transformations ----
        st.subheader("Quick Transformations")

        # Filter Rows (improved)
        with st.expander("Filter Rows (Preview + Apply)"):
            f_col = st.selectbox("Filter column", df.columns, key="filter_col_v3")
            f_op = st.selectbox("Operator", ["==", "!=", ">", "<", ">=", "<=", "contains", "startswith", "endswith"], key="filter_op_v3")
            f_val = st.text_input("Value", key="filter_val_v3")
            if st.button("Preview Filter", key="preview_filter_btn"):
                try:
                    preview = df.copy()
                    if f_op == "contains":
                        preview = preview[preview[f_col].astype(str).str.contains(f_val, na=False)]
                    elif f_op == "startswith":
                        preview = preview[preview[f_col].astype(str).str.startswith(f_val, na=False)]
                    elif f_op == "endswith":
                        preview = preview[preview[f_col].astype(str).str.endswith(f_val, na=False)]
                    else:
                        # try to cast value to column dtype where possible
                        try:
                            col_dtype = df[f_col].dtype
                            if np.issubdtype(col_dtype, np.number):
                                cast_val = float(f_val)
                            elif np.issubdtype(col_dtype, np.datetime64):
                                cast_val = pd.to_datetime(f_val)
                            else:
                                cast_val = f_val
                        except Exception:
                            cast_val = f_val
                        preview = preview.query(f"`{f_col}` {f_op} @cast_val")
                    st.dataframe(preview.head(10), use_container_width=True)
                    st.write(f"Rows matched (preview): {preview.shape[0]}")
                except Exception as e:
                    st.error(f"Preview filter failed: {e}")
            if st.button("Apply Filter", key="apply_filter_btn"):
                try:
                    push_history(f"Filter {f_col} {f_op} {f_val}")
                    if f_op == "contains":
                        st.session_state.df = df[df[f_col].astype(str).str.contains(f_val, na=False)].reset_index(drop=True)
                    elif f_op == "startswith":
                        st.session_state.df = df[df[f_col].astype(str).str.startswith(f_val, na=False)].reset_index(drop=True)
                    elif f_op == "endswith":
                        st.session_state.df = df[df[f_col].astype(str).str.endswith(f_val, na=False)].reset_index(drop=True)
                    else:
                        try:
                            col_dtype = df[f_col].dtype
                            if np.issubdtype(col_dtype, np.number):
                                cast_val = float(f_val)
                            elif np.issubdtype(col_dtype, np.datetime64):
                                cast_val = pd.to_datetime(f_val)
                            else:
                                cast_val = f_val
                        except Exception:
                            cast_val = f_val
                        st.session_state.df = df.query(f"`{f_col}` {f_op} @cast_val").reset_index(drop=True)
                    st.session_state.metadata = build_quality_report(st.session_state.df)
                    st.success("Filter applied.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Apply filter failed: {e}")

        # Sort
        with st.expander("Sort Dataset"):
            s_col = st.selectbox("Sort by column", df.columns, key="sort_col_v3")
            s_order = st.radio("Order", ["Ascending", "Descending"], index=0, key="sort_order_v3")
            if st.button("Preview Sort", key="preview_sort_btn"):
                try:
                    preview = df.sort_values(by=s_col, ascending=(s_order == "Ascending"))
                    st.dataframe(preview.head(10), use_container_width=True)
                except Exception as e:
                    st.error(f"Preview sort failed: {e}")
            if st.button("Apply Sort", key="apply_sort_btn"):
                try:
                    push_history(f"Sort by {s_col} {s_order}")
                    st.session_state.df = df.sort_values(by=s_col, ascending=(s_order == "Ascending")).reset_index(drop=True)
                    st.session_state.metadata = build_quality_report(st.session_state.df)
                    st.success("Sort applied.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Apply sort failed: {e}")

        # Group & Aggregate
        with st.expander("Group & Aggregate"):
            group_cols = st.multiselect("Group by column(s)", options=list(df.columns), key="group_cols_v3")
            numeric_cols = [c for c in df.columns if np.issubdtype(df[c].dtype, np.number)]
            agg_col = st.selectbox("Aggregate column (numeric)", options=(numeric_cols if numeric_cols else ["(no numeric columns)"]), key="agg_col_v3")
            agg_func = st.selectbox("Aggregation", options=["sum", "mean", "median", "count", "min", "max"], key="agg_func_v3")
            create_new = st.checkbox("Create new dataset instead of replacing primary", key="agg_create_new_v3")
            if st.button("Preview Aggregation", key="preview_agg_btn"):
                try:
                    preview = df.groupby(group_cols).agg({agg_col: agg_func}).reset_index()
                    st.dataframe(preview.head(50), use_container_width=True)
                except Exception as e:
                    st.error(f"Preview aggregation failed: {e}")
            if st.button("Apply Aggregation", key="apply_agg_btn"):
                try:
                    push_history(f"Group by {group_cols} agg {agg_col} {agg_func}")
                    result = df.groupby(group_cols).agg({agg_col: agg_func}).reset_index()
                    if create_new:
                        st.session_state.df_merged = result
                        st.session_state.actions_log.append(f"{datetime.now().isoformat()} - Created new dataset from aggregation (df_merged)")
                        st.success("Aggregation result saved as new dataset (df_merged).")
                    else:
                        st.session_state.df = result
                        st.session_state.metadata = build_quality_report(st.session_state.df)
                        st.success("Aggregation applied (primary dataset replaced).")
                        st.rerun()
                except Exception as e:
                    st.error(f"Apply aggregation failed: {e}")

        st.markdown("---")

        # ---- Existing Add / Rename / Replace / Drop (kept but unchanged) ----
        st.subheader("Add / Rename / Replace / Drop (existing)")

        with st.expander("Add Column (Expression | Constant | Boolean)"):
            add_mode = st.selectbox("Mode", options=["Expression", "Constant", "Boolean"], key="add_mode_v3")
            add_name = st.text_input("New column name", key="add_name_v3")
            if add_mode == "Expression":
                add_expr = st.text_input("Expression (pandas.eval syntax, e.g., price * qty)", key="add_expr_v3")
                if st.button("Preview Add (Expression)", key="preview_add_expr_v3"):
                    try:
                        preview = df.copy()
                        preview.eval(f"`{add_name}` = {add_expr}", inplace=True)
                        st.dataframe(preview[[add_name]].head(10))
                    except Exception as e:
                        st.error(f"Preview failed: {e}")
                if st.button("Apply Add (Expression)", key="apply_add_expr_v3"):
                    try:
                        push_history(f"Add column {add_name} (expr)")
                        st.session_state.df.eval(f"`{add_name}` = {add_expr}", inplace=True)
                        st.session_state.metadata = build_quality_report(st.session_state.df)
                        st.success(f"Added column '{add_name}' from expression")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Apply failed: {e}")
            elif add_mode == "Constant":
                const_val = st.text_input("Constant value (string/number)", key="add_const_val_v3")
                if st.button("Preview Add (Constant)", key="preview_add_const_v3"):
                    preview = df.copy()
                    preview[add_name] = const_val
                    st.dataframe(preview[[add_name]].head(10))
                if st.button("Apply Add (Constant)", key="apply_add_const_v3"):
                    push_history(f"Add column {add_name} = {const_val}")
                    st.session_state.df[add_name] = const_val
                    st.session_state.metadata = build_quality_report(st.session_state.df)
                    st.success(f"Added constant column '{add_name}'")
                    st.rerun()
            else:
                bool_mode = st.selectbox("Boolean creation", options=["Fixed boolean (True/False)", "From expression (e.g., qty > 0)"], key="bool_mode_v3")
                if bool_mode.startswith("Fixed"):
                    bval = st.selectbox("Value", options=["True", "False"], key="bool_fixed_val_v3")
                    if st.button("Apply Add (Boolean Fixed)", key="apply_bool_fixed_v3"):
                        push_history(f"Add boolean {add_name} = {bval}")
                        st.session_state.df[add_name] = True if bval == "True" else False
                        st.session_state.metadata = build_quality_report(st.session_state.df)
                        st.success(f"Added boolean column '{add_name}'")
                        st.rerun()
                else:
                    bool_expr = st.text_input("Boolean expression (e.g., qty > 0)", key="bool_expr_v3")
                    if st.button("Preview Add (Boolean Expr)", key="preview_bool_expr_v3"):
                        try:
                            preview = df.copy()
                            preview.eval(f"`{add_name}` = {bool_expr}", inplace=True)
                            st.dataframe(preview[[add_name]].head(10))
                        except Exception as e:
                            st.error(f"Preview failed: {e}")
                    if st.button("Apply Add (Boolean Expr)", key="apply_bool_expr_v3"):
                        try:
                            push_history(f"Add boolean {add_name} expr")
                            st.session_state.df.eval(f"`{add_name}` = {bool_expr}", inplace=True)
                            st.session_state.df[add_name] = st.session_state.df[add_name].astype(bool)
                            st.session_state.metadata = build_quality_report(st.session_state.df)
                            st.success(f"Added boolean column '{add_name}'")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Apply failed: {e}")

        st.markdown("---")

        with st.expander("Rename / Replace / Drop"):
            r_from = st.selectbox("Rename: choose column", df.columns, key="rename_from_v3")
            r_to = st.text_input("Rename to", key="rename_to_v3")
            if st.button("Apply Rename", key="apply_rename_v3"):
                push_history(f"Rename {r_from} -> {r_to}")
                st.session_state.df = df.rename(columns={r_from: r_to})
                st.session_state.metadata = build_quality_report(st.session_state.df)
                st.success("Rename applied"); st.rerun()
            rep_col = st.selectbox("Replace: column", df.columns, key="replace_col_v3")
            rep_old = st.text_input("Replace old value (exact)", key="replace_old_v3")
            rep_new = st.text_input("Replace new value", key="replace_new_v3")
            if st.button("Apply Replace", key="apply_replace_v3"):
                push_history(f"Replace in {rep_col}")
                st.session_state.df[rep_col] = df[rep_col].replace(rep_old, rep_new)
                st.session_state.metadata = build_quality_report(st.session_state.df)
                st.success("Replace applied"); st.rerun()
            drop_col = st.selectbox("Drop: choose column", df.columns, key="drop_col_v3")
            if st.button("Apply Drop", key="apply_drop_v3"):
                push_history(f"Drop column {drop_col}")
                st.session_state.df = df.drop(columns=[drop_col])
                st.session_state.metadata = build_quality_report(st.session_state.df)
                st.success("Drop applied"); st.rerun()

        st.markdown("---")

        # Quick EDA
        with st.expander("Quick EDA (summary, missing %, correlation, categorical)"):
            if st.button("Generate Quick EDA", key="gen_eda_v3"):
                sample = sample_for_display(st.session_state.df, max_rows=5000)
                st.subheader("Summary statistics (numeric)")
                st.dataframe(sample.describe(include=[np.number]).T, use_container_width=True)
                st.subheader("Null % per column")
                null_pct = (sample.isna().sum() / sample.shape[0] * 100).round(2)
                fig_null, ax_null = plt.subplots()
                ax_null.barh(null_pct.index.astype(str), null_pct.values)
                ax_null.set_xlabel("Missing %")
                st.pyplot(fig_null)
                num_cols = sample.select_dtypes(include=[np.number]).columns.tolist()
                if len(num_cols) >= 2:
                    st.subheader("Correlation heatmap (numeric)")
                    corr = sample[num_cols].corr()
                    fig_corr, ax_corr = plt.subplots(figsize=(6, 6))
                    cax = ax_corr.imshow(corr, aspect="auto", interpolation="none")
                    ax_corr.set_xticks(range(len(num_cols)))
                    ax_corr.set_xticklabels(num_cols, rotation=45, ha="right")
                    ax_corr.set_yticks(range(len(num_cols)))
                    ax_corr.set_yticklabels(num_cols)
                    st.pyplot(fig_corr)
                cat_cols = [c for c in sample.columns if sample[c].dtype == object or sample[c].dtype.name == "category"]
                if cat_cols:
                    top_cat = sorted(cat_cols, key=lambda c: sample[c].nunique(), reverse=True)[:3]
                    st.subheader("Top categorical columns distribution (up to 3)")
                    for c in top_cat:
                        vc = sample[c].value_counts().head(10)
                        fig_cat, ax_cat = plt.subplots()
                        ax_cat.bar(vc.index.astype(str), vc.values)
                        ax_cat.set_title(c)
                        plt.xticks(rotation=45, ha="right")
                        st.pyplot(fig_cat)

        st.markdown("---")
        st.subheader("Current dataset preview")
        st.dataframe(st.session_state.df.head(20), use_container_width=True)

# -----------------------
# Metadata
# -----------------------
if page == "Metadata":
    st.header("Metadata & Manual Edit")
    if st.session_state.metadata is None or st.session_state.metadata.empty:
        st.info("Upload dataset to generate metadata suggestions.")
    else:
        md = st.session_state.metadata.copy()
        st.write("Auto-detected suggestions (edit fields manually below):")
        st.dataframe(md, use_container_width=True)
        try:
            edited = st.data_editor(md, num_rows="dynamic", use_container_width=True, key="metadata_editor_v3")
            st.session_state.metadata = edited
            st.success("Metadata edited in session (temporary).")
        except Exception:
            st.warning("Inline editor not available in this Streamlit build. Use download/edit/upload workflow.")
        # Manual datatype conversion utility (also available in Data Operations)
        st.markdown("---")
        st.subheader("Manual datatype conversions (alternative place)")
        if st.session_state.df is not None:
            cols = st.multiselect("Select columns", options=list(st.session_state.df.columns), key="meta_conv_cols_v3")
            dtype_choice = st.selectbox("Choose datatype", options=["auto","int64","float64","object","datetime64[ns]"], key="meta_conv_type_v3")
            if st.button("Preview conversions (metadata tab)", key="meta_preview_conv_v3"):
                preview = st.session_state.df.copy()
                for c in cols:
                    try:
                        if dtype_choice == "datetime64[ns]":
                            preview[c] = pd.to_datetime(preview[c], errors="coerce", infer_datetime_format=True)
                        elif dtype_choice == "auto":
                            preview[c] = pd.to_numeric(preview[c], errors="ignore")
                            preview[c] = pd.to_datetime(preview[c], errors="ignore", infer_datetime_format=True)
                        else:
                            preview[c] = preview[c].astype(dtype_choice)
                    except Exception as e:
                        st.warning(f"Preview may fail for {c}: {e}")
                st.dataframe(preview.head(10), use_container_width=True)
            if st.button("Apply conversions (metadata tab)", key="meta_apply_conv_v3"):
                push_history(f"Apply conversions {cols} -> {dtype_choice}")
                for c in cols:
                    try:
                        if dtype_choice == "datetime64[ns]":
                            st.session_state.df[c] = pd.to_datetime(st.session_state.df[c], errors="coerce", infer_datetime_format=True)
                        elif dtype_choice == "auto":
                            st.session_state.df[c] = pd.to_numeric(st.session_state.df[c], errors="ignore")
                            st.session_state.df[c] = pd.to_datetime(st.session_state.df[c], errors="ignore", infer_datetime_format=True)
                        else:
                            st.session_state.df[c] = st.session_state.df[c].astype(dtype_choice)
                    except Exception as e:
                        st.error(f"Conversion failed for {c}: {e}")
                st.session_state.metadata = build_quality_report(st.session_state.df)
                st.success("Conversions applied from Metadata tab.")
                st.rerun()

# -----------------------
# Export
# -----------------------
if page == "Export":
    st.header("Export & Finalize")
    if st.session_state.df is None:
        st.info("No data to export.")
    else:
        fmt = st.selectbox("Export format", options=["Excel (.xlsx)", "CSV (.csv)", "JSON (.json)"], key="export_fmt_v3")
        include_report = st.checkbox("Include cleaning_report.txt", value=True, key="export_report_v3")
        if st.button("Generate Export", key="export_generate_v3"):
            chosen = "excel" if fmt.startswith("Excel") else ("csv" if fmt.startswith("CSV") else "json")
            data, filename = df_to_bytes(st.session_state.df, chosen, st.session_state.metadata)
            st.download_button("Download dataset", data=data, file_name=filename, mime="application/octet-stream", key="download_dataset_v3")
            if include_report:
                report_text = "\n".join(st.session_state.actions_log or ["(no actions logged)"])
                st.download_button("Download cleaning_report.txt", data=report_text.encode("utf-8"), file_name="cleaning_report.txt", mime="text/plain", key="download_report_v3")
            if st.session_state.metadata is not None and not st.session_state.metadata.empty:
                st.download_button("Download metadata.json", data=st.session_state.metadata.to_json(orient="records").encode("utf-8"), file_name="metadata.json", mime="application/json", key="download_metadata_v3")

# -----------------------
# Logs
# -----------------------
if page == "Logs":
    st.header("Session Logs & Debug")
    st.write("Recent actions:")
    for a in st.session_state.actions_log[-60:][::-1]:
        st.text(a)
    st.write(f"History snapshots: {len(st.session_state.history)}")
    if st.session_state.df_merged is not None:
        if st.button("Load merged dataset as primary (df_merged -> primary)", key="load_merged_v3"):
            st.session_state.df = st.session_state.df_merged.copy()
            st.session_state.metadata = build_quality_report(st.session_state.df)
            st.success("Merged dataset loaded as primary.")
            st.rerun()

# -----------------------
# Footer
# -----------------------
st.markdown("---")
st.markdown("<small>Designed and developed by KAREEMBHAI</small>", unsafe_allow_html=True)
