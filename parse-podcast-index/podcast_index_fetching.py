import os
from dotenv import load_dotenv
import requests
import time
import hashlib
import json
import pandas as pd
from tqdm import tqdm

load_dotenv(".env")

# load API keys from the .env file
API_KEY_NAME = os.getenv("PI_API_KEY_NAME")
API_SECRET = os.getenv("PI_API_SECRET")

# reccomended to replace with a unique named for PodcastIndex Servers
USER_AGENT = "ES Podcast Indexer"

# path to the spotify data file
spotify_data = "./crawl-spotify-charts/data/es_spotify_charts.jsonl"

def search_podcast_index(query, author):
    api_query = query.replace(" ", "+")

    url = "https://api.podcastindex.org/api/1.0/search/bytitle?q=" + api_query

    epoch_time = int(time.time())

    data_to_hash = str(API_KEY_NAME) + str(API_SECRET) + str(epoch_time)

    sha_1 = hashlib.sha1(data_to_hash.encode()).hexdigest()

    headers = {
        'X-Auth-Date': str(epoch_time),
        'X-Auth-Key': str(API_KEY_NAME),
        'Authorization': sha_1,
        'User-Agent': USER_AGENT
    }

    # send request
    r = requests.post(url, headers=headers)

    if r.status_code == 200:
        # print(f"Received response for query: {query}")
        json_response = json.loads(r.text)

        for show in json_response.get("feeds"):
            if show.get("author").lower() == author.lower():
                rss_url = show.get("url")
                podcast_language = show.get("language")
                return (rss_url, podcast_language)
        print(f"Author did not match for show {query}. Correct show not found.")
        return (None, None)
    else:
        print(f"Failed to fetch data for query: {query}. Status code: {r.status_code}")
        # print(r.text)
        return (None, None)

def main():
    path_root = "./parse-podcast-index/data"
    export_path = "./parse-podcast-index/data/podcast_rss_feeds.parquet"

    # create data dir if not os.path.exists("data"):
    os.makedirs(path_root, exist_ok=True)

    podcast_df = pd.DataFrame(columns=['country', 'language', 'podcast_title', 'rss_url'])

    with open(spotify_data, 'r') as f:
        # country
        for line in f:
            data = json.loads(line)
            podcasts = data.get("podcasts")
            country = data.get("country")
            print(f"Searching for top 100 from {country}...")
            # top 100 in the country
            for podcast in tqdm(podcasts):
                podcast_title = podcast.get("podcast_name")
                podcast_author = podcast.get("author")
                # print(f"Searching for podcast: {podcast_title}")
                rss_url, podcast_language = search_podcast_index(podcast_title, podcast_author)
                podcast_df = pd.concat([podcast_df, pd.DataFrame({'country': [country], 'language': [podcast_language], 'podcast_title': [podcast_title], 'rss_url': [rss_url if rss_url != None else "None"]})], ignore_index=True)
                # 2 second backoff
                time.sleep(2)

    
    print("Finished searching for all podcasts.")
    print("Podcasts missing RSS URLs:")
    print(podcast_df[podcast_df['rss_url'] == "None"]['rss_url'].count())
    print("Missing Podcast URLs by Country:")

    none_by_country = (
    podcast_df[podcast_df["rss_url"].eq("None")]
    .groupby("country")
    .size()
    .sort_values(ascending=False)
    )

    print(none_by_country)

    print("Dropping podcasts with missing RSS URLs...")
    export_df = podcast_df[podcast_df['rss_url'] != "None"]

    print("Dropping podcasts that are not in Spanish...")

    export_df = export_df[export_df['language'].str.contains("es")]

    # drop Catalan as well
    export_df = export_df[~export_df['language'].str.contains("ca")]

    print("Remaining dialects:")
    print(pd.unique(export_df['language']))

    final_export_df = export_df.drop_duplicates(subset=['podcast_title'])
    print(f"Exporting {len(final_export_df['rss_url'])} unique podcasts to parquet...")

    final_export_df.to_parquet(export_path, index=False)
    print("Exported to podcast_rss_feeds.parquet")

if __name__ == "__main__":
    main()