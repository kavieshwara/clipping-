import copy
import glob
import json
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple


PLATFORMS = ["instagram", "tiktok", "youtube", "facebook", "linkedin", "x"]
POSTS_PER_DAY_MIN = 40
POSTS_PER_DAY_MAX = 70
STATE_PATH = os.path.join("data", "ops_state.json")


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def default_state() -> Dict:
    return {
        "content_assets": [],
        "clips": [],
        "platform_variants": [],
        "scheduled_posts": [],
        "publishing_jobs": [],
        "engagement_items": [],
        "analytics": [],
        "audit_log": [],
        "settings": {
            "provider_mode": "mock",
            "brand_voice": "Clear, energetic, expert, practical, and optimistic.",
            "approval_required": True,
            "caption_presets": [
                {"id": "preset_modern_yellow", "name": "Modern yellow box", "font": "Arial", "color": "#FFE45C", "background": "#000000", "bg_opacity": 0.42},
                {"id": "preset_clean_white", "name": "Clean white outline", "font": "Arial", "color": "#FFFFFF", "background": "transparent", "bg_opacity": 0},
            ],
            "hashtag_groups": {
                "growth": ["#ContentStrategy", "#CreatorEconomy", "#Shorts", "#BusinessGrowth"],
                "podcast": ["#PodcastClips", "#Reels", "#TikTokGrowth", "#YouTubeShorts"],
            },
            "schedule_presets": {
                "weekday_slots": ["09:00", "12:30", "16:00", "19:30", "22:00"],
                "timezone": "Asia/Kolkata",
            },
            "automation_rules": {
                "auto_generate_clips": True,
                "auto_generate_captions": True,
                "auto_create_platform_variants": True,
                "auto_fill_weekly_calendar": False,
                "auto_retry_failed_posts": True,
                "notify_approvals_needed": True,
                "notify_failed_posts": True,
                "notify_weekly_report_ready": True,
                "human_approval_before_publish": True,
            },
            "growth_targets": {
                "instagram": {"current": 327, "target_low": 6000, "target_high": 8000},
                "tiktok": {"current": 2280, "target_low": 12000, "target_high": 15000},
                "youtube": {"current": 860, "target_low": 2000, "target_high": 2500},
                "linkedin": {"current": 0, "target_low": 3000, "target_high": 3000},
                "facebook": {"current": 0, "target_low": 2000, "target_high": 3000},
                "x": {"current": 0, "target_low": 1500, "target_high": 2500},
            },
            "connected_accounts": {
                platform: {"status": "mock_connected", "mode": "mock", "last_checked": now_iso()}
                for platform in PLATFORMS
            },
        },
    }


def load_state(path: str = STATE_PATH) -> Dict:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            state = json.load(f)
    else:
        state = default_state()
        bootstrap_from_outputs(state)
        seed_engagement_and_analytics(state)
        save_state(state, path)
    normalize_state(state)
    return state


def save_state(state: Dict, path: str = STATE_PATH) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def normalize_state(state: Dict) -> None:
    base = default_state()
    for key, value in base.items():
        state.setdefault(key, copy.deepcopy(value))
    for key, value in base["settings"].items():
        state["settings"].setdefault(key, copy.deepcopy(value))


def log_event(state: Dict, action: str, details: Dict) -> None:
    state.setdefault("audit_log", []).insert(0, {
        "id": new_id("audit"),
        "timestamp": now_iso(),
        "action": action,
        "details": details,
    })
    state["audit_log"] = state["audit_log"][:250]


def bootstrap_from_outputs(state: Dict) -> None:
    metadata_paths = sorted(glob.glob(os.path.join("output", "*", "*_metadata.json")))
    for metadata_path in metadata_paths:
        try:
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        except Exception:
            continue

        shorts = metadata.get("shorts") or []
        if not shorts:
            continue

        job_id = os.path.basename(os.path.dirname(metadata_path))
        if any(asset.get("source_job_id") == job_id for asset in state["content_assets"]):
            continue

        title = os.path.basename(metadata_path).replace("_metadata.json", "")
        asset_id = new_id("asset")
        duration = max((float(item.get("end", 0)) for item in shorts), default=0)
        asset = {
            "id": asset_id,
            "title": title,
            "source_url": "",
            "source_type": "generated_output",
            "duration": duration,
            "transcript_available": bool(metadata.get("transcript")),
            "upload_date": now_iso(),
            "campaign": "Podcast Growth",
            "creator": "Imported Output",
            "status": "clips_generated",
            "source_job_id": job_id,
        }
        state["content_assets"].append(asset)

        base_name = title
        for index, short in enumerate(shorts, 1):
            clip_id = new_id("clip")
            raw_filename = f"{base_name}_clip_{index}.mp4"
            enhanced_filename = f"{base_name}_clip_{index}_social.mp4"
            enhanced_path = os.path.join("output", job_id, "enhanced", enhanced_filename)
            if os.path.exists(enhanced_path):
                video_url = f"/videos/{job_id}/enhanced/{enhanced_filename}"
            else:
                video_url = f"/videos/{job_id}/{raw_filename}"
            clip = {
                "id": clip_id,
                "asset_id": asset_id,
                "index": index,
                "title": short.get("video_title_for_youtube_short") or f"Clip {index}",
                "hook": short.get("viral_hook_text") or "",
                "caption": short.get("video_description_for_instagram") or short.get("video_description_for_tiktok") or "",
                "description": short.get("video_description_for_youtube_short") or "",
                "hashtags": extract_hashtags(short),
                "keywords": keywords_from_title(short.get("video_title_for_youtube_short", "")),
                "cta": "Follow for more practical growth ideas.",
                "start": short.get("start", 0),
                "end": short.get("end", 0),
                "duration": round(float(short.get("end", 0)) - float(short.get("start", 0)), 2),
                "aspect_ratio": "9:16",
                "status": "needs_review",
                "approval_status": "pending",
                "subtitle_status": "burned_in" if "/enhanced/" in video_url else "available",
                "creative_status": "captioned_music" if "/enhanced/" in video_url else "raw",
                "thumbnail_text": short.get("viral_hook_text") or "",
                "video_url": video_url,
                "created_at": now_iso(),
                "performance": seed_performance(index),
            }
            state["clips"].append(clip)
            ensure_variants_for_clip(state, clip_id)


def extract_hashtags(short: Dict) -> List[str]:
    text = " ".join(str(short.get(key, "")) for key in short.keys())
    tags = [part.strip(".,!?:;") for part in text.split() if part.startswith("#")]
    return list(dict.fromkeys(tags))[:10] or ["#Shorts", "#PodcastClips", "#Growth"]


def keywords_from_title(title: str) -> List[str]:
    ignored = {"the", "and", "for", "your", "with", "how", "why", "this", "that"}
    words = [w.strip("!?.,:;").lower() for w in title.split()]
    return [w for w in words if len(w) > 3 and w not in ignored][:8]


def seed_performance(index: int) -> Dict:
    base = 900 + index * 137
    return {
        "views": base,
        "reach": int(base * 0.82),
        "likes": int(base * 0.052),
        "comments": int(base * 0.011),
        "shares": int(base * 0.018),
        "saves": int(base * 0.014),
        "clicks": int(base * 0.006),
        "engagement_rate": round(0.07 + (index % 5) * 0.006, 3),
    }


def ensure_variants_for_clip(state: Dict, clip_id: str, platforms: Optional[List[str]] = None) -> List[Dict]:
    clip = find_one(state["clips"], clip_id)
    if not clip:
        return []
    platforms = platforms or PLATFORMS
    existing = {(v["clip_id"], v["platform"]) for v in state["platform_variants"]}
    variants = []
    for platform in platforms:
        if (clip_id, platform) in existing:
            continue
        variant = {
            "id": new_id("variant"),
            "clip_id": clip_id,
            "platform": platform,
            "title": platform_title(clip["title"], platform),
            "caption": platform_caption(clip, platform),
            "description": platform_description(clip, platform),
            "hashtags": platform_hashtags(clip, platform),
            "cta": clip.get("cta", ""),
            "aspect_ratio": "9:16" if platform in ["instagram", "tiktok", "youtube", "facebook"] else "1:1",
            "thumbnail_text": clip.get("thumbnail_text") or clip.get("hook"),
            "status": "draft",
            "duplicate_guard": unique_caption_key(clip_id, platform),
        }
        state["platform_variants"].append(variant)
        variants.append(variant)
    return variants


def platform_title(title: str, platform: str) -> str:
    if platform == "x":
        return title[:72]
    if platform == "linkedin":
        return f"Insight: {title}"[:110]
    return title[:95]


def platform_caption(clip: Dict, platform: str) -> str:
    hook = clip.get("hook") or clip.get("title")
    cta = clip.get("cta") or "Follow for more."
    suffix = {
        "instagram": "Save this and share it with a creator.",
        "tiktok": "Watch this before your next content move.",
        "youtube": "What would you do next?",
        "facebook": "Share this with your team.",
        "linkedin": "A practical takeaway for operators and creators.",
        "x": "Build smarter content systems.",
    }[platform]
    return f"{hook}. {suffix} {cta}"


def platform_description(clip: Dict, platform: str) -> str:
    description = clip.get("description") or clip.get("caption") or clip.get("title")
    if platform == "x":
        return description[:240]
    return description[:900]


def platform_hashtags(clip: Dict, platform: str) -> List[str]:
    base = clip.get("hashtags") or []
    extras = {
        "instagram": ["#Reels", "#CreatorEconomy"],
        "tiktok": ["#TikTokGrowth", "#ContentCreator"],
        "youtube": ["#Shorts", "#YouTubeShorts"],
        "facebook": ["#FacebookReels"],
        "linkedin": ["#ContentStrategy", "#BusinessGrowth"],
        "x": ["#ContentOps"],
    }[platform]
    return list(dict.fromkeys(base + extras))[:8]


def unique_caption_key(clip_id: str, platform: str) -> str:
    return f"{clip_id}:{platform}:{uuid.uuid4().hex[:6]}"


def find_one(items: List[Dict], item_id: str) -> Optional[Dict]:
    return next((item for item in items if item.get("id") == item_id), None)


def update_clip(state: Dict, clip_id: str, patch: Dict) -> Dict:
    clip = find_one(state["clips"], clip_id)
    if not clip:
        raise ValueError("Clip not found")
    allowed = {"title", "hook", "caption", "description", "hashtags", "keywords", "cta", "aspect_ratio", "approval_status", "status", "thumbnail_text"}
    for key, value in patch.items():
        if key in allowed:
            clip[key] = value
    if clip.get("approval_status") == "approved":
        clip["status"] = "approved"
    elif clip.get("approval_status") == "rejected":
        clip["status"] = "rejected"
    log_event(state, "clip.updated", {"clip_id": clip_id, "patch": patch})
    return clip


def create_content_asset(state: Dict, payload: Dict, mock_clips: bool = True) -> Dict:
    asset_id = new_id("asset")
    asset = {
        "id": asset_id,
        "title": payload.get("title") or "Imported Long-form Asset",
        "source_url": payload.get("source_url", ""),
        "source_type": payload.get("source_type", "youtube_url"),
        "duration": float(payload.get("duration", 3600)),
        "transcript_available": bool(payload.get("transcript_available", False)),
        "upload_date": now_iso(),
        "campaign": payload.get("campaign", "Growth Sprint"),
        "creator": payload.get("creator", "Content Team"),
        "status": "ingested",
        "source_job_id": payload.get("source_job_id", ""),
    }
    state["content_assets"].append(asset)
    if mock_clips:
        generate_mock_clips(state, asset_id, count=int(payload.get("clip_count", 14)))
        asset["status"] = "clips_generated"
    log_event(state, "content.imported", {"asset_id": asset_id, "mock_clips": mock_clips})
    return asset


def generate_mock_clips(state: Dict, asset_id: str, count: int = 14) -> List[Dict]:
    themes = [
        "The hook that stops the scroll",
        "A practical mistake creators make",
        "Why consistency compounds growth",
        "The distribution rule most teams miss",
        "A simple framework for better clips",
        "The best posting window to test",
        "How to turn one podcast into a campaign",
    ]
    clips = []
    for i in range(count):
        title = themes[i % len(themes)]
        clip = {
            "id": new_id("clip"),
            "asset_id": asset_id,
            "index": i + 1,
            "title": f"{title} #{i + 1}",
            "hook": title,
            "caption": f"{title}. Save this for your next content sprint.",
            "description": f"Mock-generated clip for local workflow testing: {title}.",
            "hashtags": ["#Shorts", "#ContentOps", "#Growth"],
            "keywords": ["content", "growth", "clips"],
            "cta": "Follow for more content systems.",
            "start": 45 + i * 95,
            "end": 85 + i * 95,
            "duration": 40,
            "aspect_ratio": "9:16",
            "status": "needs_review",
            "approval_status": "pending",
            "subtitle_status": "mock_ready",
            "creative_status": "mock_captioned_music",
            "thumbnail_text": title,
            "video_url": "",
            "created_at": now_iso(),
            "performance": seed_performance(i + 1),
        }
        state["clips"].append(clip)
        ensure_variants_for_clip(state, clip["id"])
        clips.append(clip)
    log_event(state, "clips.mock_generated", {"asset_id": asset_id, "count": count})
    return clips


def schedule_posts(state: Dict, variant_ids: List[str], start_date: str, days: int = 7, platforms: Optional[List[str]] = None) -> Dict:
    platforms = platforms or PLATFORMS
    slots = state["settings"]["schedule_presets"]["weekday_slots"]
    start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
    created = []
    warnings = []
    variants = [v for v in state["platform_variants"] if v["id"] in variant_ids and v["platform"] in platforms]
    if not variants:
        raise ValueError("No variants selected")

    platform_cursor = {platform: 0 for platform in platforms}
    for idx, variant in enumerate(variants):
        day_offset = idx % max(days, 1)
        platform = variant["platform"]
        slot_idx = platform_cursor[platform] % len(slots)
        platform_cursor[platform] += 1
        hour, minute = [int(part) for part in slots[slot_idx].split(":")]
        scheduled_at = (start + timedelta(days=day_offset)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        duplicate = any(p["variant_id"] == variant["id"] and p["status"] not in ("cancelled", "failed") for p in state["scheduled_posts"])
        if duplicate:
            warnings.append(f"Skipped duplicate schedule for {variant['platform']} variant {variant['id']}")
            continue
        post = {
            "id": new_id("post"),
            "variant_id": variant["id"],
            "clip_id": variant["clip_id"],
            "platform": platform,
            "scheduled_at": scheduled_at.isoformat(),
            "status": "scheduled",
            "attempts": 0,
            "last_error": "",
            "created_at": now_iso(),
        }
        state["scheduled_posts"].append(post)
        variant["status"] = "scheduled"
        created.append(post)

    warnings.extend(schedule_load_warnings(state, start.date().isoformat(), days))
    log_event(state, "schedule.bulk_created", {"count": len(created), "warnings": warnings})
    return {"created": created, "warnings": warnings}


def schedule_load_warnings(state: Dict, start_date: str, days: int) -> List[str]:
    start = datetime.fromisoformat(start_date).date()
    warnings = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        count = len([p for p in state["scheduled_posts"] if p["scheduled_at"].startswith(day) and p["status"] == "scheduled"])
        if count > POSTS_PER_DAY_MAX:
            warnings.append(f"{day} is overloaded with {count} scheduled posts.")
        elif count and count < POSTS_PER_DAY_MIN:
            warnings.append(f"{day} is under-filled with {count} scheduled posts.")
    return warnings


def publish_post(state: Dict, post_id: str, force_fail: bool = False) -> Dict:
    post = find_one(state["scheduled_posts"], post_id)
    if not post:
        raise ValueError("Scheduled post not found")
    post["attempts"] += 1
    provider = state["settings"]["connected_accounts"].get(post["platform"], {})
    should_fail = force_fail or provider.get("status") in ("missing", "expired") or post["attempts"] == 1 and post["id"].endswith("f")
    job = {
        "id": new_id("pub"),
        "post_id": post_id,
        "platform": post["platform"],
        "status": "failed" if should_fail else "published",
        "attempt": post["attempts"],
        "provider_mode": state["settings"].get("provider_mode", "mock"),
        "created_at": now_iso(),
        "error": "Mock provider simulated a recoverable API failure." if should_fail else "",
        "external_id": "" if should_fail else f"mock_{post['platform']}_{uuid.uuid4().hex[:8]}",
    }
    state["publishing_jobs"].insert(0, job)
    post["status"] = "failed" if should_fail else "published"
    post["last_error"] = job["error"]
    if not should_fail:
        post["published_at"] = now_iso()
    log_event(state, "post.publish_attempted", {"post_id": post_id, "status": post["status"]})
    return job


def retry_failed_post(state: Dict, post_id: str) -> Dict:
    post = find_one(state["scheduled_posts"], post_id)
    if not post:
        raise ValueError("Scheduled post not found")
    if post["status"] != "failed":
        raise ValueError("Only failed posts can be retried")
    post["status"] = "scheduled"
    post["last_error"] = ""
    return publish_post(state, post_id, force_fail=False)


def analytics_summary(state: Dict) -> Dict:
    platform_rows = []
    targets = state["settings"]["growth_targets"]
    for platform in PLATFORMS:
        posts = [p for p in state["scheduled_posts"] if p["platform"] == platform]
        published = len([p for p in posts if p["status"] == "published"])
        views = sum(c.get("performance", {}).get("views", 0) for c in state["clips"] if any(v["clip_id"] == c["id"] and v["platform"] == platform for v in state["platform_variants"]))
        growth = 18 + published * 3 + len(posts)
        target = targets.get(platform, {"current": 0, "target_low": 1000, "target_high": 2000})
        current = target["current"] + growth
        progress = round(min(current / max(target["target_low"], 1), 1) * 100, 1)
        platform_rows.append({
            "platform": platform,
            "scheduled": len(posts),
            "published": published,
            "failed": len([p for p in posts if p["status"] == "failed"]),
            "views": views,
            "reach": int(views * 0.82),
            "engagement_rate": round(0.063 + published * 0.001, 3),
            "followers": current,
            "target_low": target["target_low"],
            "target_high": target["target_high"],
            "progress": progress,
        })
    top_clips = sorted(state["clips"], key=lambda c: c.get("performance", {}).get("engagement_rate", 0), reverse=True)[:8]
    return {
        "platforms": platform_rows,
        "top_clips": top_clips,
        "best_hooks": [clip.get("hook") for clip in top_clips[:5]],
        "best_times": ["09:00", "12:30", "19:30"],
        "weekly_growth_summary": "Mock mode shows strongest lift from Instagram Reels and TikTok variants. Keep testing hook-led captions and repost top clips across LinkedIn with business framing.",
    }


def weekly_report(state: Dict) -> Dict:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    published = [p for p in state["scheduled_posts"] if p.get("published_at") and datetime.fromisoformat(p["published_at"]) >= since]
    failed = [p for p in state["scheduled_posts"] if p["status"] == "failed"]
    approved = [c for c in state["clips"] if c.get("approval_status") == "approved"]
    analytics = analytics_summary(state)
    best = analytics["top_clips"][:3]
    lines = [
        "Weekly Content Operations Report",
        f"Generated clips: {len(state['clips'])}",
        f"Approved clips: {len(approved)}",
        f"Posts published this week: {len(published)}",
        f"Failed posts needing action: {len(failed)}",
        "",
        "Best performing content:",
        *[f"- {clip['title']} ({clip['performance']['engagement_rate'] * 100:.1f}% engagement)" for clip in best],
        "",
        "Recommendations:",
        "- Keep human approval before publishing until platform accounts are fully connected.",
        "- Schedule the strongest clips first on TikTok, Instagram, and YouTube Shorts.",
        "- Adapt captions per platform to reduce duplicate-post risk.",
        "- Retry failed posts after checking auth/rate-limit status.",
    ]
    return {
        "generated_at": now_iso(),
        "posts_published": len(published),
        "clips_generated": len(state["clips"]),
        "clips_approved": len(approved),
        "failed_posts": len(failed),
        "best_content": best,
        "platform_growth": analytics["platforms"],
        "recommendations": lines[-4:],
        "copy_text": "\n".join(lines),
    }


def seed_engagement_and_analytics(state: Dict) -> None:
    if not state.get("engagement_items"):
        for platform in ["instagram", "tiktok", "linkedin", "youtube"]:
            state["engagement_items"].append({
                "id": new_id("eng"),
                "platform": platform,
                "type": "comment",
                "author": f"{platform}_user",
                "text": "This is useful. Can you share the full episode?",
                "sentiment": "positive",
                "priority": "medium",
                "status": "unread",
                "suggested_reply": "Absolutely. The full episode link is in our profile, and we will share more clips this week.",
                "created_at": now_iso(),
            })
    if not state.get("analytics"):
        state["analytics"].append({"id": new_id("metric"), "created_at": now_iso(), "summary": analytics_summary(state)})


def get_state_view(state: Dict) -> Dict:
    seed_engagement_and_analytics(state)
    return {
        "content_assets": state["content_assets"],
        "clips": state["clips"],
        "platform_variants": state["platform_variants"],
        "scheduled_posts": state["scheduled_posts"],
        "publishing_jobs": state["publishing_jobs"],
        "engagement_items": state["engagement_items"],
        "analytics": analytics_summary(state),
        "weekly_report": weekly_report(state),
        "settings": state["settings"],
        "audit_log": state["audit_log"][:80],
        "capacity": {"daily_min": POSTS_PER_DAY_MIN, "daily_max": POSTS_PER_DAY_MAX, "weekly_target_min": 300, "weekly_target_max": 500},
    }
