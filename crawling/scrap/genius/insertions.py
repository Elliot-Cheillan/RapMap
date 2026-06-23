import sqlite3
import json
import pandas as pd
import sys

sys.path.append("..")
from config import DB_PATH


def choose_next_artist(max_depth):
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        next_artist = cursor.execute(
            "SELECT ID_Genius, Depth, Name FROM Artists WHERE Crawled = 0 AND Depth <= ?",
            (max_depth,),
        ).fetchone()
        if not next_artist:
            print("All artists inserted !!")
            return None
        cursor.execute(
            "UPDATE Artists SET Crawled = 2 Where ID_Genius = ?", (next_artist[0],)
        )
        conn.commit()
    return next_artist


def insert_new_artists(artists):
    if not artists:
        return None
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        artists_ids = set(
            pd.read_sql_query("SELECT ID_Genius FROM Artists", conn)["ID_Genius"]
        )
        for artist in artists:
            if artist["id"] in artists_ids:
                continue
            cursor.execute(
                """INSERT OR IGNORE INTO Artists (ID_Genius, Name, Depth, Image_URL) 
                    VALUES (?, ?, ?, ?)""",
                (artist["id"], artist["name"], artist["depth"], artist["image_url"]),
            )
        conn.commit()


def update_artist_data(data_artist):
    if data_artist.get("status") == "error":
        with sqlite3.connect(DB_PATH, timeout=30) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Artists SET Crawled = 4 WHERE ID_Genius = ?",
                (data_artist["id"],),
            )
            conn.commit()
        return None

    if data_artist.get("status") == "filtered":
        with sqlite3.connect(DB_PATH, timeout=30) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Artists SET Crawled = 3 WHERE ID_Genius = ?",
                (data_artist["id"],),
            )
            conn.commit()
        return None

    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """UPDATE Artists SET
            Name = ?,
            Language = ?,
            Songs_Total_Number = ?,
            Feats_Total_Number = ?,
            Feats_Primary_Artist_Number = ?,
            Feats_Featured_Artist_Number = ?,
            Crawled = 1
            WHERE ID_Genius = ?""",
            (
                data_artist["name"],
                data_artist["language"],
                data_artist["songs_count"],
                data_artist["total_collabs"],
                data_artist["primary_artist_feats_count"],
                data_artist["feat_appearances_count"],
                data_artist["id"],
            ),
        )
        conn.commit()


def insert_songs_data(songs):
    if not songs:
        return None
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        for song in songs:
            artists = json.dumps(song["all_artists"])
            producers = json.dumps(song["producers"])

            cursor.execute(
                """INSERT OR IGNORE INTO Songs
                (ID_Genius, Title, Path, Artists, Producers, Release_Year, Release_Month, Release_Day, Image_URL, Language, Pageviews)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    song["genius_id"],
                    song["title"],
                    song["path"],
                    artists,
                    producers,
                    song.get("release_year"),
                    song.get("release_month"),
                    song.get("release_day"),
                    song.get("image_url"),
                    song.get("language"),
                    song.get("pageviews", 0),
                ),
            )
        conn.commit()


def choose_next_songs_batch(limit=500):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT ID_Genius, Title, Path FROM Songs WHERE Tagged = 0 LIMIT ?",
            (limit,),
        ).fetchall()
        if rows:
            ids = [r[0] for r in rows]
            conn.execute(
                f"UPDATE Songs SET Tagged = 2 WHERE ID_Genius IN ({','.join('?'*len(ids))})",
                ids,
            )
            conn.commit()
    return rows


def insert_tags(song_id, song_name, tags):
    with sqlite3.connect(DB_PATH) as conn:
        if tags == "error":
            conn.execute("UPDATE Songs SET Tagged = 4 WHERE ID_Genius = ?", (song_id,))
            print(f"Erreur : {song_name}")
        else:
            conn.execute(
                "UPDATE Songs SET Tagged = 1, Tags = ? WHERE ID_Genius = ?",
                (json.dumps(tags), song_id),
            )
            print(f"OK : {song_name}")
        conn.commit()
