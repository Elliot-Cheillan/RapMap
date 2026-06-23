import sqlite3
import time
from threading import Thread, Lock
import sys
import asyncio
from playwright.async_api import async_playwright


sys.path.append("..")
from scrap.genius import (
    insert_new_artists,
    insert_songs_data,
    choose_next_artist,
    update_artist_data,
    scrap_artist,
    insert_tags,
    choose_next_songs_batch,
    get_song_tags,
)
from config import DB_PATH


db_lock = Lock()
CONCURRENCY = 5


proxies = []  # insert your proxie's URLS


tokens = []  # Insert your genius token or tokens if you have multiple accounts


def pipeline_crawling_one_artist(max_depth, proxy, token):
    with db_lock:
        row = choose_next_artist(max_depth)
    if row is None:
        return None

    genius_id, depth, artist_name = row
    start = time.time()

    songs_datas, data_artists, unique_artists = scrap_artist(
        genius_id, depth, proxy=proxy, token=token
    )

    insert_new_artists(unique_artists.values() if unique_artists else None)
    insert_songs_data(songs_datas)
    update_artist_data(data_artists)

    elapsed = time.time() - start
    if elapsed >= 60:
        print(f"{artist_name} and his songs scrapped in {elapsed/60:.1f} minutes !")
    else:
        print(f"{artist_name} and his songs scrapped in {elapsed:.2f} seconds !")

    return True


def worker_crawl(max_depth, proxy, token):
    while True:
        result = pipeline_crawling_one_artist(max_depth, proxy, token)
        if result is None:
            break


def pipeline_crawling(num_workers_per_proxy=5, max_depth=5):
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Artists SET Crawled = 0 WHERE Crawled = 2")
        conn.commit()
    threads = []
    for proxy, token in zip(proxies, tokens):
        for _ in range(num_workers_per_proxy):
            t = Thread(target=worker_crawl, args=(max_depth, proxy, token))
            t.start()
            threads.append(t)

    for t in threads:
        t.join()

    print(f"Depth {max_depth} finished !!")


async def worker_tag(worker_id, queue, context):
    while True:
        item = await queue.get()
        if item is None:
            queue.task_done()
            break
        song_id, song_name, song_path = item
        tags = await get_song_tags(context, song_path)
        insert_tags(song_id, song_name, tags)
        queue.task_done()


async def pipeline_tag(concurrency=CONCURRENCY):
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE Artists SET Crawled = 0 WHERE Crawled = 2")
        conn.commit()
    queue = asyncio.Queue(maxsize=concurrency * 2)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        contexts = [await browser.new_context() for _ in range(concurrency)]

        workers = [
            asyncio.create_task(worker_tag(i, queue, contexts[i]))
            for i in range(concurrency)
        ]

        while True:
            batch = choose_next_songs_batch(limit=200)
            if not batch:
                break
            for item in batch:
                await queue.put(item)

        for _ in range(concurrency):
            await queue.put(None)

        await asyncio.gather(*workers)
        await browser.close()

    print("All songs tagged !")
