import asyncio
import json
import sys
from pathlib import Path
from web_scraper.export import Export
from ai_bot.infer import predict
from ai_bot.train import train_model
from ai_bot.dataset_manager import update_dataset

PROJECT_DIR = Path(__file__).resolve().parent


def print_json(data):
    """In kết quả JSON và hiển thị explanation riêng."""

    if hasattr(data, "model_dump"):
        data = data.model_dump()
    elif hasattr(data, "dict"):
        data = data.dict()

    if isinstance(data, dict) and "explanation" in data:
        explanation = data.pop("explanation")

        print(json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            default=str,
        ))

        print("\n===== GIẢI THÍCH =====")
        print(explanation)

    else:
        print(json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            default=str,
        ))


def direct_train():
    """Chức năng 1: Huấn luyện model XGBoost."""

    result = train_model()
    print_json(result)


def direct_scrape(domain: str):
    """Cào website và lưu report.json."""

    scraper = Export(domain)

    scraper.get_surface_features()
    scraper.to_json()

    report_path = (
        Path(scraper.saved_file).resolve() / "report.json"
    )

    if not report_path.exists():
        raise FileNotFoundError(
            f"Không tìm thấy báo cáo: {report_path}"
        )

    print(f"\nCào website thành công: {domain}")
    print(f"Báo cáo đã lưu tại: {report_path}")

    return report_path


def load_report(report_path: Path):
    """Đọc features từ report.json."""

    with report_path.open("r", encoding="utf-8") as f:
        features = json.load(f)

    if not isinstance(features, dict):
        raise ValueError(
            "report.json phải chứa một JSON object."
        )

    return features


def analyze_website(domain: str, report_path: Path):
    """
    Phân tích website bằng XGBoost
    và cập nhật dataset sau khi phân tích.
    """

    # Bước 1: Đọc features
    features = load_report(report_path)

    print("\nĐang phân tích website bằng XGBoost...")

    # Bước 2: Dự đoán
    result = predict(features)

    print("\n===== KẾT QUẢ PHÂN TÍCH =====")
    print_json(result)

    # Bước 3: Cập nhật dataset
    print("\nĐang kiểm tra và cập nhật dataset...")

    message = update_dataset(
        domain=domain,
        features=features,
        result=result,
    )

    print(f"Kết quả cập nhật: {message}")

    return result


def scrape_and_analyze(domain: str):
    """
    Cào website -> phân tích -> cập nhật dataset.
    """

    # Bước 1: Cào website
    report_path = direct_scrape(domain)

    # Bước 2: Phân tích và cập nhật dataset
    result = analyze_website(domain, report_path)

    return result


async def run_in_background(func, *args):
    """Chạy tác vụ đồng bộ mà không chặn event loop."""

    loop = asyncio.get_running_loop()

    return await loop.run_in_executor(
        None,
        lambda: func(*args),
    )


async def cli_menu():
    while True:
        print("\n========== WEBSITE DETECTION ==========")
        print("1. Train model XGBoost")
        print("2. Cào website")
        print("3. Phân tích website từ report.json")
        print("4. Cào và phân tích website")
        print("0. Thoát")

        choice = input("Chọn chức năng: ").strip()

        if choice == "1":
            try:
                await run_in_background(direct_train)

            except Exception as e:
                print(f"Lỗi train model: {e}")

        elif choice == "2":
            domain = input(
                "Nhập domain cần cào: "
            ).strip()

            if not domain:
                print("Domain không được để trống!")
                continue

            try:
                await run_in_background(
                    direct_scrape,
                    domain,
                )

            except Exception as e:
                print(f"Lỗi cào website: {e}")

        elif choice == "3":
            domain = input(
                "Nhập domain của report cần phân tích: "
            ).strip()

            if not domain:
                print("Domain không được để trống!")
                continue

            try:
                # Tìm report mới nhất
                reports = list(
                    PROJECT_DIR.glob("scrap_*/report.json")
                )

                if not reports:
                    raise FileNotFoundError(
                        "Không tìm thấy report.json."
                    )

                report_path = max(
                    reports,
                    key=lambda path: path.stat().st_mtime,
                )

                await run_in_background(
                    analyze_website,
                    domain,
                    report_path,
                )

            except Exception as e:
                print(f"Lỗi phân tích website: {e}")

        elif choice == "4":
            domain = input(
                "Nhập domain cần cào và phân tích: "
            ).strip()

            if not domain:
                print("Domain không được để trống!")
                continue

            try:
                await run_in_background(
                    scrape_and_analyze,
                    domain,
                )

            except Exception as e:
                print(f"Lỗi cào và phân tích website: {e}")

        elif choice == "0":
            print("Đã thoát chương trình.")
            break

        else:
            print("Lựa chọn không hợp lệ!")


if __name__ == "__main__":

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(
            encoding="utf-8",
            errors="replace",
        )

    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(
            encoding="utf-8",
            errors="replace",
        )

    asyncio.run(cli_menu())
