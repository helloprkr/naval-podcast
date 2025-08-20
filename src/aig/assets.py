"""
Assets module for downloading media and creating video cuts.

Handles downloading source videos and creating cross-cut compilations using ffmpeg.
"""

import subprocess
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import pandas as pd
import logging

logger = logging.getLogger(__name__)


def check_dependencies() -> Tuple[bool, List[str]]:
    """
    Check if required external tools are available.
    
    Returns:
        Tuple of (all_available, list_of_missing_tools)
    """
    required = ['ffmpeg', 'yt-dlp']
    missing = []
    
    for tool in required:
        try:
            subprocess.run([tool, '--version'], capture_output=True, check=False)
        except FileNotFoundError:
            missing.append(tool)
    
    return len(missing) == 0, missing


def download_media(
    episodes_csv: str,
    assets_dir: str,
    max_items: int = 0,
    quality: str = "720p"
) -> Dict[str, str]:
    """
    Download media files for episodes using yt-dlp.
    
    Args:
        episodes_csv: Path to episodes CSV with youtube_url column
        assets_dir: Directory to save downloaded media
        max_items: Maximum number of items to download (0 = all)
        quality: Video quality to download
    
    Returns:
        Dictionary mapping episode_id to local media path
    """
    episodes_df = pd.read_csv(episodes_csv)
    assets_path = Path(assets_dir)
    assets_path.mkdir(parents=True, exist_ok=True)
    
    asset_map = {}
    downloaded = 0
    
    for _, episode in episodes_df.iterrows():
        if max_items > 0 and downloaded >= max_items:
            break
        
        episode_id = episode.get('episode_id', '')
        youtube_url = episode.get('youtube_url', '')
        
        if not youtube_url or not episode_id:
            continue
        
        # Check if already downloaded
        output_path = assets_path / f"{episode_id}.mp4"
        if output_path.exists():
            asset_map[episode_id] = str(output_path)
            logger.info(f"Already have {episode_id}")
            continue
        
        # Download with yt-dlp
        cmd = [
            'yt-dlp',
            '-f', f'best[height<={quality[:-1]}]/best',  # Quality selection
            '-o', str(output_path),
            '--quiet',
            '--no-warnings',
            '--extract-audio',
            '--audio-format', 'mp4',
            youtube_url
        ]
        
        try:
            logger.info(f"Downloading {episode_id} from {youtube_url}")
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            asset_map[episode_id] = str(output_path)
            downloaded += 1
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to download {episode_id}: {e.stderr}")
        except Exception as e:
            logger.error(f"Error downloading {episode_id}: {e}")
    
    return asset_map


def create_concat_file(
    clips_df: pd.DataFrame,
    asset_map: Dict[str, str],
    concat_path: str
) -> bool:
    """
    Create ffmpeg concat file for video assembly.
    
    Args:
        clips_df: DataFrame with clips (episode_id, start_s, end_s)
        asset_map: Map of episode_id to media file path
        concat_path: Path to write concat file
    
    Returns:
        True if successful
    """
    lines = []
    
    for _, clip in clips_df.iterrows():
        episode_id = clip['episode_id']
        
        if episode_id not in asset_map:
            logger.warning(f"Missing media for {episode_id}")
            continue
        
        media_path = asset_map[episode_id]
        start_s = clip['start_s']
        end_s = clip['end_s']
        duration = end_s - start_s
        
        # Add to concat file
        lines.append(f"file '{media_path}'")
        lines.append(f"inpoint {start_s}")
        lines.append(f"outpoint {end_s}")
        lines.append(f"duration {duration}")
    
    if not lines:
        return False
    
    # Write concat file
    with open(concat_path, 'w') as f:
        f.write('\n'.join(lines))
    
    return True


def ffmpeg_cutlist(
    edl_csv: str,
    asset_map: Dict[str, str],
    output_path: str,
    transition: str = "fade",
    transition_duration: float = 0.5
) -> bool:
    """
    Create cross-cut video from EDL using ffmpeg.
    
    Args:
        edl_csv: Path to EDL/picks CSV
        asset_map: Map of episode_id to media file path
        output_path: Path for output video
        transition: Type of transition between clips
        transition_duration: Duration of transitions in seconds
    
    Returns:
        True if successful
    """
    clips_df = pd.read_csv(edl_csv)
    
    if clips_df.empty:
        logger.error("No clips in EDL")
        return False
    
    # Create temporary directory for processing
    temp_dir = Path(output_path).parent / "temp_cuts"
    temp_dir.mkdir(exist_ok=True)
    
    try:
        # Extract individual clips
        clip_files = []
        for i, (_, clip) in enumerate(clips_df.iterrows()):
            episode_id = clip['episode_id']
            
            if episode_id not in asset_map:
                logger.warning(f"Skipping {episode_id} - no media file")
                continue
            
            media_path = asset_map[episode_id]
            start_s = clip['start_s']
            end_s = clip['end_s']
            duration = end_s - start_s
            
            # Output path for this clip
            clip_path = temp_dir / f"clip_{i:03d}.mp4"
            
            # Extract clip with ffmpeg
            cmd = [
                'ffmpeg',
                '-i', media_path,
                '-ss', str(start_s),
                '-t', str(duration),
                '-c', 'copy',  # Fast copy without re-encoding
                '-y',  # Overwrite
                str(clip_path)
            ]
            
            subprocess.run(cmd, capture_output=True, check=True)
            clip_files.append(str(clip_path))
        
        if not clip_files:
            logger.error("No clips extracted")
            return False
        
        # Create concat list
        concat_file = temp_dir / "concat.txt"
        with open(concat_file, 'w') as f:
            for clip_file in clip_files:
                f.write(f"file '{clip_file}'\n")
        
        # Concatenate all clips
        cmd = [
            'ffmpeg',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(concat_file),
            '-c', 'copy',
            '-y',
            output_path
        ]
        
        subprocess.run(cmd, capture_output=True, check=True)
        logger.info(f"Created video: {output_path}")
        
        return True
        
    except subprocess.CalledProcessError as e:
        logger.error(f"ffmpeg error: {e.stderr}")
        return False
    except Exception as e:
        logger.error(f"Error creating video: {e}")
        return False
    finally:
        # Clean up temp files
        if temp_dir.exists():
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)


def create_thumbnail(
    video_path: str,
    output_path: str,
    timestamp: float = 5.0
) -> bool:
    """
    Extract thumbnail from video.
    
    Args:
        video_path: Path to video file
        output_path: Path for thumbnail image
        timestamp: Time in seconds to extract frame
    
    Returns:
        True if successful
    """
    try:
        cmd = [
            'ffmpeg',
            '-i', video_path,
            '-ss', str(timestamp),
            '-vframes', '1',
            '-vf', 'scale=1280:720',
            '-y',
            output_path
        ]
        
        subprocess.run(cmd, capture_output=True, check=True)
        return True
    except:
        return False


def get_video_info(video_path: str) -> Optional[Dict]:
    """
    Get video metadata using ffprobe.
    
    Args:
        video_path: Path to video file
    
    Returns:
        Dictionary with video info or None
    """
    try:
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            video_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        return json.loads(result.stdout)
    except:
        return None