import pandas as pd
import numpy as np
import requests
import xml.etree.ElementTree as ET
import os

def pull_feeds(rss_urls, xml_dir="parse-podcast-index/data/current-rss-feeds"):
    def setup_xml_dir(xml_dir):
        os.makedirs(xml_dir, exist_ok=True)

    def pull_rss_feed(rss_url):
        response = requests.get(rss_url)
        if response.status_code == 200:
            xml_body = response.content
            return xml_body
        else:
            print(f"Failed to fetch RSS feed: {response.status_code}")
            return None
    
    def write_xml(xml_body, xml_dir, podcast_num):
        # we use numbered filenames instead of the title because podcast titles (especially in ES) can contain unicode characters that are not valid in filenames
        xml_file_path = os.path.join(xml_dir, f"podcast_{podcast_num}.xml")
        with open(xml_file_path, "wb") as f:
            f.write(xml_body)
        return xml_file_path
    
    setup_xml_dir(xml_dir)

    xml_file_paths = []

    for podcast_num, rss_url in enumerate(rss_urls):
        xml_body = pull_rss_feed(rss_url)
        if xml_body:
            xml_file_path = write_xml(xml_body, xml_dir, podcast_num)
            xml_file_paths.append(xml_file_path)
    
    return xml_file_paths

def parse_rss_feeds(xml_paths, num_episodes=200):
    def parse_duration(duration_str):
        # a float of the seconds of the duration is returned
        if duration_str is None:
            return np.nan

        text = duration_str.strip()
        if ":" not in text:
            return float(text)

        seconds = 0
        
        # handle hh:mm:ss format
        if len(text.split(":")) == 3:
            h, m, s = map(int, text.split(":"))
            seconds = h * 3600 + m * 60 + s
        elif len(text.split(":")) == 2:
            m, s = map(int, text.split(":"))
            seconds = m * 60 + s
        return float(seconds)
    
    podcast_episodes = []

    for xml_path in xml_paths:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        podcast_title = root.findall("channel")[0].findall("title")[0].text

        for counter, episode in enumerate(root.findall("channel")[0].findall("item")[:num_episodes]):  # Get the latest num_episodes episodes
            title = episode.findall("title")[0].text if episode.findall("title") else "Unknown Title"
            pub_date = episode.findall("pubDate")[0].text
            mp3_url = episode.findall("enclosure")[0].attrib.get("url")
            itunes_duration = parse_duration(episode.findall("{*}duration")[0].text)

            podcast_episodes.append({
                "podcast_title": podcast_title,
                "episode_title": title,
                "episode_mp3_url": mp3_url,
                "episode_duration": itunes_duration,
                "feed_number": counter,  # Assuming the latest episode is the last one in the feed
                "processed": False
            })
    
    return podcast_episodes

def collect_episodes(rss_df, episodes_per_podcast=200):
    podcast_df = pd.DataFrame(columns=["podcast_title", "episode_title", "episode_mp3_url", "episode_duration", "feed_number", "processed"])

    xml_file_paths = pull_feeds(rss_df["rss_url"])

    podcast_episode_list = parse_rss_feeds(xml_file_paths, num_episodes=episodes_per_podcast)

    for episode in podcast_episode_list:
        podcast_df = pd.concat([podcast_df, pd.DataFrame([episode])], ignore_index=True)

    return podcast_df

def main():
    xml_path_df = pd.read_parquet("parse-podcast-index/data/podcast_rss_feeds.parquet")

    export_path = "parse-podcast-index/data/podcast_episodes.parquet"

    podcast_df = collect_episodes(xml_path_df)

    print("Total podcast episodes collected:")
    print(len(podcast_df["episode_mp3_url"].unique()))

    print("Unique podcast titles collected:")
    print(len(podcast_df["podcast_title"].unique()))

    # Export the collected podcast episodes to a parquet file
    podcast_df.to_parquet(export_path, index=False)
    print(f"Exported podcast episodes to {export_path}.")

if __name__ == "__main__":
    main()