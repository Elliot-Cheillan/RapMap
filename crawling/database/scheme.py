import sys

sys.path.append("..")
from config import DB_PATH
import sqlite3


def create_artist_table():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """CREATE TABLE IF NOT EXISTS Artists (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                ID_Genius INTEGER UNIQUE,
                Name TEXT,
                Songs_Total_Number INTEGER DEFAULT NULL,
                Feats_Total_Number INTEGER DEFAULT NULL,
                Feats_Primary_Artist_Number INTEGER DEFAULT NULL,
                Feats_Featured_Artist_Number INTEGER DEFAULT NULL,
                Depth INTEGER DEFAULT NULL,
                Crawled BOOLEAN DEFAULT 0,
                Image_URL TEXT,
                Language TEXT,
                Is_Producer BOOLEAN DEFAULT 0
            )
            """
        )


def create_songs_table():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS Songs (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                ID_Genius INTEGER UNIQUE,
                Title TEXT,
                Artists TEXT,
                Producers TEXT,
                Release_Year INTEGER,
                Release_Month INTEGER,
                Release_Day INTEGER,
                Image_URL TEXT,
                Language TEXT,
                Tags TEXT,
                Pageviews TEXT,
                Path TEXT,
                Tagged INTEGER DEFAULT 0)"""
        )


def initialize_crawl_database():
    create_artist_table()
    create_songs_table()
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_crawl ON Artists (Crawled)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tags ON Songs (Tagged)")
        cursor.execute("PRAGMA journal_mode=WAL")
        conn.commit()
