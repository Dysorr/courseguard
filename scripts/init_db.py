from app.database import build_engine, initialize


def main():
    engine = build_engine()
    try:
        initialize(engine)
        print("CourseGuard database initialized. No development data was seeded.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
