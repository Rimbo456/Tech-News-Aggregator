"""CLI khởi tạo/cập nhật schema PostgreSQL từ `data-pipeline/sql/init.sql`.

Chạy từ thư mục `data-pipeline/`:
    python -m src.storage.init_db
"""

from src.config.settings import get_settings
from src.storage.db_client import PostgresClient


def main() -> None:
    settings = get_settings()
    client = PostgresClient(settings)
    client.apply_schema()
    print(f"Đã áp dụng schema thành công từ: {settings.schema_sql_path}")


if __name__ == "__main__":
    main()
