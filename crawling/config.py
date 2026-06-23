import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)

STORAGE_DIR = os.path.join(ROOT_DIR, "storage")
DB_PATH = os.path.join(STORAGE_DIR, "crawl.db")
