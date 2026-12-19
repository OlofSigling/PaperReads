#!/usr/bin/env python3
"""Daily scraper for https://www.vindjeplekbijdekey.nl/huren (stdlib only).

Writes listings.json (current snapshot) and appends new ones to history.csv.
Prints a markdown summary of new / changed listings to new_listings.md
(empty file if nothing new) so the workflow can notify you.
"""
import csv, html, json, os, re, sys, time, urllib.request
from datetime import date

BASE = "https://www.vindjeplekbijdekey.nl"
URL = BASE + "/huren?page={}"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
UA = "Mozilla/5.0 (compatible; personal-listing-checker)"


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def parse(page):
    m = re.search(r'<ul class="search-list">(.*?)<div class="pagination-holder"', page, re.S)
    block = m.group(1) if m else page
    out = []
    for item in re.split(r"<li>\s*<figure", block)[1:]:
        link = re.search(r'<h2>\s*<a href="([^"]+)"[^>]*>(.*?)<span>(.*?)</span>', item, re.S)
        if not link:
            continue
        ribbon = re.search(r'class="ribbon[^"]*">(.*?)</div>', item, re.S)
        price = re.search(r'class="price"><span>(.*?)</span>', item, re.S)
        feats = [clean(f) for f in re.findall(r"<li>(.*?)</li>",
                 re.search(r'class="features[^"]*">(.*?)</ul>', item, re.S).group(1), re.S)]
        feats = [f for f in feats if f]
        rooms = re.search(r"(\d+)\s*kamers?", " ".join(feats))
        area = re.search(r"(\d+)\s*m²", " ".join(feats))
        p = clean(price.group(1)) if price else ""
        pnum = re.sub(r"[^\d,]", "", p).split(",")[0].replace(".", "")
        out.append({
            "url": BASE + link.group(1),
            "address": clean(link.group(2)),
            "postcode_city": clean(link.group(3)),
            "price": p,
            "price_eur": int(pnum) if pnum else None,
            "rooms": int(rooms.group(1)) if rooms else None,
            "area_m2": int(area.group(1)) if area else None,
            "features": feats,
            "label": clean(ribbon.group(1)) if ribbon else "",  # 'nieuw', 'verhuurd' or ''
        })
    return out


def scrape():
    seen, results = set(), []
    for n in range(1, 21):
        items = [i for i in parse(fetch(URL.format(n))) if i["url"] not in seen]
        if not items:
            break
        for i in items:
            seen.add(i["url"])
        results += items
        time.sleep(2)
    return results


def main():
    os.makedirs(DATA, exist_ok=True)
    snap_path = os.path.join(DATA, "listings.json")
    old = {}
    if os.path.exists(snap_path):
        old = {i["url"]: i for i in json.load(open(snap_path))}

    listings = scrape()
    if not listings:
        sys.exit("No listings parsed - the site layout may have changed.")
    today = date.today().isoformat()
    for i in listings:
        i["first_seen"] = old.get(i["url"], {}).get("first_seen", today)

    new = [i for i in listings if i["url"] not in old]
    changed = [i for i in listings if i["url"] in old and
               (old[i["url"]]["label"], old[i["url"]]["price"]) != (i["label"], i["price"])]
    gone = [u for u in old if u not in {i["url"] for i in listings}]

    json.dump(listings, open(snap_path, "w"), indent=2, ensure_ascii=False)

    hist = os.path.join(DATA, "history.csv")
    fields = ["first_seen", "address", "postcode_city", "price_eur", "rooms", "area_m2", "label", "url"]
    write_header = not os.path.exists(hist)
    with open(hist, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if write_header:
            w.writeheader()
        w.writerows(new)

    lines = []
    def row(i):
        return f"- [{i['address']}, {i['postcode_city']}]({i['url']}) — {i['price']} p.m., " \
               f"{i['rooms']} kamers, {i['area_m2']} m² {('(' + i['label'] + ')') if i['label'] else ''}"
    # Only notify about available ones; a listing that appears already 'verhuurd' isn't actionable.
    avail_new = [i for i in new if i["label"] != "verhuurd"]
    if avail_new:
        lines += [f"### {len(avail_new)} new listing(s)"] + [row(i) for i in avail_new]
    if changed:
        lines += ["", "### Changed"] + [row(i) + f" (was: {old[i['url']]['price']}, {old[i['url']]['label'] or '-'})" for i in changed]
    open(os.path.join(DATA, "new_listings.md"), "w").write("\n".join(lines))

    avail = sum(i["label"] != "verhuurd" for i in listings)
    print(f"{len(listings)} listings ({avail} available): {len(new)} new, {len(changed)} changed, {len(gone)} removed")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
