from packages.config.settings import get_settings
from packages.db.schema import apply_schema


def main() -> None:
    settings = get_settings()
    apply_schema(settings)
    print("MVP schema applied successfully.")


if __name__ == "__main__":
    main()
