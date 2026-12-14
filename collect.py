#!/usr/bin/env python3
"""TokiPulse collector. Python standard library only.  Run: python collect.py"""
import json, re, hashlib, html, unicodedata, datetime as dt, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

UA = {"User-Agent": "TokiPulse/1.0 (territorial monitoring)"}
KEEP_DAYS = 90
PLACES = {"Bizkaia": "bizkaia bilbao basauri galdakao barakaldo durango abadino plentzia ortuella getxo".split(),
          "Gipuzkoa": "gipuzkoa donostia eibar arrasate tolosa irun".split(),
          "Araba": "araba alava vitoria gasteiz".split(), "Navarre": "navarra nafarroa pamplona irunea".split()}

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if not unicodedata.combining(c))

def has(text, words):
    """True if any keyword starts a word in text ('jai' must not match inside another word)."""
    return any(re.search(r"(?<![a-z0-9])" + re.escape(norm(w)), text) for w in words)

def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(s or ""))).strip()

def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()

def parse_date(s):
    s = (s or "").strip()
    for f in (lambda: parsedate_to_datetime(s), lambda: dt.datetime.fromisoformat(s.replace("Z", "+00:00")),
              lambda: dt.datetime.strptime(s[:10], "%d/%m/%Y")):
        try:
            return f().date()
        except Exception:
            pass
    return None

def from_rss(raw):
    root = ET.fromstring(raw.lstrip(b"\xef\xbb\xbf \t\r\n"))
    for e in root.iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        f = {}
        for c in e:
            k = c.tag.split("}")[-1]
            if k == "link":
                f.setdefault("link", (c.text or "").strip() or c.get("href", ""))
            else:
                f.setdefault(k, c.text or "")
        yield dict(title=clean(f.get("title")), summary=clean(f.get("description") or f.get("summary"))[:400],
                   url=f.get("link", ""), date=parse_date(f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date")))

def from_grants(raw):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            text = raw.decode(enc); break
        except UnicodeDecodeError:
            pass
    text = text.strip()
    if not text.startswith("["):                       # JSONP wrapper
        text = text[text.index("["):text.rindex("]") + 1]
    for g in json.loads(text, strict=False):
        if "abierto" not in norm(g.get("procedureStatus")):
            continue
        end = parse_date(g.get("procedureEndDate"))
        yield dict(title=clean(g.get("documentName")), summary=clean(g.get("documentDescription"))[:400],
                   url=g.get("friendlyUrl") or g.get("physicalUrl") or "", date=parse_date(g.get("procedureStartDate")),
                   deadline=end.isoformat() if end else None, kind="grant")

def from_tenders(raw):
    text = raw.decode("utf-8-sig", errors="replace")
    for t in json.loads(text[text.index("["):text.rindex("]") + 1], strict=False):
        if "abierto" not in norm(t.get("contratacion_estado_tramitacion")):
            continue
        end = parse_date(t.get("contratacion_fecha_limite_presentacion"))
        buyer = clean(t.get("contratacion_poder_adjudicador_titulo"))
        title = clean(t.get("documentName"))
        if end:
            yield dict(title=title, buyer=buyer, kind="tender", deadline=end.isoformat(),
                       summary="Open tender from %s. Offers close %s." % (buyer, t.get("contratacion_fecha_limite_presentacion")),
                       url=t.get("friendlyUrl") or t.get("physicalUrl") or "",
                       date=parse_date(t.get("contratacion_fecha_de_publicacion_documento")))

def classify(it, src, cfg):
    text = norm(it["title"] + " " + it["summary"])
    if has(text, cfg["exclude_keywords"]):
        return None
    domain = next((k for k, d in cfg["domains"].items() if has(text, d["keywords"])), None)
    if it.get("kind") == "tender":
        title = norm(it["title"])
        if not has(title, cfg["tender_keywords"]) or has(title, cfg["tender_exclude"]):
            return None
        domain = domain or "DEV"
        text = norm(it["title"] + " " + it["buyer"])
    services = [s["id"] for s in cfg["services"] if has(text, s["keywords"])]
    if it.get("kind") == "tender" and not services:
        services = ["SV2"]
    if not domain:
        return None
    if it.get("kind") == "grant" and not has(norm(it["title"]), cfg["grant_keywords"]):
        return None
    if not it.get("kind") and not services and not any(has(text, t["keywords"]) for t in cfg["themes"]):
        return None
    if src.get("require_place") and not has(text, sum(PLACES.values(), []) + ["euskadi", "vasco", "euskal", "euskadi.eus"]):
        return None
    territory = next((t for t, names in PLACES.items() if has(text, names)), src.get("territory") or "Euskadi")
    if not has(text, sum(PLACES.values(), []) + ["euskadi", "vasco", "euskal"]) and not src.get("territory"):
        return None
    iso = it["date"].isoformat()
    return dict(id=hashlib.sha1(norm(it["title"]).encode()).hexdigest()[:12], date=iso, kind=it.get("kind", "news"),
                title=it["title"], summary=it["summary"], source=src["name"], url=it["url"], domain=domain,
                territory=territory, services=services, deadline=it.get("deadline"),
                orgs=[c["id"] for c in cfg["clients"] if has(text, c["aliases"])])

def words(title):
    return {w for w in re.findall(r"[a-z0-9]+", norm(title)) if len(w) > 4}

def main():
    cfg = json.load(open("config.json", encoding="utf-8"))
    store = json.load(open("data/items.json", encoding="utf-8"))
    if store.get("rules") != cfg["rules"]:             # filters changed: rebuild collected items
        store["items"] = [i for i in store["items"] if len(i["id"]) <= 4]
        store["rules"] = cfg["rules"]
    items = {i["id"]: i for i in store["items"]}
    titles = {norm(i["title"]) for i in items.values()}
    urls = {i["url"] for i in items.values() if len(i["url"]) > 40}
    today = dt.date.today()
    log, ok = [], 0
    for src in cfg["sources"]:
        try:
            raw = fetch(src["url"])
            parser = {"euskadi_grants": from_grants, "euskadi_tenders": from_tenders}.get(src["type"], from_rss)
            entries = list(parser(raw))
            new = 0
            for e in entries:
                if not e["title"] or not e["url"].startswith("http") or not e["date"]:
                    continue
                if e.get("kind") not in ("grant", "tender") and (today - e["date"]).days > 30:
                    continue
                if e.get("deadline") and e["deadline"] < today.isoformat():
                    continue
                c = classify(e, src, cfg)
                if c and c["id"] not in items and norm(c["title"]) not in titles and c["url"] not in urls \
                        and not any(c["kind"] == "news" and len(words(c["title"]) & words(o["title"])) >= 4 for o in items.values()):
                    items[c["id"]] = c; titles.add(norm(c["title"])); urls.add(c["url"]); new += 1
            log.append(dict(source=src["name"], status="ok", fetched=len(entries), new=new)); ok += 1
        except Exception as ex:
            log.append(dict(source=src["name"], status="failed", detail=str(ex)[:150], fetched=0, new=0))
    def keep(i):
        if i["kind"] == "contract": return True
        if i.get("deadline"): return i["deadline"] >= today.isoformat()
        return (today - dt.date.fromisoformat(i["date"])).days <= KEEP_DAYS
    store["items"] = sorted(filter(keep, items.values()), key=lambda i: i["date"], reverse=True)
    store["log"] = log
    if ok:
        store["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        store["mode"] = "Collected automatically"
    json.dump(store, open("data/items.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for l in log:
        print("%-55s %-7s fetched=%-4s new=%s %s" % (l["source"], l["status"], l["fetched"], l["new"], l.get("detail", "")))
    if not ok:
        raise SystemExit("No source could be read")

if __name__ == "__main__":
    main()
