#!/bin/bash

# the orchestrator script will prepare all data before being passed to VibeVoice

# sync uv environment first
echo "1. Syncing uv environment..."
uv sync

# install chromium for playwright scraping
# note we install the full version since we use crawl4ai to force the whole page to load before scraping
echo "2. Installing headless chromium for playwright..."
playwright install chromium

# run the crawl
echo "3. Beginning the Spotify Charts crawl..."
uv run crawl-spotify-charts/crawl_spotify_top_100.py

# fetch data with podcast index
# NOTE: ensure a .env file with `PI_API_KEY_NAME` and `PI_API_SECRET` is present
# Also make sure to change the user agent to something unique in podcast_index_fetching.py
# expect this to take ~20 minutes due to aggressive backoffs on the API, see the associated Jupyter notebook for more details on the backoff strategy
echo "4. Fetching data from Podcast Index..."
echo "NOTE: ensure environment variable API key details are set or this will fail!"
uv run parse-podcast-index/podcast_index_fetching.py

# get the latest episodes from the RSS feeds of the podcasts
echo "5. Getting the latest [200] episodes from the RSS feeds of the podcasts..."
uv run parse-podcast-index/latest_episodes_mp3.py