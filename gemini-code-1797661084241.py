import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

START = 1
END = 1000
WORKERS = 30
TIMEOUT = 6
OUTPUT_FILE = "playlist.m3u"

URL_TEMPLATE = (
    "https://s7484.cdn.mytvnet.vn/pkg20/__cl/gvtsig/vstv{num:03d}/manifest.mpd"
)

KODIPROP_BLOCK = (
    "#KODIPROP:inputstream.adaptive.manifest_type=mpd\n"
    "#KODIPROP:inputstream.adaptive.license_type=widevine\n"
    "#KODIPROP:inputstream.adaptive.license_key=https://tv.vietanhtv.top/mytv2/key.php"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    )
}


def check_mpd(idx: int, session: requests.Session):
    url = URL_TEMPLATE.format(num=idx)
    try:
        # Thử HEAD trước, nếu server chặn HEAD (405/403) thì fallback sang GET nhẹ
        resp = session.head(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
        if resp.status_code in (403, 405):
            resp = session.get(
                url,
                headers={**HEADERS, "Range": "bytes=0-512"},
                timeout=TIMEOUT,
                stream=True,
                allow_redirects=True,
            )
            body = resp.content.decode("utf-8", errors="ignore")
            resp.close()
            ok = resp.status_code in (200, 206) and ("<MPD" in body or "manifest" in url)
        else:
            content_type = resp.headers.get("Content-Type", "").lower()
            ok = resp.status_code == 200 and (
                "xml" in content_type or "dash" in content_type or content_type == ""
            )

        return idx, url, ok, resp.status_code
    except requests.RequestException:
        return idx, url, False, None


def main():
    found = []
    session = requests.Session()

    with ThreadPoolExecutor(max_workers=WORKERS) as executor:
        futures = {
            executor.submit(check_mpd, i, session): i
            for i in range(START, END + 1)
        }
        for future in as_completed(futures):
            idx, url, ok, status = future.result()
            if ok:
                print(f"[LIVE {status}] vstv{idx:03d} -> {url}")
                found.append((idx, url))
            else:
                print(f"[MISS {status or 'ERR'}] vstv{idx:03d}")

    found.sort(key=lambda x: x[0])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("#EXTM3U\n")
        for idx, url in found:
            name = f"VSTV {idx:03d}"
            f.write(f'#EXTINF:-1 tvg-id="vstv{idx:03d}" group-title="MyTV",{name}\n')
            f.write(f"{KODIPROP_BLOCK}\n")
            f.write(f"{url}\n")

    print(f"\n✅ Xong! Tìm thấy {len(found)} luồng, đã lưu vào: {os.path.abspath(OUTPUT_FILE)}")


if __name__ == "__main__":
    main()