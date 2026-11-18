import sys

from app.database import build_engine
from app.seed import seed


def main():
    engine = build_engine()
    try:
        seed(engine)
        print("Development dataset ready: 5 users, 2 courses, 2 assignments, 3 submissions (on a fresh database).")
        print("Existing records and password hashes were preserved.")
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
