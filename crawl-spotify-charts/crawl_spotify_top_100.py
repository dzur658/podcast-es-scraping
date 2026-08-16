import asyncio
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from crawl4ai.extraction_strategy import JsonCssExtractionStrategy
import json
import os
import re

schema = {
    "name": "spotify_podcast_charts",
    "baseSelector": "div.PodcastListRow_row__6_l_q",   # or "div[class*='PodcastListRow_row']"
    "fields": [
        {
            "name": "rank",
            "selector": "div.PodcastListRow_rank__e1MyL span, div[class*='PodcastListRow_rank'] span",
            "type": "text"
        },
        {
            "name": "podcast_name",
            "selector": "div.PodcastListRow_content__FsuCu span.encore-text-title-extra-small, "
                        "div[class*='PodcastListRow_content'] span[class*='title-extra-small']",
            "type": "text"
        },
        {
            "name": "author",
            "selector": "div.PodcastListRow_content__FsuCu span.encore-text-body-medium, "
                        "div[class*='PodcastListRow_content'] span[class*='body-medium']",
            "type": "text"
        }
    ]
}

async def scrape_spotify_charts(url: str):
    browser_config = BrowserConfig(
        headless=True,
        verbose=False,
        # extra_args=["--disable-blink-features=AutomationControlled"]  # optional stealth
    )

    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        extraction_strategy=JsonCssExtractionStrategy(schema, verbose=True),
        wait_for="css:div.PodcastListRow_row__6_l_q, div[class*='PodcastListRow_row']",  # wait until rows appear
        page_timeout=10000,
        scan_full_page=True,
        scroll_delay=0.5,
        magic=True,  # helps with some anti-bot / dynamic sites
    )

    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url=url, config=run_config)

        if result.success:
            data = json.loads(result.extracted_content)
            # clean up
            cleaned = []
            for item in data:
                name = (item.get("podcast_name") or "").strip()
                author = (item.get("author") or "").strip()
                if name and author and author.lower() != "top podcasts":
                    cleaned.append({
                        # purposefully crash script if rank is not an integer, to catch unexpected data
                        "rank": int(item.get("rank")),
                        "podcast_name": re.sub(r'\s+', ' ', str(name)).strip(),
                        "author": re.sub(r'\s+', ' ', str(author)).strip()
                    })
            return cleaned
        else:
            print("Crawl failed:", result.error_message)
            return []

def main():
    path_root = "./crawl-spotify-charts/data"
    data_path = "es_spotify_charts.jsonl"

    # create data dir if not os.path.exists("data"):
    os.makedirs(path_root, exist_ok=True)

    spotify_charts_path = os.path.join(path_root, data_path)

    target_countries = {
        "argentina": "https://podcastcharts.byspotify.com/ar/top-podcasts",
        "chile": "https://podcastcharts.byspotify.com/cl/top-podcasts",
        "colombia": "https://podcastcharts.byspotify.com/co/top-podcasts",
        "mexico": "https://podcastcharts.byspotify.com/mx/top-podcasts",
        "spain": "https://podcastcharts.byspotify.com/es/top-podcasts"
    }

    for country in target_countries:
        print(f"\nScraping top podcasts for {country}...")
        podcasts = asyncio.run(scrape_spotify_charts(target_countries[country]))

        complete_json_object = {
            "country": country,
            "podcasts": podcasts
        }
        
        with open(spotify_charts_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(complete_json_object, ensure_ascii=False) + "\n")

if __name__ == "__main__":
    main()
        