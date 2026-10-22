import csv
import json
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
SUSPICIOUS_PATH = DATA_DIR / "suspicious.json"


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


def update_dataset(domain: str, features: dict, result) -> str:
    """
    Thêm website mới vào fake.csv, real.csv hoặc suspicious.json.

    result.label: real / phishing / suspicious
    Dataset CSV chỉ sử dụng label 0 / 1.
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

    row = {column: features[column] for column in FEATURE_COLUMNS}

    for column, value in row.items():
        validate_feature_value(column, value)

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # SUSPICIOUS: lưu riêng, không đưa vào dataset train.
    if label_name == "suspicious":
        records = []

        if SUSPICIOUS_PATH.exists():
            with SUSPICIOUS_PATH.open("r", encoding="utf-8") as f:
                records = json.load(f)

        for record in records:
            if normalize_domain(record["domain"]) == domain:
                record["features"] = row
                record["last_scanned"] = datetime.now(
                    timezone.utc
                ).isoformat()
                record["predicted_label"] = "suspicious"

                with SUSPICIOUS_PATH.open("w", encoding="utf-8") as f:
                    json.dump(records, f, ensure_ascii=False, indent=2)

                return "Domain đã có trong suspicious; đã cập nhật lần scan"

        records.append({
            "domain": domain,
            "features": row,
            "predicted_label": "suspicious",
            "status": "pending_review",
            "last_scanned": datetime.now(timezone.utc).isoformat(),
        })

        with SUSPICIOUS_PATH.open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)

        return "Đã thêm domain vào suspicious.json"

    # REAL / PHISHING: kiểm tra domain ở cả hai CSV.
    existing = get_existing_domains()

    if domain in existing:
        return "Domain đã tồn tại trong fake.csv hoặc real.csv; không thêm"

    target_path = REAL_PATH if label_name == "real" else FAKE_PATH
    label_value = 0 if label_name == "real" else 1

    row_to_save = {
        "domain": domain,
        **row,
        LABEL_COLUMN: label_value,
    }

    # Nếu file đã tồn tại, đảm bảo schema không bị lệch.
    if target_path.exists() and target_path.stat().st_size > 0:
        df = pd.read_csv(target_path)
        df = df.rename(columns={"Label": "label"})

        validate_dataset_columns(list(df.columns), require_label=True)

        expected_columns = ["domain", *FEATURE_COLUMNS, LABEL_COLUMN]

        if set(df.columns) != set(expected_columns):
            raise ValueError(
                f"Schema của {target_path} không khớp với dữ liệu mới. "
                f"Các cột hiện tại: {list(df.columns)}"
            )

        fieldnames = list(df.columns)
    else:
        fieldnames = ["domain", *FEATURE_COLUMNS, LABEL_COLUMN]

    # Chỉ ghi khi schema đã hợp lệ.
    with target_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)

        if target_path.stat().st_size == 0:
            writer.writeheader()

        writer.writerow(row_to_save)

    return f"Đã thêm domain vào {target_path.name}, label={label_value}"
