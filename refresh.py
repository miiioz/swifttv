#!/usr/bin/env python3
"""Check curated public broadcaster, partner CDN and documented community candidates.
No tokens, credentials, paid channels, VPNs or geoblock workarounds."""
import concurrent.futures
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
CANDIDATES = json.loads((ROOT / "candidates.json").read_text(encoding="utf-8"))
FFMPEG = shutil.which("ffmpeg")
LIMIT = 512 * 1024
UA = "SwiftTV-Public-Live-Check/1.0"

def safe_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password:
        raise ValueError("Unsupported URL")
    return url

def get(url, size=LIMIT):
    with urllib.request.urlopen(urllib.request.Request(safe_url(url), headers={"User-Agent": UA}), timeout=7) as response:
        return safe_url(response.geturl()), response.read(size)

def read_manifest(url):
    final, payload = get(url)
    parsed = payload.decode("utf-8-sig", errors="replace").splitlines()
    if not parsed or parsed[0].strip() != "#EXTM3U":
        raise ValueError("Not an HLS manifest")
    return final, [s.strip() for s in parsed if s.strip()]

def media_manifest(url, depth=0):
    if depth > 3:
        raise ValueError("Too many nested manifests")
    base, lines = read_manifest(url)
    if any(x.startswith(("#EXT-X-KEY:", "#EXT-X-SESSION-KEY:")) and "METHOD=NONE" not in x for x in lines):
        raise ValueError("Encrypted/DRM or key required: skipped")
    variants = []
    for i, line in enumerate(lines):
        if line.startswith("#EXT-X-STREAM-INF:"):
            bw = re.search(r"(?:^|[, :])BANDWIDTH=(\d+)", line)
            next_uri = next((s for s in lines[i+1:] if not s.startswith("#")), None)
            if next_uri:
                variants.append((int(bw.group(1)) if bw else 0, urllib.parse.urljoin(base, next_uri)))
    if variants:
        variants.sort()
        under = [x for x in variants if x[0] <= 5_000_000]
        return media_manifest((under[-1] if under else variants[0])[1], depth + 1)
    if any(x.startswith("#EXT-X-ENDLIST") for x in lines):
        raise ValueError("Not live: endlist present")
    if any(x.startswith(("#EXT-X-KEY:", "#EXT-X-SESSION-KEY:")) and "METHOD=NONE" not in x for x in lines):
        raise ValueError("Encrypted/DRM or key required: skipped")
    if not any(x.startswith("#EXTINF:") for x in lines):
        raise ValueError("No complete media segments")
    chunks = [x for x in lines if not x.startswith("#")]
    if not chunks:
        raise ValueError("No media segment URI")
    # Use the penultimate segment if possible. Check payload, not only HTTP status.
    map_url = None
    for line in lines:
        if line.startswith("#EXT-X-MAP:"):
            match = re.search(r'URI="([^"]+)"', line)
            if match and "BYTERANGE" not in line:
                map_url = urllib.parse.urljoin(base, match.group(1))
    if any(x.startswith("#EXT-X-BYTERANGE:") for x in lines):
        raise ValueError("Byte-range segments skipped")
    return base, urllib.parse.urljoin(base, chunks[-2 if len(chunks)>1 else -1]), map_url

def test(item):
    started = time.monotonic()
    try:
        base, segment, map_url = media_manifest(item["url"])
        _, sample = get(segment, 12 * 1024 * 1024)
        if len(sample) < 1024 or sample.lstrip().startswith((b"<", b"{", b"[")):
            raise ValueError("Media response too small or not binary")
        network = "HLS + live segment reached"
    except urllib.error.HTTPError as e:
        return item, "HTTP %s - unconfirmed" % e.code, "not tested", round(time.monotonic()-started,1)
    except Exception as e:
        return item, "Unconfirmed: " + (str(e) if isinstance(e, ValueError) else type(e).__name__), "not tested", round(time.monotonic()-started,1)
    decode = "not tested: ffmpeg not installed"
    if FFMPEG:
        try:
            # Decode a real segment fetched from the live HLS variant.
            # For fragmented MP4, prepend the public initialization segment.
            if map_url:
                _, init = get(map_url, 2 * 1024 * 1024)
                sample = init + sample
            p = subprocess.run([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error",
                "-protocol_whitelist", "pipe", "-threads", "2", "-i", "pipe:0", "-map", "0:v:0", "-frames:v", "10",
                "-f", "null", "-", "-progress", "pipe:1"], input=sample, capture_output=True,
                timeout=18)
            frames = [int(x) for x in re.findall(rb"^frame=(\d+)", p.stdout, re.M)]
            decode = "video decoded" if p.returncode == 0 and frames and max(frames) >= 10 else "decode failed / unconfirmed"
        except (subprocess.TimeoutExpired, OSError, urllib.error.URLError):
            decode = "decode timeout / unconfirmed"
    return item, network, decode, round(time.monotonic()-started,1)

GROUP_ORDER = (
    "📺 央视频道", "📡 卫视频道", "☘️ 浙江频道", "☘️ 广东频道", "🌊 港·澳·台", "🌐 国际新闻",
    "🎬 电影频道", "🏀 体育频道", "🪁 动画频道", "🇳🇿 新西兰频道",
)

def clean_attr(value):
    return str(value).replace('"', "'").replace("\r", " ").replace("\n", " ")

def render(items):
    lines = ["#EXTM3U"]
    seen_names, seen_urls = set(), set()
    priority = {group: i for i, group in enumerate(GROUP_ORDER)}
    def order(item):
        group = priority.get(item["group"], len(priority))
        cctv = re.match(r"CCTV-(\d+)(\+)?", item["name"]) if item["group"] == "📺 央视频道" else None
        return (group, int(cctv.group(1)) if cctv else 0, bool(cctv.group(2)) if cctv else False)
    for it in sorted(items, key=order):
        if it["name"] in seen_names or it["url"] in seen_urls:
            continue
        seen_names.add(it["name"]); seen_urls.add(it["url"])
        attributes = [
            ("tvg-id", it.get("tvg_id", it["name"])),
            ("tvg-name", it.get("tvg_name", it["name"])),
        ]
        if it.get("logo", "").startswith("https://"):
            attributes.append(("tvg-logo", it["logo"]))
        attributes.append(("group-title", it["group"]))
        attrs = " ".join(f'{key}="{clean_attr(value)}"' for key, value in attributes)
        lines += [f'#EXTINF:-1 {attrs},{clean_attr(it["name"])}', it["url"]]
    return "\n".join(lines) + "\n"

def publish(results, directory=ROOT, timestamp=None):
    """Publish decoded channels and retain prior successes through two transient failures."""
    directory = pathlib.Path(directory)
    target = directory / "playlist.m3u"
    health_path = directory / "health.json"
    previous = target.read_text(encoding="utf-8") if target.exists() else ""
    previous_urls = {line.strip() for line in previous.splitlines()
                     if line.startswith(("http://", "https://"))}
    try:
        previous_results = json.loads(health_path.read_text(encoding="utf-8")).get("results", [])
    except (OSError, ValueError):
        previous_results = []
    previous_by_url = {row["source_url"]: row for row in previous_results
                       if row.get("source_url")}
    passed, retained, rows = [], [], []
    for item, network, decode, seconds in results:
        url = item["url"]
        decoded = decode == "video decoded"
        failures = 0 if decoded else previous_by_url.get(url, {}).get("consecutive_failures", 0) + 1
        if decoded:
            passed.append(item)
            status = "decoded"
        elif url in previous_urls and failures < 3:
            retained.append(item)
            status = "retained temporarily"
        else:
            status = "excluded"
        rows.append({"name": item["name"], "source_url": url, "network": network,
                     "decode": decode, "seconds": seconds, "consecutive_failures": failures,
                     "status": status})
    # Prefer freshly decoded alternatives to any temporarily retained source.
    # For two passing sources, keep the URL already published to avoid needless churn.
    chosen = {}
    for item in passed:
        name = item["name"]
        if name not in chosen or (item["url"] in previous_urls and chosen[name]["url"] not in previous_urls):
            chosen[name] = item
    for item in retained:
        chosen.setdefault(item["name"], item)
    publishable = list(chosen.values())
    included = {item["url"] for item in publishable}
    if publishable:
        # Preserve original candidate order inside each group, sorted by CCTV number in render().
        rendered = render([item for item, _, _, _ in results if item["url"] in included])
        if previous != rendered:
            temp = target.with_suffix(".tmp")
            temp.write_text(rendered, encoding="utf-8")
            temp.replace(target)
    elif not previous.startswith("#EXTM3U") or not previous_urls:
        raise RuntimeError("Zero publishable channels and no prior playlist to retain")
    else:
        for row in rows:
            if row["source_url"] in previous_urls:
                row["status"] = "retained previous snapshot"
    count = target.read_text(encoding="utf-8").count("#EXTINF:")
    health = {
        "checked_at_utc": timestamp or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "runner": "GitHub Actions or local runner; not a New Zealand playback guarantee",
        "tested": len(results),
        "decoded": len(passed),
        "temporarily_retained": sum(item["url"] in included for item in retained),
        "published_channels": count,
        "retained_previous_playlist": not bool(publishable),
        "results": rows
    }
    health_path.write_text(json.dumps(health, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return health

def main():
    if not FFMPEG:
        raise SystemExit("FFmpeg is required. Playlist was not modified.")
    print("Checking curated broadcaster, partner CDN and documented public community candidates.")
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        results = list(executor.map(test, CANDIDATES))
    for item, network, decode, elapsed in results:
        print(item["name"], "-", network, "-", decode, elapsed)
    health = publish(results)
    print("Decoded:", health["decoded"], "of", health["tested"],
          "| Published:", health["published_channels"], "| Retained old:", health["retained_previous_playlist"])

if __name__ == "__main__":
    main()
