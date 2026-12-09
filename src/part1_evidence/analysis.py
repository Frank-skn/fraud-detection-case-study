import ipaddress
import sqlite3
from itertools import combinations

import numpy as np
import pandas as pd


EARTH_RADIUS_KM = 6371.0088
HIGH_SPEED_THRESHOLD = 900
RAPID_GAP_MINUTES = 5
PATTERN_WINDOW_MINUTES = 30
SMALL_TRANSACTION_LIMIT = 100_000
LARGE_TRANSACTION_MINIMUM = 1_000_000
AMOUNT_MULTIPLIER = 10

VALID_ENTITY_COLUMNS = {"device_id", "normalized_ip"}


def is_invalid_ip(value):
    if pd.isna(value):
        return True
    try:
        ipaddress.ip_address(str(value).strip())
        return False
    except ValueError:
        return True


def validate_data(transactions, customers):
    """Validate transaction fields and add row-level quality flags."""
    df = transactions.copy()
    df["timestamp_gmt7"] = pd.to_datetime(
        df["timestamp_gmt7"], errors="coerce"
    )

    for col in ["latitude", "longitude", "amount_vnd"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    valid_customers = set(customers["customer"].dropna())

    df["invalid_timestamp"] = df["timestamp_gmt7"].isna()
    df["invalid_latitude"] = (
        df["latitude"].isna() | ~df["latitude"].between(-90, 90)
    )
    df["invalid_longitude"] = (
        df["longitude"].isna() | ~df["longitude"].between(-180, 180)
    )
    df["invalid_coordinates"] = (
        df["invalid_latitude"] | df["invalid_longitude"]
    )
    df["invalid_amount"] = (
        df["amount_vnd"].isna() | (df["amount_vnd"] <= 0)
    )
    df["invalid_ip"] = df["ip_address"].apply(is_invalid_ip)
    df["duplicate_transaction_id"] = (
        df["transaction_id"].duplicated(keep=False)
    )
    df["unknown_customer"] = (
        df["customer"].isna() | ~df["customer"].isin(valid_customers)
    )

    # Invalid IPs are excluded from IP relationship analysis.
    df["normalized_ip"] = (
        df["ip_address"].astype("string").str.strip()
    )
    df.loc[df["invalid_ip"], "normalized_ip"] = pd.NA
    return df


def build_data_quality_report(df):
    """Summarize invalid records by data-quality check."""
    cols = [
        "invalid_timestamp", "invalid_latitude", "invalid_longitude",
        "invalid_amount", "invalid_ip", "duplicate_transaction_id",
        "unknown_customer",
    ]
    return pd.DataFrame({
        "check": cols,
        "invalid_count": [int(df[col].sum()) for col in cols],
    })


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km; invalid coordinates return NaN."""
    values = [lat1, lon1, lat2, lon2]
    if any(pd.isna(value) for value in values):
        return np.nan
    if not (
        -90 <= lat1 <= 90 and -90 <= lat2 <= 90
        and -180 <= lon1 <= 180 and -180 <= lon2 <= 180
    ):
        return np.nan

    lat1, lat2 = np.radians([lat1, lat2])
    dlat = lat2 - lat1
    dlon = np.radians(lon2 - lon1)
    a = (
        np.sin(dlat / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * np.arcsin(
        np.sqrt(np.clip(a, 0, 1))
    )


def calculate_travel_metrics(df):
    """Compare each transaction with the customer's previous transaction."""
    out = df.sort_values(
        ["customer", "timestamp_gmt7", "transaction_id"]
    ).copy()
    grouped = out.groupby("customer")

    out["previous_timestamp"] = grouped["timestamp_gmt7"].shift()
    out["previous_latitude"] = grouped["latitude"].shift()
    out["previous_longitude"] = grouped["longitude"].shift()
    out["previous_transaction_id"] = grouped["transaction_id"].shift()

    out["time_diff_hours"] = (
        out["timestamp_gmt7"] - out["previous_timestamp"]
    ).dt.total_seconds() / 3600

    out["distance_km"] = out.apply(
        lambda row: haversine_km(
            row["previous_latitude"], row["previous_longitude"],
            row["latitude"], row["longitude"]
        ),
        axis=1,
    )
    out["implied_speed_kmh"] = (
        out["distance_km"] / out["time_diff_hours"]
    )

    invalid_movement = (
        out["invalid_coordinates"]
        | out["previous_latitude"].isna()
        | out["previous_longitude"].isna()
        | out["time_diff_hours"].isna()
        | (out["time_diff_hours"] <= 0)
    )
    out.loc[
        invalid_movement, ["distance_km", "implied_speed_kmh"]
    ] = np.nan

    out["high_speed_flag"] = (
        out["implied_speed_kmh"] > HIGH_SPEED_THRESHOLD
    )
    return out


def find_shared_entities(df, entity_column):
    """Find devices or valid IP addresses used by multiple customers."""
    if entity_column not in VALID_ENTITY_COLUMNS:
        raise ValueError(f"Unsupported entity column: {entity_column}")

    sql_df = df[["customer", entity_column]].copy()
    sql_df[entity_column] = (
        sql_df[entity_column].astype(object)
        .where(sql_df[entity_column].notna(), None)
    )

    with sqlite3.connect(":memory:") as conn:
        sql_df.to_sql("transactions", conn, index=False)
        query = f"""
            SELECT
                '{entity_column}' AS entity_type,
                {entity_column} AS entity_value,
                COUNT(DISTINCT customer) AS customer_count,
                GROUP_CONCAT(DISTINCT customer) AS customers,
                COUNT(*) AS transaction_count
            FROM transactions
            WHERE {entity_column} IS NOT NULL
              AND TRIM({entity_column}) <> ''
            GROUP BY {entity_column}
            HAVING COUNT(DISTINCT customer) > 1
            ORDER BY customer_count DESC, transaction_count DESC
        """
        return pd.read_sql_query(query, conn)


def analyze_shared_entities(df):
    """Combine shared-device and shared-IP results."""
    devices = find_shared_entities(df, "device_id")
    ips = find_shared_entities(df, "normalized_ip")
    return pd.concat([devices, ips], ignore_index=True)


def analyze_transaction_patterns(df):
    """Detect rapid and small-to-large sequences using exploratory thresholds.

    The small-to-large check inspects up to three preceding transactions
    within PATTERN_WINDOW_MINUTES. These are screening heuristics, not
    validated fraud rules.
    """
    out = df.sort_values(
        ["customer", "timestamp_gmt7", "transaction_id"]
    ).copy()
    grouped = out.groupby("customer")

    out["previous_amount_vnd"] = grouped["amount_vnd"].shift()
    out["gap_minutes"] = (
        grouped["timestamp_gmt7"].diff().dt.total_seconds() / 60
    )
    out["rapid_transaction_flag"] = out["gap_minutes"].between(
        0, RAPID_GAP_MINUTES, inclusive="both"
    )

    out["previous_small_transaction_count"] = 0
    out["previous_small_amount_sum"] = 0.0
    out["small_to_large_flag"] = False

    for _, group in out.groupby("customer", sort=False):
        indices = list(group.index)
        for position, current_idx in enumerate(indices):
            current_time = out.at[current_idx, "timestamp_gmt7"]
            current_amount = out.at[current_idx, "amount_vnd"]
            if pd.isna(current_time) or pd.isna(current_amount):
                continue

            previous_indices = indices[max(0, position - 3):position]
            recent_small_amounts = []

            for previous_idx in previous_indices:
                previous_time = out.at[previous_idx, "timestamp_gmt7"]
                previous_amount = out.at[previous_idx, "amount_vnd"]
                if pd.isna(previous_time) or pd.isna(previous_amount):
                    continue

                gap = (
                    current_time - previous_time
                ).total_seconds() / 60

                if (
                    0 < gap <= PATTERN_WINDOW_MINUTES
                    and 0 < previous_amount <= SMALL_TRANSACTION_LIMIT
                ):
                    recent_small_amounts.append(previous_amount)

            small_count = len(recent_small_amounts)
            small_sum = sum(recent_small_amounts)
            out.at[
                current_idx, "previous_small_transaction_count"
            ] = small_count
            out.at[
                current_idx, "previous_small_amount_sum"
            ] = small_sum
            out.at[current_idx, "small_to_large_flag"] = (
                small_count >= 2
                and current_amount >= LARGE_TRANSACTION_MINIMUM
                and current_amount >= AMOUNT_MULTIPLIER * small_sum
            )

    return out


def build_transaction_analysis(df):
    """Combine travel metrics and transaction-pattern features."""
    travel = calculate_travel_metrics(df)
    patterns = analyze_transaction_patterns(df)
    pattern_cols = [
        "transaction_id", "gap_minutes", "rapid_transaction_flag",
        "previous_small_transaction_count", "previous_small_amount_sum",
        "small_to_large_flag",
    ]

    result = travel.merge(
        patterns[pattern_cols],
        on="transaction_id",
        how="left",
        validate="one_to_one",
    )
    # Prioritization flag only; it is not a fraud verdict.
    result["suspicious_pattern_flag"] = (
        result["high_speed_flag"]
        | result["rapid_transaction_flag"]
        | result["small_to_large_flag"]
    )
    return result



def build_relationship_analysis(checked):
    results = []

    # Check shared devices and IP addresses
    entity_columns = {
        "device_id": "Shared device",
        "ip_address": "Shared IP"
    }

    for column, entity_type in entity_columns.items():
        data = checked.dropna(subset=[column]).copy()

        # Exclude invalid IP addresses
        if column == "ip_address" and "invalid_ip" in data.columns:
            data = data.loc[~data["invalid_ip"]]

        for entity_value, group in data.groupby(column):
            customer_list = sorted(group["customer"].unique())

            if len(customer_list) < 2:
                continue

            for customer_a, customer_b in combinations(customer_list, 2):
                pair_data = group[
                    group["customer"].isin([customer_a, customer_b])
                ]

                transaction_ids = (
                    pair_data["transaction_id"].astype(int).tolist()
                )

                results.append({
                    "entity_type": entity_type,
                    "entity_value": entity_value,
                    "customer_a": customer_a,
                    "customer_b": customer_b,
                    "transaction_count": len(transaction_ids),
                    "transaction_ids": transaction_ids
                })

    relationships = pd.DataFrame(results)

    if relationships.empty:
        return relationships

    relationships["evidence_strength"] = relationships[
        "entity_type"
    ].map({
        "Shared device": "Strong",
        "Shared IP": "Weak"
    })

    relationships["interpretation"] = relationships[
        "entity_type"
    ].map({
        "Shared device": "Potential shared device usage.",
        "Shared IP": "Potential shared network; VPN or NAT may explain the overlap."
    })

    return relationships