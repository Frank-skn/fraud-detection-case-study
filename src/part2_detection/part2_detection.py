from __future__ import annotations

import pandas as pd

REQUIRED_COLUMNS = {"transaction_id", "customer", "device_id"}


def flag_cross_account_shared_devices(
    transactions: pd.DataFrame,
) -> pd.DataFrame:
    missing = REQUIRED_COLUMNS.difference(transactions.columns)
    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(sorted(missing))}"
        )

    result = transactions.copy()
    device = result["device_id"].astype("string").str.strip()
    customer = result["customer"].astype("string").str.strip()

    valid = (
        device.notna() & device.ne("")
        & customer.notna() & customer.ne("")
    )

    pairs = pd.DataFrame({
        "_device": device.loc[valid],
        "_customer": customer.loc[valid],
    })

    counts = (
        pairs.groupby("_device")["_customer"]
        .nunique()
        .astype("int64")
    )

    result["device_customer_count"] = (
        device.map(counts).fillna(0).astype("int64")
    )
    # Rows without a usable customer/device pair receive count zero.
    result.loc[~valid, "device_customer_count"] = 0
    result["shared_device_flag"] = (
        valid & result["device_customer_count"].gt(1)
    ).astype(bool)

    return result
