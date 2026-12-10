from pathlib import Path
import sys

import pandas as pd
import pytest

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.part2_detection.part2_detection import flag_cross_account_shared_devices


def test_device_used_by_two_customers_is_flagged_for_all_rows():
    df = pd.DataFrame({
        "transaction_id": [1, 2, 3],
        "customer": ["Thao", "Lan", "Thao"],
        "device_id": ["DEVICE-A", "DEVICE-A", "DEVICE-B"],
    })
    result = flag_cross_account_shared_devices(df)
    assert result["shared_device_flag"].tolist() == [True, True, False]
    assert result["device_customer_count"].tolist() == [2, 2, 1]


def test_repeated_device_for_one_customer_is_not_flagged():
    df = pd.DataFrame({
        "transaction_id": [1, 2],
        "customer": ["Minh", "Minh"],
        "device_id": ["DEVICE-A", "DEVICE-A"],
    })
    result = flag_cross_account_shared_devices(df)
    assert result["shared_device_flag"].tolist() == [False, False]
    assert result["device_customer_count"].tolist() == [1, 1]


def test_missing_or_blank_values_are_not_flagged():
    df = pd.DataFrame({
        "transaction_id": [1, 2, 3, 4],
        "customer": ["Thao", "Lan", None, "Minh"],
        "device_id": [None, "", "DEVICE-A", "DEVICE-A"],
    })
    result = flag_cross_account_shared_devices(df)
    assert result["shared_device_flag"].tolist() == [False] * 4
    assert result["device_customer_count"].tolist() == [0, 0, 0, 1]


def test_whitespace_is_trimmed_before_matching():
    df = pd.DataFrame({
        "transaction_id": [1, 2],
        "customer": ["Thao", "Lan"],
        "device_id": [" DEVICE-A ", "DEVICE-A"],
    })
    result = flag_cross_account_shared_devices(df)
    assert result["shared_device_flag"].tolist() == [True, True]
    assert result["device_customer_count"].tolist() == [2, 2]


def test_missing_required_column_raises_value_error():
    df = pd.DataFrame({"transaction_id": [1], "customer": ["Thao"]})
    with pytest.raises(ValueError, match="device_id"):
        flag_cross_account_shared_devices(df)


def test_input_dataframe_is_not_modified():
    df = pd.DataFrame({
        "transaction_id": [1, 2],
        "customer": ["Thao", "Lan"],
        "device_id": ["DEVICE-A", "DEVICE-A"],
    })
    original = df.copy(deep=True)
    flag_cross_account_shared_devices(df)
    pd.testing.assert_frame_equal(df, original)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
