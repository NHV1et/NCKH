
import csv
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd

from ai_bot.feature_schema import (
    FEATURE_COLUMNS,
    LABEL_COLUMN,
    validate_dataset_columns,
    validate_feature_value,
)

DATA_DIR = Path(__file__).resolve().parent / "data"

FAKE_PATH = DATA_DIR / "fake.csv"
REAL_PATH = DATA_DIR / "real.csv"
SUSPICIOUS_PATH = DATA_DIR / "suspicious.csv"


def normalize_domain(domain: str) -> str:
    """Chuẩn hóa domain để kiểm tra trùng."""
    return str(domain).strip().lower().rstrip(".")


def get_existing_domains():
    """Đọc domain từ cả fake.csv và real.csv."""
    domains = set()

    for path in (FAKE_PATH, REAL_PATH):
        if not path.exists():
            continue

        df = pd.read_csv(path)

        if "domain" not in df.columns:
            raise ValueError(f"{path} không có cột domain")

        for domain in df["domain"].dropna():
            domains.add(normalize_domain(domain))

    return domains


def update_suspicious_dataset(domain: str, row: dict) -> str:
    """Thêm hoặc cập nhật domain trong suspicious.csv."""

    fieldnames = [
        "domain",
        *FEATURE_COLUMNS,
        "predicted_label",
        "status",
        "last_scanned",
    ]

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    now = datetime.now(timezone.utc).isoformat()

    # Đọc dữ liệu suspicious hiện có.
    records = []

    if SUSPICIOUS_PATH.exists() and SUSPICIOUS_PATH.stat().st_size > 0:
        df = pd.read_csv(SUSPICIOUS_PATH)

        if "domain" not in df.columns:
            raise ValueError("suspicious.csv không có cột domain")

        records = df.to_dict(orient="records")

    # Kiểm tra domain đã tồn tại chưa.
    for record in records:
        if normalize_domain(record["domain"]) == domain:
            for column in FEATURE_COLUMNS:
                record[column] = row[column]

            record["predicted_label"] = "suspicious"
            record["last_scanned"] = now

            # Giữ nguyên status cũ nếu đã tồn tại.
            if not record.get("status"):
                record["status"] = "pending_review"

            break
    else:
        # Domain chưa tồn tại thì thêm mới.
        new_record = {
            "domain": domain,
            **row,
            "predicted_label": "suspicious",
            "status": "pending_review",
            "last_scanned": now,
        }

        records.append(new_record)

    # Ghi lại toàn bộ dữ liệu vào CSV.
    with SUSPICIOUS_PATH.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    return "Đã cập nhật domain trong suspicious.csv"


def update_dataset(domain: str, features: dict, result) -> str:
    """
    Thêm website mới vào fake.csv, real.csv hoặc suspicious.csv.

    result.label:
        - real       -> real.csv, label = 0
        - phishing   -> fake.csv, label = 1
        - suspicious -> suspicious.csv
    """

    domain = normalize_domain(domain)

    if not domain:
        raise ValueError("Domain không được để trống")

    label_name = result.label

    if label_name not in {"real", "phishing", "suspicious"}:
        raise ValueError(f"Nhãn không hợp lệ: {label_name}")

    # Kiểm tra feature theo schema hiện tại.
    missing = set(FEATURE_COLUMNS) - set(features)
    extra = set(features) - set(FEATURE_COLUMNS)

    if missing:
        raise ValueError(f"Thiếu features: {sorted(missing)}")

    if extra:
        raise ValueError(f"Features không hợp lệ: {sorted(extra)}")

    row = {
        column: features[column]
        for column in FEATURE_COLUMNS
    }

    for column, value in row.items():
        validate_feature_value(column, value)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # SUSPICIOUS: lưu riêng vào suspicious.csv.
    if label_name == "suspicious":
        return update_suspicious_dataset(domain, row)

    # REAL / PHISHING: kiểm tra domain ở cả hai CSV.
    existing = get_existing_domains()

    if domain in existing:
        return (
            "Domain đã tồn tại trong fake.csv hoặc real.csv; "
            "không thêm"
        )

    target_path = REAL_PATH if label_name == "real" else FAKE_PATH
    label_value = 0 if label_name == "real" else 1

    row_to_save = {
        "domain": domain,
        **row,
        LABEL_COLUMN: label_value,
    }

    # Kiểm tra schema CSV hiện tại.
    if target_path.exists() and target_path.stat().st_size > 0:
        df = pd.read_csv(target_path)
        df = df.rename(columns={"Label": "label"})

        validate_dataset_columns(
            list(df.columns),
            require_label=True,
        )

        expected_columns = [
            "domain",
            *FEATURE_COLUMNS,
            LABEL_COLUMN,
        ]

        if set(df.columns) != set(expected_columns):
            raise ValueError(
                f"Schema của {target_path} không khớp với dữ liệu mới. "
                f"Các cột hiện tại: {list(df.columns)}"
            )

        fieldnames = list(df.columns)
    else:
        fieldnames = [
            "domain",
            *FEATURE_COLUMNS,
            LABEL_COLUMN,
        ]

    # Ghi dữ liệu vào CSV.
    with target_path.open(
        "a",
        newline="",
        encoding="utf-8-sig",
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames,
        )

        if target_path.stat().st_size == 0:
            writer.writeheader()

        writer.writerow(row_to_save)

    return (
        f"Đã thêm domain vào {target_path.name}, "
        f"label={label_value}"
    )
