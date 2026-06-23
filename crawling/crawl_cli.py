from database import initialize_crawl_database, pipeline_crawling, pipeline_tag
import asyncio

MENU = """
╔══════════════════════════════════════╗
║          CRAWLING  PHASE             ║
╠══════════════════════════════════════╣
║  1. Initialize database              ║
║  2. Start artists crawling           ║
║  3. Start tags crawling              ║
║  4. Initialize database + crawl      ║
╚══════════════════════════════════════╝
"""


def ask_workers():
    while True:
        try:
            n = int(input("  Workers per proxy: "))
            if n > 0:
                return n
            print("  Must be > 0")
        except ValueError:
            print("  Enter a valid number")


def ask_max_depth():
    while True:
        try:
            n = int(input("  Max depth: "))
            if n >= 0:
                return n
            print("  Must be >= 0")
        except ValueError:
            print("  Enter a valid number")


def run_menu():
    print(MENU)
    while True:
        choice = input("  Choice (1/2/3/4): ").strip()
        if choice in ("1", "2", "3", "4"):
            break
        print("  Invalid choice, enter 1, 2, 3, or 4")

    if choice == "1":
        print("\n  Initializing database...")
        initialize_crawl_database()
        print("Done")

    elif choice == "2":
        n = ask_workers()
        m = ask_max_depth()
        print("\n  Starting crawl...")
        pipeline_crawling(num_workers_per_proxy=n, max_depth=m)

    elif choice == "3":
        print("\n  Start tags crawling...")
        asyncio.run(pipeline_tag())

    elif choice == "4":
        print("\n  Initializing database...")
        initialize_crawl_database()
        print("Done")
        n = ask_workers()
        m = ask_max_depth()
        print("\n  Starting crawl...")
        pipeline_crawling(num_workers_per_proxy=n, max_depth=m)
