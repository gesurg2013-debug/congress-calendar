"""Conservative, fee-free conference monitor. Run on GitHub Actions or locally.
Auto-update only unambiguous dates for a known meeting; queue other changes for review.
"""
from __future__ import annotations
import datetime as dt, hashlib, ipaddress, json, re, socket, sys, time, unicodedata
from pathlib import Path
from urllib.parse import urljoin,urlparse,urldefrag
from urllib.robotparser import RobotFileParser
import requests
from lxml import html
P=Path(__file__).resolve().parents[1]
UA="CongressCalendarMonitor/2.0 (public conference metadata; one daily check)"
session=requests.Session(); session.headers["User-Agent"]=UA
session.trust_env=False
ROBOT={}; CACHE={}; FAILURES={}; MAX=2_000_000
NOW=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
def norm(s):return unicodedata.normalize("NFKC",s).replace("〜","~").replace("～","~").replace("－","-")
def valid(u):
    p=urlparse(u)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443):raise ValueError("HTTPS public URL required")
    for entry in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(entry[4][0]).is_global:raise ValueError("non-public host")
    return u
def raw(u, respect_robots=False):
    for _ in range(4):
        valid(u)
        if respect_robots and not allowed(u):raise ValueError("robots.txt disallows or unavailable")
        with session.get(u,timeout=(5,12),stream=True,allow_redirects=False) as r:
            if 300<=r.status_code<400 and r.headers.get("Location"):
                u=urljoin(u,r.headers["Location"]);continue
            r.raise_for_status()
            b=bytearray()
            for chunk in r.iter_content(32768):
                b.extend(chunk)
                if len(b)>MAX:raise ValueError("page too large")
            return bytes(b),u
    raise ValueError("redirect limit")
def allowed(u):
    p=urlparse(u);origin=f"{p.scheme}://{p.netloc}"
    if origin not in ROBOT:
        rp=RobotFileParser();rp.set_url(origin+"/robots.txt")
        try:body,_=raw(rp.url);rp.parse(body.decode("utf-8",errors="replace").splitlines())
        except requests.HTTPError as e:
            if e.response.status_code==404:rp.parse(["User-agent: *","Allow: /"])
            else:rp.parse(["User-agent: *","Disallow: /"])
        except Exception:rp.parse(["User-agent: *","Disallow: /"])
        ROBOT[origin]=rp
    return ROBOT[origin].can_fetch("CongressCalendarMonitor",u)
def fetch(u):
    if u in FAILURES:raise ValueError(FAILURES[u])
    try:return _fetch(u)
    except Exception as e:
        FAILURES[u]=str(e);raise

def _fetch(u):
    if u in CACHE:return CACHE[u]
    if not allowed(u):raise ValueError("robots.txt disallows or unavailable")
    b,final=raw(u, respect_robots=True)
    if final!=u and not allowed(final):raise ValueError("redirect disallowed")
    soup=html.fromstring(b)
    for tag in soup.xpath("//script|//style|//noscript|//svg"):
        tag.drop_tree()
    links=[]
    for a in soup.xpath("//a[@href]"):
        href=urldefrag(urljoin(final,a.get("href")))[0]
        if urlparse(href).scheme!="https" or re.search(r"\.(pdf|zip|jpg|png|docx?|xlsx?)$",urlparse(href).path,re.I):continue
        title=norm(" ".join([a.text_content(),a.get("title","")," ".join(i.get("alt","") for i in a.xpath(".//img"))]))
        # A directory or meeting table often labels a link only as "総会サイト".
        # Retain only adjacent row / definition-list context, never the whole page.
        row=a.xpath("ancestor::tr[1]")
        dd=a.xpath("ancestor::dd[1]")
        if row:
            title += " " + norm(row[0].text_content())[:350]
        elif dd:
            term=dd[0].xpath("preceding-sibling::dt[1]")
            if term: title += " " + norm(term[0].text_content())[:150]
            title += " " + norm(dd[0].text_content())[:150]
        links.append((href,title))
    for x in soup.xpath("//del|//s|//strike"):x.drop_tree()
    for i in soup.xpath("//img"):
        i.tail=(i.get("alt") or "")+(i.tail or "")
        i.drop_tag()
    text=norm("\n".join(v.strip() for v in soup.itertext() if v.strip()));text=re.sub(r"[ \t]+"," ",text)
    CACHE[u]=(text,links,final);time.sleep(.5);return CACHE[u]
DATE=r"(?:(?P<y>20\d{2})\s*年\s*)?(?:(?P<m>\d{1,2})\s*月\s*)?(?P<d>\d{1,2})\s*日(?:\s*\([^)]{1,8}\))?"
FULL=r"20\d{2}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日(?:\s*\([^)]{1,8}\))?"
RANGE=re.compile(r"("+FULL+r")\s*(?:正午|\d{1,2}[:時]\d{0,2}(?:分)?)?\s*[~–—・･-]\s*("+DATE+r")")
def dateval(s,base=None):
    m=re.fullmatch(DATE,s.strip()); 
    if not m:return None
    try:return dt.date(int(m["y"] or (base.year if base else 0)),int(m["m"] or (base.month if base else 0)),int(m["d"]))
    except ValueError:return None
def ranges(text):
    for m in RANGE.finditer(text):
        a=dateval(m[1]);b=dateval(m[2],a)
        if a and b and b>=a:yield a,b,m
def parse_period(text,kind):
    # explicit labels only; no guessing from ethics/registration/acceptance dates.
    label=r"(?:演題(?:募集|登録|応募)(?:期間|受付期間)|募集期間|応募期間)" if kind=="abstract" else r"(?:会\s*期|開催日程|開催期間|期日)"
    found=[]
    for lab in re.finditer(label,text):
        segment=text[lab.end():lab.end()+145]
        for a,b,m in ranges(segment):
            if m.start()>55:continue
            if kind=="meeting" and (b-a).days>14:continue
            if kind=="abstract" and (b-a).days>240:continue
            tail=segment[m.end():m.end()+28]
            # An extension in the nearby text is ambiguous unless a full date is explicit.
            if kind=="abstract" and re.search("延長|再延長",segment[:min(len(segment),m.end()+100)]):
                # Only a complete, explicitly extended period is safe; a second
                # date after an older range is intentionally left for review.
                if not re.match(r"\s*(?:正午|\d{1,2}[:時]\s*\d{0,2}(?:分)?)?\s*(?:まで)?\s*(?:募集期間を)?(?:再)?延長",tail):continue
            clock=re.match(r"\s*(?:正午|(\d{1,2})\s*[:時]\s*(\d{2})?\s*分?)",tail)
            h=None
            if clock:
                h="12:00" if "正午" in clock[0] else (f"{int(clock[1]):02}:{int(clock[2] or 0):02}" if int(clock[1])<24 and int(clock[2] or 0)<60 else None)
            found.append((a.isoformat(),b.isoformat(),h,"予定" in segment[:m.end()+12]))
            break
    unique=list(dict.fromkeys(found))
    return unique[0] if len(unique)==1 else None

# The directory is a second independent public source, not a workaround for
# blocked sites. Only links adjacent to the exact society name are selected.
DIRECTORY = "https://jams.med.or.jp/members-a/index.html"
HEAD = re.compile(r"第\s*(\d{1,3})\s*回\s*[^\n]{0,90}?(?:学術総会|学術集会|総会|学術大会|大会|学会週間|学術講演会)")
MEETING_LINK = re.compile(r"学術集会|学術大会|総会|開催予定|開催情報|開催案内|開催概要|開催日程|大会概要|学会日程|学術講演会|今後の開催|次回|Annual Meeting|Congress",re.I)
EXCLUDE_LINK = re.compile(r"過去の|アーカイブ|参加登録|採否|採択|結果|オンデマンド|セミナー|倫理|会長募集|入会|地方会|支部|プログラム|抄録集|委員会")
ABSTRACT_LINK = re.compile(r"演題\s*(?:募集|登録|応募)|Call for Abstract",re.I)
ABSTRACT_EXCLUDE = re.compile(r"採否|指定演題|結果|確認|修正|倫理|登録画面|ログイン|登録システム")
OVERRIDES = {
    "日本小児外科学会": ["https://www.jsps.or.jp/"],
    "日本肝胆膵外科学会": ["https://www.jshbps.jp/modules/meeting/index.php?content_id=1"],
    "日本腹部救急医学会": ["https://plaza.umin.ac.jp/jaem/"],
}
def clean_name(s):
    return re.sub(r"\s+","",norm(s))
def name_in(text, name):
    t=clean_name(text); n=clean_name(name)
    return n in t or (n.startswith("JDDW(") and "JDDW" in t)
def numbers(text):
    return {int(m[1]) for m in HEAD.finditer(text)}
def meeting_title(text,n,name):
    # Require the organization in the numbered heading, not merely in a footer.
    text=re.sub(r"(第\s*\d{1,3}\s*回)\s*\n\s*([^\n]{1,70}(?:学術集会|総会|大会|学会週間))",r"\1\2",text)
    for x in HEAD.finditer(text):
        if int(x[1])==n and name_in(x[0],name):return True
    return False
def venue_from(chunk):
    m=re.search(r"(?:会\s*場|開催地)\s*[:：]?\s*([^\n]{2,120})",chunk)
    if not m:return None
    v=re.split(r"会\s*長|会\s*期|運営事務局|URL|アクセス|演題",m[1])[0].strip(" :：")
    return v if len(v)>=2 else None
def url_key(u):
    return u.rstrip("/")
def eligible_url(u):
    return isinstance(u,str) and u.startswith("https://")
def candidates_from(text,links,org,known,source=None):
    """Extract only date ranges attached to a numbered heading of this society.
    Multiple competing dates are returned separately for review."""
    source=source or org["url"]
    # HTML may split the heading across short inline elements.
    text=re.sub(r"(第\s*\d{1,3}\s*回)\s*\n\s*([^\n]{1,70}(?:学術集会|総会|大会|学会週間))",r"\1\2",text)
    heads=list(HEAD.finditer(text));out=[]
    for i,h in enumerate(heads):
        if not name_in(h[0],org["name"]):continue
        n=int(h[1])
        if known and n>max(known)+5:continue
        # Do not associate another meeting's dates. Repeated headings for the
        # same meeting can be used independently as corroborating evidence.
        end=min(len(text),h.end()+1100)
        for j in range(i+1,len(heads)):
            if int(heads[j][1])!=n or not name_in(heads[j][0],org["name"]):
                end=min(end,heads[j].start());break
        chunk=text[h.end():end]
        period=parse_period(chunk,"meeting")
        if not period:continue
        a,b,_,planned=period; y=int(a[:4])
        if not NOW.year<=y<=NOW.year+5:continue
        if dt.date.fromisoformat(b)<dt.date.fromisoformat(a):continue
        # Exact numbered link is more reliable than guessing an annual URL.
        targets=list(dict.fromkeys(u for u,t in links if name_in(t,org["name"]) and re.search(r"第\s*"+str(n)+r"\s*回",t) and not EXCLUDE_LINK.search(t) and url_key(u)!=url_key(source)))
        out.append(dict(society=org["id"],number=n,year=y,start=a,end=b,venue=venue_from(chunk),site=targets[0] if len(targets)==1 else None,source=source,planned=planned,reason="開催情報の自動検出"))
    return out
def explicit_extension(text,end):
    for a,b,m in ranges(text):
        if b.isoformat()==end and re.match(r"\s*(?:正午|\d{1,2}[:時]\s*\d{0,2}(?:分)?)?\s*(?:まで)?\s*(?:募集期間を)?(?:再)?延長",text[m.end():m.end()+35]):return True
    return False

def propose(m,field,old,new,source,reason):
    return dict(society=m["society"],number=m["number"],year=m["year"],field=field,old=old,new=new,source=source,reason=reason)
def read_json(path,default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
def merge_confirmed(data,orgs,entries):
    """One-time migration and optional user-confirmed records. Never replace
    existing populated fields unless the administrator explicitly opts in."""
    changed=False
    by_name={o["name"]:o for o in orgs}
    for entry in entries:
        org=next((o for o in orgs if o["id"]==entry.get("society")),None) or by_name.get(entry.get("name"))
        if not org:continue
        n=entry["number"]; sid=org["id"]
        fields={k:v for k,v in entry.items() if k not in ("replace_existing","id","society","name")}
        # Reject malformed dates, but no guessed dates.
        for k in ("start","end","opens","deadline"):
            if fields.get(k):dt.date.fromisoformat(fields[k])
        if fields.get("start") and int(fields["start"][:4])!=fields["year"]:raise ValueError("manual year/start mismatch")
        if fields.get("start") and fields.get("end") and fields["end"]<fields["start"]:raise ValueError("manual end before start")
        m=next((m for m in data["meetings"] if m["society"]==sid and m["number"]==n),None)
        if m is None:
            data["meetings"].append(dict(id=f"{sid}-{n}",society=sid,name=org["name"],**fields));changed=True
        else:
            for k,v in fields.items():
                if k in ("number","year"):continue
                if v is not None and (entry.get("replace_existing") or m.get(k) is None):
                    if m.get(k)!=v:m[k]=v;changed=True
    return changed

def ranked_links(links,org,source,scope,depth):
    """Rank plausible navigation by label. External sites are followed only
    from an official / directory link, never by guessing or search scraping."""
    out=[]
    for u,t in links:
        if not eligible_url(u) or url_key(u)==url_key(source) or EXCLUDE_LINK.search(t):continue
        same_host=urlparse(u).hostname==urlparse(source).hostname
        named=name_in(t,org["name"])
        if scope=="directory":
            if not named or not ("総会サイト" in t or MEETING_LINK.search(t)):continue
            if urlparse(u).hostname=="jams.med.or.jp":continue
            score=100
        else:
            if ABSTRACT_LINK.search(t):continue
            if not MEETING_LINK.search(t) and not (named and numbers(t)):continue
            if not same_host and not named and not re.search(r"総会|学術集会|学術大会|次回|大会概要",t):continue
            score=50*bool(named)+25*bool(numbers(t))+12*bool(same_host)+10*bool(re.search(r"開催情報|開催予定|次回|今後",t))
            # Prefer relevant upcoming numbers over old meeting archives.
            if re.search(r"20\d{2}",t) and any(int(y)>=NOW.year for y in re.findall(r"20\d{2}",t)):score+=20
        out.append((score,u))
    return [u for _,u in sorted(out,key=lambda x:-x[0])]

def scan(org,rows):
    known={m["number"] for m in rows if isinstance(m.get("number"),int)}
    cand=[]; errors=[]; pages={}; visited=set()
    # Separate sources survive failures: a blocked root must not skip its known
    # congress sites, stable meeting-list URLs, or the independent directory.
    starts=[org["url"],*OVERRIDES.get(org["name"],[]),*org.get("sources",[])]
    starts += [m["site"] for m in rows if m.get("site") and m["year"]>=NOW.year-1]
    queue=[(x,"official",0) for x in starts if eligible_url(x)]
    queue.append((DIRECTORY,"directory",0))
    # 12 discovery pages per society; abstract / outline pages are separate.
    while queue and len(visited)<12:
        u,scope,depth=queue.pop(0)
        if url_key(u) in visited:continue
        visited.add(url_key(u))
        try:txt,ln,final=fetch(u)
        except Exception as e:
            errors.append(f"{u}: {str(e)[:100]}");continue
        pages[final]=(txt,ln,scope)
        if scope!="directory":
            cand+=candidates_from(txt,ln,org,known,final)
        if depth<2:
            for target in ranked_links(ln,org,final,scope,depth)[:5]:
                if url_key(target) not in visited:queue.append((target,"official",depth+1))
    # Resolve candidates against the exact congress identity. A unique date
    # from an organizer listing is allowed, even with no venue or annual URL.
    changes=False
    groups={}
    for c in cand:groups.setdefault(c["number"],[]).append(c)
    review=[]
    for n,group in groups.items():
        signatures={(c["start"],c["end"]) for c in group}
        m=next((m for m in rows if m["number"]==n),None)
        if len(signatures)!=1:
            review.extend(dict(c,reason="開催日の候補が競合・要確認") for c in group);continue
        c=group[0]
        # Verified identity on congress-specific pages, not just listing pages
        # with multiple meetings. Favor known site, then the discovered one.
        matching=[u for u,(t,l,scope) in pages.items() if scope!="directory" and meeting_title(t,n,org["name"]) and numbers(t)=={n}]
        site=next((u for u in matching if url_key(u)==url_key((m or {}).get("site") or "")),None)
        if not site:
            site=next((u for u in matching if any(url_key(u)==url_key(x.get("site") or "") for x in group)),None)
        if not site and matching:site=matching[0]
        venues=list(dict.fromkeys(x["venue"] for x in group if x.get("venue")))
        venue=venues[0] if len(venues)==1 else None
        if len(venues)>1:review.append(dict(c,reason="会場候補が複数・公式サイトで要確認"))
        if m is None:
            m=dict(id=f'{org["id"]}-{n}',society=org["id"],number=n,year=c["year"],name=org["name"],start=c["start"],end=c["end"],city=None,venue=venue,site=site,abstract=None,opens=None,deadline=None,time=None,planned=c["planned"],source=c["source"],closed=False,note="自動検出・公式サイトで要確認",verified=NOW.date().isoformat(),provenance="自動検出（未確認）")
            rows.append(m);changes=True
        else:
            if (m.get("start"),m.get("end"))!=(c["start"],c["end"]):
                review.append(propose(m,"meeting_dates",[m.get("start"),m.get("end")],[c["start"],c["end"]],c["source"],"開催日変更候補"))
            for key,val in (("venue",venue),("site",site)):
                if val and not m.get(key):m[key]=val;changes=True
    # Known conference sites are checked even if no date was extracted there.
    for m in rows:
        if m["year"]<NOW.year-1 or not m.get("site"):continue
        site=m["site"]; n=m["number"]
        try:
            txt,ln,final=fetch(site)
        except Exception as e:
            errors.append(f"{site}: {str(e)[:100]}");continue
        if not meeting_title(txt,n,org["name"]):
            review.append(propose(m,"site",site,None,site,"大会名・開催回の一致を確認できない"));continue
        abstract=m.get("abstract")
        links=list(dict.fromkeys(u for u,t in ln if ABSTRACT_LINK.search(t) and not ABSTRACT_EXCLUDE.search(t)))
        if not abstract and len(links)==1:abstract=links[0]
        if not abstract:continue
        try:atxt,_,_=fetch(abstract)
        except Exception as e:
            errors.append(f"{abstract}: {str(e)[:100]}");continue
        if not meeting_title(atxt,n,org["name"]) and abstract!=m.get("abstract"):
            review.append(propose(m,"abstract",None,abstract,abstract,"演題ページ候補：大会名未確認"));continue
        p=parse_period(atxt,"abstract")
        if not p:
            if "延長" in atxt:review.append(propose(m,"deadline",m.get("deadline"),None,abstract,"延長表記あり・日程要確認"))
            continue
        a,b,clock,planned=p
        if not m.get("start") or b>m["start"] or int(a[:4])<m["year"]-1:continue
        if not m.get("deadline"):
            m.update(opens=a,deadline=b,time=clock,planned=planned,abstract=abstract,verified=NOW.date().isoformat(),closed=False,provenance="自動抽出（公式募集期間・要確認）");changes=True
        elif m["deadline"]!=b or (clock and m.get("time")!=clock):
            # An explicitly extended, full period with the same original start
            # may safely replace the former cutoff; otherwise keep for review.
            if m.get("opens")==a and b>m["deadline"] and explicit_extension(atxt,b) and not planned:
                m.update(deadline=b,time=clock,planned=False,closed=False,abstract=abstract,verified=NOW.date().isoformat(),note="募集期間の延長を自動検出・公式サイトで要確認");changes=True
            else:
                review.append(propose(m,"deadline",[m.get("deadline"),m.get("time")],[b,clock],abstract,"募集期間変更候補（延長情報も確認）"))
        elif not m.get("abstract"):m["abstract"]=abstract;changes=True
    future=sum(1 for m in rows if m["year"]>=NOW.year and m.get("start"))
    status=f"開催情報 {future} 件・巡回成功 {len(pages)} ページ"
    if not future:status="開催日未確認・"+status
    if errors:status+=f"（一部取得不可 {len(errors)} 件）"
    if not pages:status="取得失敗：全情報源にアクセスできません"
    return rows,review,dict(name=org["name"],society=org["id"],status=status,errors=errors[:8]),changes

def update_data(data,orgs,confirmed=()):
    # Keep every existing record; display only currently registered societies.
    data["societies"]=orgs; checks=[]; review=[]
    changed=merge_confirmed(data,orgs,confirmed)
    for org in orgs:
        rows=[m for m in data["meetings"] if m["society"]==org["id"]]
        before={id(m) for m in rows}
        try:
            rows,c,check,modified=scan(org,rows); review.extend(c);checks.append(check)
            for m in rows:
                if id(m) not in before:data["meetings"].append(m)
            changed=changed or modified
        except Exception as e:
            # One site's unexpected HTML never stops all other societies.
            checks.append(dict(name=org["name"],society=org["id"],status="取得失敗： "+str(e)[:140]))
    unique={json.dumps(c,ensure_ascii=False,sort_keys=True):c for c in review}
    data.update(engineVersion=2,lastRun=NOW.isoformat(),checks=checks,candidates=list(unique.values()))
    if changed:data["updated"]=NOW.date().isoformat()
    return data
def update():
    data=read_json(P/"dist/data.json",{"meetings":[]})
    orgs=read_json(P/"societies.json",[])
    verified=read_json(P/"scripts/confirmed_meetings.json",[])
    manual=read_json(P/"scripts/manual_meetings.json",[])
    update_data(data,orgs,[*verified,*manual])
    (P/"dist/data.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
    (P/"dist/data.js").write_text("window.CONGRESS_DATA="+json.dumps(data,ensure_ascii=False)+";",encoding="utf-8")
    (P/"review.json").write_text(json.dumps(data["candidates"],ensure_ascii=False,indent=2),encoding="utf-8")
    print(f'{len(data["checks"])} societies checked; {len(data["candidates"])} review candidates; engine v2')
if __name__=="__main__":update()
