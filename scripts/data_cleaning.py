"""Reusable base cleaning pipeline adapted from the capstone notebook.

By default, reproduce its mixed/day-first date parsing. Use --iso-first to
preserve ISO year-month-day strings before parsing other mixed dates. This
alternative is not represented in the saved reports; rerun analysis afterward.
Negative GST/refund/shipping values are not silently repaired in the base pipeline.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

REQUIRED = set("""transaction_id user_id product_id product_category sub_category product_price discount_percent final_price quantity transaction_date payment_mode order_status delivery_date delivery_days return_flag return_reason return_date seller_rating customer_rating buyer_state seller_state customer_segment gst_amount shipping_cost refund_amount device_type browser_type session_duration_min has_reviews loyalty_member""".split())
NUMERIC = """product_price discount_percent final_price quantity delivery_days seller_rating customer_rating gst_amount shipping_cost refund_amount session_duration_min""".split()
DATE_COLS = ["transaction_date", "delivery_date", "return_date"]

def load_data(path):
    """Load the original schema; reject missing columns and empty input."""
    df = pd.read_csv(path)
    if df.empty:
        raise ValueError("Input has no rows.")
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="raise")
    return df

def parse_dates(series, iso_first=False):
    if not iso_first:
        return pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")
    raw = series.astype("string").str.strip()
    iso = raw.str.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", na=False)
    result = pd.to_datetime(raw.where(~iso), format="mixed", dayfirst=True, errors="coerce")
    result.loc[iso] = pd.to_datetime(raw.loc[iso], format="ISO8601", errors="coerce")
    return result

def record(log, phase, issue, affected, decision):
    log.append((phase, issue, int(affected), decision))

def deduplicate_and_fill(df, log):
    """Phase 1: remove exact duplicates; preserve unknown dates."""
    before = len(df)
    df = df.drop_duplicates().copy()
    record(log, 1, "Duplicate transactions", before - len(df), "Removed exact duplicates")
    record(log, 1, "Missing delivery dates", df.delivery_date.isna().sum(), "Retained unknown dates")
    for col in ("seller_rating", "customer_rating"):
        missing = df[col].isna().sum()
        category = df.product_category.astype("string").str.strip().str.lower()
        valid = df[col].where(df[col].between(1, 5))
        medians = valid.groupby(category).transform("median")
        df[col] = df[col].fillna(medians)
        df[col] = df[col].fillna(df.loc[df[col].between(1, 5), col].median())
        record(log, 1, "Missing " + col, missing, "Category median, then overall valid median; unresolved if none")
    record(log, 1, "Missing payment modes", df.payment_mode.isna().sum(), "Replaced with UNKNOWN")
    df["payment_mode"] = df["payment_mode"].fillna("Unknown")
    return df

def standardize(df, log, iso_first=False):
    """Phase 2: dates, nullable booleans, strings and categories."""
    for col in DATE_COLS:
        before = df[col].isna().sum()
        df[col] = parse_dates(df[col], iso_first)
        record(log, 2, col + " parse failures", df[col].isna().sum() - before, "Coerced unparseable dates to missing")
    boolean_cols = ["return_flag", "has_reviews", "loyalty_member"]
    # 2.2.3 Convert boolean values into 0 and 1

    boolean_mapping = {
        '0': 0,
        '0.0': 0,
        'no': 0,
        'false': 0,
        '1': 1,
        '1.0': 1,
        'yes': 1,
        'true': 1
    }

    for col in boolean_cols:
        df[col] = (
            df[col].astype('string')
            .str.strip()
            .str.lower()
            .map(boolean_mapping)
            .astype('Int8')
        )
    record(log, 2, "Boolean columns standardized", len(boolean_cols), "Mapped known values to nullable 0/1")
    # 2.3.1 Remove extra spaces from all string columns

    string_cols = df.select_dtypes(
        include=['object', 'string']
    ).columns

    for col in string_cols:
        df[col] = df[col].str.strip()
    # 2.4.1 Define categorical columns

    categorical_cols = [
        'product_category',
        'sub_category',
        'payment_mode',
        'order_status',
        'return_reason',
        'buyer_state',
        'seller_state',
        'customer_segment',
        'device_type',
        'browser_type'
    ]
    # 2.4.3 Standardize categorical values into title case

    for col in categorical_cols:
        df[col] = df[col].str.title()
    # 2.4.4 Standardize payment modes into uppercase

    df['payment_mode'] = df['payment_mode'].str.upper()
    # 2.4.5 Standardize state names into abbreviations

    state_mapping = {
        'MAHARASHTRA': 'MH',
        'DELHI': 'DL',
        'NEW DELHI': 'DL',
        'KARNATAKA': 'KA',
        'TAMIL NADU': 'TN',
        'GUJARAT': 'GJ',
        'ANDHRA PRADESH': 'AP',
        'UTTAR PRADESH': 'UP',
        'WEST BENGAL': 'WB',
        'HARYANA': 'HR',
        'PUNJAB': 'PN',
        'RAJASTHAN': 'RJ',
        'MADHYA PRADESH': 'MP'
    }

    for col in ['buyer_state', 'seller_state']:
        df[col] = df[col].str.upper().replace(state_mapping)
    record(log, 2, "Categorical columns standardized", len(categorical_cols), "Standardized labels and state codes")
    return df

def fix_consistency(df, log):
    """Phase 3: reproduce the notebook's chronology and price corrections."""
    # 3.1.1 Check deliveries before transaction date

    invalid_delivery = df['delivery_date'] < df['transaction_date']

    invalid_delivery_before = invalid_delivery.sum()

    print("Invalid delivery dates:", invalid_delivery_before)

    # 3.1.3 Replace invalid delivery dates with NaT

    df.loc[invalid_delivery, 'delivery_date'] = pd.NaT
    df.loc[invalid_delivery, 'delivery_days'] = np.nan

    # 3.2.1 Calculate expected final price

    expected_price = (
        df['product_price'] *
        (1 - df['discount_percent'] / 100)
    ).round(2)

    # 3.2.2 Identify final price mismatches for valid discounts

    valid_discount = df['discount_percent'].between(0, 100)

    price_mismatch = valid_discount & (
        (df['final_price'] - expected_price).abs() > 0.01
    )

    price_mismatch_before = price_mismatch.sum()

    print("Final price mismatches:", price_mismatch_before)

    # 3.2.3 Correct inconsistent final prices

    df.loc[price_mismatch, 'final_price'] = expected_price[price_mismatch]

    # 3.3.1 Check invalid discount percentages

    negative_discount_before = (df['discount_percent'] < 0).sum()

    high_discount_before = (df['discount_percent'] > 100).sum()

    print("Negative discounts:", negative_discount_before)
    print("Discounts above 100%:", high_discount_before)

    # 3.3.2 Identify invalid discounts

    invalid_discount = (
        (df['discount_percent'] < 0) |
        (df['discount_percent'] > 100)
    )

    # 3.3.3 Calculate category-wise median of valid discounts

    discount_median = df['discount_percent'].where(
        df['discount_percent'].between(0, 100)
    ).groupby(df['product_category']).transform('median')

    # 3.3.4 Replace invalid discounts with category-wise median

    df.loc[invalid_discount, 'discount_percent'] = (
        discount_median[invalid_discount]
    )

    # 3.3.5 Recalculate final prices for corrected discounts

    df.loc[invalid_discount, 'final_price'] = (
        df.loc[invalid_discount, 'product_price'] *
        (1 - df.loc[invalid_discount, 'discount_percent'] / 100)
    ).round(2)

    # 3.4.1 Check return reason and return flag mismatches

    reason_mismatch = (
        (df['return_flag'] == 0) &
        df['return_reason'].notna()
    )

    reason_mismatch_before = reason_mismatch.sum()

    print("Return reason mismatches:", reason_mismatch_before)

    # 3.4.3 Remove inconsistent return reasons

    df.loc[reason_mismatch, 'return_reason'] = np.nan

    # 3.5.1 Check return dates for non-returned transactions

    return_date_mismatch = (
        (df['return_flag'] == 0) &
        df['return_date'].notna()
    )

    return_date_mismatch_before = return_date_mismatch.sum()

    print("Return date mismatches:", return_date_mismatch_before)

    # 3.5.2 Remove return dates for non-returned transactions

    df.loc[return_date_mismatch, 'return_date'] = pd.NaT

    # 3.5.3 Check return dates before transaction dates

    invalid_return_date = (
        df['return_date'] < df['transaction_date']
    )

    invalid_return_date_before = invalid_return_date.sum()

    print("Invalid return dates:", invalid_return_date_before)

    # 3.5.4 Correct invalid return dates

    df.loc[invalid_return_date, 'return_date'] = pd.NaT

    # 3.6.1 Calculate actual delivery days

    calculated_delivery_days = (
        df['delivery_date'] - df['transaction_date']
    ).dt.days

    # 3.6.2 Identify delivery days mismatches

    delivery_days_mismatch = (
        df['delivery_days'].ne(calculated_delivery_days) &
        (
            df['delivery_days'].notna() |
            calculated_delivery_days.notna()
        )
    )

    delivery_days_mismatch_before = delivery_days_mismatch.sum()

    print("Delivery days mismatches:", delivery_days_mismatch_before)

    # 3.6.3 Recalculate delivery days

    df['delivery_days'] = calculated_delivery_days
    for issue, count, decision in [
        ("Invalid delivery dates", invalid_delivery_before, "Set dates and days to missing"),
        ("Final price mismatches (valid discounts)", price_mismatch_before, "Recalculated from product price and discount"),
        ("Negative discounts", negative_discount_before, "Category median and price recalculation"),
        ("Discounts above 100%", high_discount_before, "Category median and price recalculation"),
        ("Return reason inconsistencies", reason_mismatch_before, "Cleared reason for non-returned transactions"),
        ("Return date inconsistencies", return_date_mismatch_before, "Cleared date for non-returned transactions"),
        ("Invalid return dates", invalid_return_date_before, "Cleared dates before transaction"),
        ("Delivery days mismatches", delivery_days_mismatch_before, "Recalculated from parsed dates"),
    ]:
        record(log, 3, issue, count, decision)
    return df

def handle_outliers(df, log):
    """Phase 4: flag anomalies rather than inventing financial corrections."""
    df["negative_shipping_flag"] = df.shipping_cost.lt(0).astype("int8")
    record(log, 4, "Negative shipping costs", df.negative_shipping_flag.sum(), "Retained and flagged")
    invalid_price = df.product_price.lt(0) | df.final_price.lt(0)
    record(log, 4, "Negative price rows", invalid_price.sum(), "Removed")
    df = df.loc[~invalid_price].copy()
    df["extreme_session_flag"] = df.session_duration_min.gt(600).astype("int8")
    df["extreme_price_flag"] = df.product_price.gt(500000).astype("int8")
    record(log, 4, "Extreme sessions (>600 min)", df.extreme_session_flag.sum(), "Retained and flagged")
    record(log, 4, "Extreme prices (>500000)", df.extreme_price_flag.sum(), "Retained and flagged")
    record(log, 4, "Zero GST", df.gst_amount.eq(0).sum(), "Retained for investigation")
    record(log, 4, "Negative GST", df.gst_amount.lt(0).sum(), "Retained; finance reconciliation required")
    record(log, 4, "Negative refunds", df.refund_amount.lt(0).sum(), "Retained; finance reconciliation required")
    return df

def validate(df):
    """Phase 5: the eleven original notebook checks."""
    # 5.3.1 Validate the cleaned dataset

    validation = {
        'Unique transaction IDs':
            df['transaction_id'].is_unique,

        'No missing transaction IDs':
            df['transaction_id'].isnull().sum() == 0,

        'No duplicate records':
            df.duplicated().sum() == 0,

        'Valid discount percentages':
            df['discount_percent'].between(0, 100).all(),

        'No negative product prices':
            (df['product_price'] >= 0).all(),

        'No negative final prices':
            (df['final_price'] >= 0).all(),

        'No invalid delivery dates':
            (df['delivery_date'] < df['transaction_date']).sum() == 0,

        'No negative delivery days':
            (df['delivery_days'] < 0).sum() == 0,

        'No missing seller ratings':
            df['seller_rating'].isnull().sum() == 0,

        'No missing customer ratings':
            df['customer_rating'].isnull().sum() == 0,

        'No missing payment modes':
            df['payment_mode'].isnull().sum() == 0
    }

    validation_summary = pd.DataFrame(
        validation.items(),
        columns=['Validation Check', 'Passed']
    )

    validation_summary['Status'] = (
        validation_summary['Passed'].map({
            True: 'PASS',
            False: 'FAIL'
        })
    )

    return validation_summary

def clean_data(raw, iso_first=False):
    """Return a cleaned DataFrame and four dynamically calculated audit tables."""
    log = []
    original_missing = raw.isna().sum()
    original_rows = len(raw)
    df = deduplicate_and_fill(raw, log)
    df = standardize(df, log, iso_first)
    df = fix_consistency(df, log)
    df = handle_outliers(df, log)
    if df.empty:
        raise ValueError("No rows remain after cleaning.")
    cleaning_log = pd.DataFrame(log, columns=["Phase", "Data Quality Issue", "Affected Records or Columns", "Cleaning Decision"])
    # 5.2.2 Compare missing values before and after cleaning

    missing_comparison = pd.DataFrame({
        'Missing Before': original_missing,
        'Missing After': df.isnull().sum()
    })

    missing_comparison['Missing Before %'] = (
        missing_comparison['Missing Before'] /
        original_rows * 100
    ).round(2)

    missing_comparison['Missing After %'] = (
        missing_comparison['Missing After'] /
        len(df) * 100
    ).round(2)


    checks = [
        ("Duplicate Transactions", raw.duplicated().sum(), df.transaction_id.duplicated().sum()),
        ("Negative Discounts (raw)", raw.discount_percent.lt(0).sum(), df.discount_percent.lt(0).sum()),
        ("Discounts Above 100% (raw)", raw.discount_percent.gt(100).sum(), df.discount_percent.gt(100).sum()),
        ("Negative Shipping Costs", raw.shipping_cost.lt(0).sum(), df.shipping_cost.lt(0).sum()),
        ("Negative GST", raw.gst_amount.lt(0).sum(), df.gst_amount.lt(0).sum()),
        ("Negative Refunds", raw.refund_amount.lt(0).sum(), df.refund_amount.lt(0).sum()),
        ("Negative Product Prices", raw.product_price.lt(0).sum(), df.product_price.lt(0).sum()),
        ("Negative Final Prices", raw.final_price.lt(0).sum(), df.final_price.lt(0).sum()),
        ("Extreme Session Durations", raw.session_duration_min.gt(600).sum(), df.session_duration_min.gt(600).sum()),
        ("Zero GST Amounts", raw.gst_amount.eq(0).sum(), df.gst_amount.eq(0).sum()),
        ("Extreme Product Prices", raw.product_price.gt(500000).sum(), df.product_price.gt(500000).sum()),
    ]
    outliers = pd.DataFrame(checks, columns=["Data Quality Issue", "Before Correction", "After Correction"])
    return df, {"cleaning_log": cleaning_log, "missing_value_comparison": missing_comparison,
                "outlier_comparison": outliers, "validation_summary": validate(df)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/ecommerce-transactions-raw.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/ecommerce-transactions-cleaned.csv"))
    parser.add_argument("--reports", type=Path, default=Path("data/generated_reports"))
    parser.add_argument("--iso-first", action="store_true", help="Preserve ISO dates; alternative to notebook parsing")
    args = parser.parse_args()
    try:
        if args.input.resolve() == args.output.resolve():
            raise ValueError("Input and output must differ.")
        raw = load_data(args.input)
        df, reports = clean_data(raw, args.iso_first)
        args.reports.mkdir(parents=True, exist_ok=True)
        for name, table in reports.items():
            table.to_csv(args.reports / (name + ".csv"), index=name == "missing_value_comparison")
        if not reports["validation_summary"]["Passed"].all():
            raise ValueError("Validation failed; inspect audit CSVs. Cleaned data not written.")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(args.output, index=False)
        print(f"Saved {len(df):,} rows x {len(df.columns)} columns to {args.output}")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(1, f"Cleaning failed: {exc}\n")

if __name__ == "__main__":
    main()
