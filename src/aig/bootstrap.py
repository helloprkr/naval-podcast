from __future__ import annotations
import re
import os
import time
import json
import urllib.parse
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import requests
import feedparser
import srt
from bs4 import BeautifulSoup
from readability import Document
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound
import pandas as pd
from .utils import ensure_dir, iso, slugify_label, clean_text

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) AIG/1.0 (+https://nav.al/podcast)"}
SITE_FEED = "https://nav.al/podcast/feed"

def _get(url: str, timeout: float = 20.0) -> requests.Response:
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    return r

def _parse_nav_page(url: str) -> Tuple[str, Optional[str], Optional[str]]:
    """Return (iso_date, youtube_url, plain_transcript_or_none)."""
    r = _get(url)
    html = r.text
    doc = Document(html)
    summary = doc.summary(html_partial=True)
    soup = BeautifulSoup(summary, "lxml")
    # Date: look for patterns like 'Apr 8 2022' or 'Jul 15 2025'
    m = re.search(r"([A-Z][a-z]{2} \d{1,2} \d{4})", soup.get_text(separator=" ", strip=True))
    date_iso = iso(m.group(1)) if m else ""
    # YouTube link
    yt = None
    for a in soup.find_all("a", href=True):
        if "youtu" in a["href"]:
            yt = a["href"]
            break
    # Transcript: after a heading containing "Transcript", or the whole main text if not found
    transcript = None
    h2s = soup.find_all(re.compile("^h[12]$"))
    anchor = None
    for h in h2s:
        if "transcript" in h.get_text(strip=True).lower():
            anchor = h
            break
    if anchor:
        # gather siblings until next H2/H1
        texts = []
        for sib in anchor.find_all_next():
            if sib.name and re.match(r"^h[12]$", sib.name, re.I):
                break
            texts.append(sib.get_text(" ", strip=True))
        transcript = clean_text(" ".join(texts))
    else:
        transcript = clean_text(soup.get_text(" ", strip=True))
    # Keep it reasonable
    if len(transcript) < 200:
        transcript = None
    return date_iso, yt, transcript

def _slug_from_url(url: str) -> str:
    p = urllib.parse.urlparse(url)
    slug = p.path.strip("/").split("/")[-1] or "episode"
    return slugify_label(slug)

def _youtube_id(yt_url: str) -> Optional[str]:
    try:
        if "youtu.be/" in yt_url:
            return yt_url.split("youtu.be/")[1].split("?")[0].split("/")[0]
        if "youtube.com" in yt_url:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(yt_url).query)
            if "v" in q:
                return q["v"][0]
    except Exception:
        pass
    return None

def _to_srt(items: List[Dict]) -> str:
    entries = []
    for i, it in enumerate(items, start=1):
        start = it.get("start", 0.0)
        dur = it.get("duration", 2.0)
        end = start + max(dur, 0.5)
        s = srt.Subtitle(
            index=i,
            start=srt.srt_timestamp_to_timedelta(
                f"{int(start//3600):02}:{int((start%3600)//60):02}:{int(start%60):02},{int((start*1000)%1000):03}"
            ),
            end=srt.srt_timestamp_to_timedelta(
                f"{int(end//3600):02}:{int((end%3600)//60):02}:{int(end%60):02},{int((end*1000)%1000):03}"
            ),
            content=it.get("text", "").replace("\n", " ")
        )
        entries.append(s)
    return srt.compose(entries)

def _fetch_from_archive() -> List[Dict]:
    """Fetch episodes from the archive page."""
    try:
        print("[bootstrap] Fetching from archive page...")
        archive_html = _get("https://nav.al/archive").text
        soup = BeautifulSoup(archive_html, 'lxml')
        
        entries = []
        # Look for all links that could be episodes
        for a in soup.find_all('a', href=True):
            href = a.get('href', '')
            # Filter for potential episode URLs
            if (href.startswith('https://nav.al/') and 
                not any(skip in href.lower() for skip in ['/archive', '/podcast', '/wp-', '/tag/', '/category/', '.jpg', '.png', 'feed', 'about']) and
                len(href.split('/')) > 3):  # Has a slug after domain
                
                title = a.get_text(strip=True)
                if title and len(title) > 5:  # Skip very short link texts
                    entries.append({
                        'title': title,
                        'link': href,
                        'published': ''
                    })
        
        print(f"[bootstrap] Found {len(entries)} potential episodes from archive")
        return entries
        
    except Exception as e:
        print(f"[bootstrap] Archive fetch error: {e}")
        return []

def _fetch_all_episodes_ajax() -> List[Dict]:
    """Fetch all episodes using WordPress AJAX pagination."""
    all_entries = []
    page = 1
    
    while True:
        try:
            # Make AJAX request for more posts
            data = {
                'action': 'load_more_posts',
                'page_number': str(page),
                'cat_id': '6'  # Category ID for podcast
            }
            
            print(f"[bootstrap] Fetching AJAX page {page}...")
            response = requests.post(
                'https://nav.al/wp-admin/admin-ajax.php',
                data=data,
                headers=UA,
                timeout=20.0
            )
            
            if not response.text or response.text.strip() == '0':
                # No more content
                break
                
            # Parse the HTML response
            soup = BeautifulSoup(response.text, 'lxml')
            
            # Find episode links (they have 'More' links pointing to episode pages)
            found_any = False
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                link_text = link.get_text(strip=True)
                
                # Look for "More" links that point to episode pages
                if (link_text.lower() in ['more', 'read more'] and 
                    href.startswith('https://nav.al/') and 
                    not any(skip in href for skip in ['/podcast', '/archive', '/wp-', '.jpg', '.png', '/tag/', '/category/'])):
                    
                    # Extract title from context if possible
                    title = ''
                    # Look for the parent article/post container
                    parent = link.find_parent(['article', 'div'], class_=['post', 'type-post', 'hentry'])
                    if parent:
                        # Try to find title in various places
                        title_elem = parent.find(['h2', 'h3', 'h4'], class_=['entry-title', 'post-title'])
                        if title_elem:
                            title = title_elem.get_text(strip=True)
                        else:
                            # Try to get first heading
                            heading = parent.find(['h2', 'h3', 'h4'])
                            if heading:
                                title = heading.get_text(strip=True)
                    
                    all_entries.append({
                        'title': title,
                        'link': href,
                        'published': ''
                    })
                    found_any = True
            
            if not found_any:
                # No episodes found on this page
                break
                
            page += 1
            time.sleep(0.5)  # Be polite to the server
            
        except Exception as e:
            print(f"[bootstrap] AJAX page {page} error: {e}")
            break
    
    # Deduplicate
    seen = set()
    unique_entries = []
    for entry in all_entries:
        if entry['link'] not in seen:
            seen.add(entry['link'])
            unique_entries.append(entry)
    
    return unique_entries

def fetch_catalog(out_dir: str, limit: int = 0, prefer_srt: bool = True) -> Tuple[pd.DataFrame, str]:
    """Fetch Naval catalog from site feed + episode pages, write episodes.csv + transcripts/."""
    data_dir = os.path.join(out_dir)
    tx_dir = os.path.join(out_dir, "transcripts")
    ensure_dir(tx_dir)
    print(f"[bootstrap] Fetching feed: {SITE_FEED}")
    entries: List[Dict] = []
    try:
        fp = feedparser.parse(SITE_FEED)
        if fp.bozo and not fp.entries:
            print("[bootstrap] Feed parse warning; falling back to scraping /podcast list.")
            entries = []
        else:
            for e in fp.entries:
                entries.append({
                    "title": e.get("title", ""),
                    "link": e.get("link", ""),
                    "published": e.get("published", "")
                })
    except Exception as e:
        print(f"[bootstrap] Feed error: {e} — fallback to scraping.")
        entries = []
    
    # Always try to get more episodes from AJAX and archive
    # even if RSS worked (RSS might be limited)
    if len(entries) < 50:  # If RSS has fewer than 50 episodes
        print(f"[bootstrap] RSS only has {len(entries)} episodes, fetching more from website...")
        ajax_entries = _fetch_all_episodes_ajax()
        archive_entries = _fetch_from_archive()
        
        # Merge all sources
        all_links = {e['link'] for e in entries}
        for e in ajax_entries + archive_entries:
            if e['link'] not in all_links:
                entries.append(e)
                all_links.add(e['link'])

    # Fallback: scrape /podcast list including AJAX pages
    if not entries:
        print("[bootstrap] RSS feed empty, fetching from website...")
        # First get the initial page
        idx = _get("https://nav.al/podcast").text
        soup = BeautifulSoup(idx, "lxml")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.startswith("https://nav.al/") and a.get_text(strip=True) in {"More", "more"}:
                entries.append({"title": "", "link": href, "published": ""})
        
        # Now fetch all pages via AJAX
        ajax_entries = _fetch_all_episodes_ajax()
        entries.extend(ajax_entries)
        
        # Also try fetching from archive page
        archive_entries = _fetch_from_archive()
        entries.extend(archive_entries)
        
        # Unique
        seen = set()
        entries = [e for e in entries if not (e["link"] in seen or seen.add(e["link"]))]

    print(f"[bootstrap] Found {len(entries)} total episodes")
    
    if limit > 0:
        print(f"[bootstrap] Limiting to {limit} episodes")
        entries = entries[:limit]

    rows = []
    for i, e in enumerate(entries, start=1):
        url = e["link"]
        title = e["title"]
        pub = e["published"]
        try:
            date_iso, yt, transcript = _parse_nav_page(url)
            if not title:
                # try to get title from <title> tag
                try:
                    r = _get(url)
                    soup = BeautifulSoup(r.text, "lxml")
                    title = soup.title.get_text().strip()
                except Exception:
                    title = url.rsplit("/", 1)[-1]
            date = iso(date_iso) if date_iso else (iso(pub) if pub else "")
            eid = _slug_from_url(url)
            # Transcript priority: YouTube SRT (if available), else page transcript
            wrote = None
            if prefer_srt and yt:
                vid = _youtube_id(yt)
                if vid:
                    try:
                        tlist = YouTubeTranscriptApi.list_transcripts(vid)
                        tr = None
                        for lang in ("en", "en-US", "en-GB"):
                            try:
                                tr = tlist.find_transcript([lang])
                                break
                            except Exception:
                                continue
                        if not tr:
                            try:
                                tr = tlist.find_generated_transcript(["en"])
                            except Exception:
                                tr = None
                        if tr:
                            items = tr.fetch()
                            srt_text = _to_srt(items)
                            with open(os.path.join(tx_dir, f"{eid}.srt"), "w", encoding="utf-8") as f:
                                f.write(srt_text)
                            wrote = "srt"
                    except (TranscriptsDisabled, NoTranscriptFound):
                        pass
                    except Exception:
                        pass
            if not wrote and transcript:
                with open(os.path.join(tx_dir, f"{eid}.txt"), "w", encoding="utf-8") as f:
                    f.write(transcript)
                wrote = "txt"
            rows.append({"episode_id": eid, "title": title, "date": date or "", "url": url})
            print(f"[bootstrap] {i:03d} {eid}  {date or '????-??-??'}  ({wrote or 'no-transcript'})")
        except Exception as ex:
            print(f"[bootstrap] WARN: failed {url}: {ex}")

        time.sleep(0.2)  # be polite

    episodes_df = pd.DataFrame(rows).drop_duplicates(subset=["episode_id"]).sort_values("date")
    ensure_dir(out_dir)
    episodes_path = os.path.join(out_dir, "episodes.csv")
    episodes_df.to_csv(episodes_path, index=False)
    print(f"[bootstrap] Wrote {episodes_path} ({len(episodes_df)} episodes)")
    return episodes_df, tx_dir