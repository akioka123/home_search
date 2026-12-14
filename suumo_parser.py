"""Parse permitted SUUMO HTML locally. No HTTP requests, no publication.
List entries are discovery evidence only. A detail observation remains unverified
until its unit-specific evidence and freshness have been checked.
"""
import argparse
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from monitor import TOWNS

BASE = "https://suumo.jp/"
DETAIL = re.compile(r"^/ms/chuko/osaka/sc_osakashiyodogawa/nc_[0-9]+/?$")
VOID = set("area base br col embed hr img input link meta param source track wbr".split())

def normalize(s):
    return " ".join(unicodedata.normalize("NFKC", s).split())

@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()
    def text(self):
        if self.tag in ("script", "style", "template", "noscript"):
            return ""
        # Join inline fragments (e.g. m<sup>2</sup>, price digits) without
        # inserting synthetic spaces inside a numeric value.
        return normalize("".join(c.text() if isinstance(c, Node) else c for c in self.children))

class DOM(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]
        self.feed(html)
        self.close()
    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)
    def handle_endtag(self, tag):
        for i in range(len(self.stack)-1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break
    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, dict(attrs)))
    def handle_data(self, data):
        self.stack[-1].children.append(data)

def detail_url(href):
    u = urlsplit(urljoin(BASE, href or ""))
    if u.scheme == "https" and u.netloc == "suumo.jp" and DETAIL.fullmatch(u.path):
        return BASE.rstrip("/") + u.path.rstrip("/") + "/"
    return None

def links(node):
    return {u for n in node.walk() if n.tag == "a" and (u := detail_url(n.attrs.get("href")))}

def fields(node):
    """Only adjacent label/value siblings; no whole-page price regex."""
    out = {}
    for parent in node.walk():
        children = [c for c in parent.children if isinstance(c, Node)]
        for a,b in zip(children, children[1:]):
            if (a.tag,b.tag) in (("dt","dd"),("th","td")):
                key = a.text().replace("ヒント","").strip()
                value = b.text()
                if key and value:
                    out.setdefault(key, set()).add(value)
    return out

def one(fs,*names):
    vals = set().union(*(fs.get(n,set()) for n in names))
    return next(iter(vals)) if len(vals)==1 else None

def match(pattern, s):
    m = re.search(pattern, s or "")
    return m.group(1) if m else None

def jpdate(s):
    m = re.fullmatch(r"\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*",s or "")
    if not m:
        return None
    try: return date(*map(int,m.groups())).isoformat()
    except ValueError: return None

def parse_fields(fs):
    addr = one(fs,"所在地","住所")
    town = None
    if addr and "大阪市淀川区" in addr:
        tail = addr.split("大阪市淀川区",1)[1].strip()
        town = next((t for t in sorted(TOWNS,key=len,reverse=True) if tail.startswith(t)),None)
    price = match(r"^([0-9,]+)\s*万円(?:\s|[（(]|$)",one(fs,"販売価格","価格"))
    area = match(r"^(\d+(?:\.\d+)?)\s*(?:m(?:\^?\{?2\}?)|平米)(?:\s|[（(]|$)",one(fs,"専有面積"))
    floor = match(r"^(\d+)\s*階(?:/|／|$)",one(fs,"所在階/構造・階建","所在階"))
    built = match(r"^(\d{4})年",one(fs,"築年月","完成時期(築年月)","完成時期（築年月）"))
    raw_layout = one(fs,"間取り")
    layout = match(r"^(\d+(?:S?LDK|DK)(?:\+S)?)(?:[（(\s]|$)",raw_layout)
    ownership = one(fs,"敷地の権利形態","土地の権利形態")
    ldk = match(r"^(\d+(?:\.\d+)?)\s*(?:帖|畳)$",one(fs,"LDK","LDK帖数","LDKの広さ"))
    return dict(building=one(fs,"物件名","マンション名"),town=town,
        price_man=int(price.replace(",","")) if price else None,
        area_m2=area, floor=int(floor) if floor else None,
        built_year=int(built) if built else None, layout=layout, ldk_jo=ldk,
        ownership="freehold" if ownership=="所有権" else ownership,
        information_on=jpdate(one(fs,"情報提供日")),
        next_update_on=jpdate(one(fs,"次回更新予定日")),
        expires_on=jpdate(one(fs,"取引条件有効期限","取引条件の有効期限")))

def parse_list(html, observed_on=None):
    if observed_on:
        date.fromisoformat(observed_on)
    root = DOM(html).root
    by_url = {}
    # SUUMO listing cards contain a single detail URL and the primary labels.
    # Prefer the smallest matching container; conflicts are not merged.
    for n in reversed(list(root.walk())):
        if n.tag not in ("div","article","section","li"):
            continue
        urls = links(n)
        if len(urls)!=1:
            continue
        url = next(iter(urls))
        if url in by_url:
            continue
        f = parse_fields(fields(n))
        if f["building"] and f["town"] and f["price_man"] is not None:
            by_url[url] = dict(f,source="suumo",url=url,evidence="list",freshness="unknown",status="unverified")
            if observed_on:
                by_url[url]["observed_on"] = observed_on
    return list(by_url.values())

def parse_detail(html,url,observed_on):
    url = detail_url(url)
    if not url:
        raise ValueError("not an in-scope SUUMO detail URL")
    date.fromisoformat(observed_on)
    root = DOM(html).root
    canonical = {detail_url(n.attrs.get("href")) for n in root.walk()
        if n.tag=="link" and "canonical" in n.attrs.get("rel","").split()}
    f = parse_fields(fields(root))
    if not f["building"] or not f["town"] or f["price_man"] is None:
        return None
    # Canonical URL alone does not establish live availability. Do not infer
    # advertised/sold, or mark fresh solely from HTTP headers or update dates.
    return dict(f,source="suumo",url=url,observed_on=observed_on,
        evidence="individual" if canonical=={url} else "unverified",
        freshness="unknown",status="unverified")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("html",type=Path)
    p.add_argument("--detail-url")
    p.add_argument("--observed-on")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    h=a.html.read_text(encoding="utf-8")
    if a.detail_url:
        if not a.observed_on: p.error("--observed-on required with --detail-url")
        r=parse_detail(h,a.detail_url,a.observed_on)
        rows=[r] if r else []
    else:
        rows=parse_list(h)
        if a.observed_on:
            date.fromisoformat(a.observed_on)
            for r in rows: r["observed_on"]=a.observed_on
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
