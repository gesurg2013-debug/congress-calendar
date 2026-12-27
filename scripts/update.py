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
UA="CongressCalendarMonitor/1.0 (public conference metadata; one daily check)"
session=requests.Session(); session.headers["User-Agent"]=UA
session.trust_env=False
ROBOT={}; CACHE={}; MAX=2_000_000
NOW=dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
def norm(s):return unicodedata.normalize("NFKC",s).replace("〜","~").replace("～","~").replace("－","-")
def valid(u):
    p=urlparse(u)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.port not in (None,443):raise ValueError("HTTPS public URL required")
    for entry in socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(entry[4][0]).is_global:raise ValueError("non-public host")
    return u
def raw(u):
    for _ in range(4):
        valid(u)
        with session.get(u,timeout=(5,15),stream=True,allow_redirects=False) as r:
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
    if u in CACHE:return CACHE[u]
    if not allowed(u):raise ValueError("robots.txt disallows or unavailable")
    b,final=raw(u)
    if final!=u and not allowed(final):raise ValueError("redirect disallowed")
    soup=html.fromstring(b)
    for tag in soup.xpath("//script|//style|//noscript|//svg"):
        tag.drop_tree()
    links=[]
    for a in soup.xpath("//a[@href]"):
        href=urldefrag(urljoin(final,a.get("href")))[0]
        if urlparse(href).scheme!="https" or re.search(r"\.(pdf|zip|jpg|png|docx?|xlsx?)$",urlparse(href).path,re.I):continue
        title=norm(" ".join([a.text_content(),a.get("title","")," ".join(i.get("alt","") for i in a.xpath(".//img"))]))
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
            if kind=="abstract" and re.search("延長|再延長",segment[:min(len(segment),m.end()+100)]):continue
            clock=re.match(r"\s*(?:正午|(\d{1,2})\s*[:時]\s*(\d{2})?\s*分?)",tail)
            h=None
            if clock:
                h="12:00" if "正午" in clock[0] else (f"{int(clock[1]):02}:{int(clock[2] or 0):02}" if int(clock[1])<24 and int(clock[2] or 0)<60 else None)
            found.append((a.isoformat(),b.isoformat(),h,"予定" in segment[:m.end()+12]))
            break
    unique=list(dict.fromkeys(found))
    return unique[0] if len(unique)==1 else None
def numbered(text):return {int(x) for x in re.findall(r"第\s*(\d{1,3})\s*回",text)}
def meeting_title(text,n,name):
    return bool(re.search(r"第\s*"+str(n)+r"\s*回[^\n]{0,55}(?:学術集会|総会|大会|学会週間)",text)) and (name.split("（")[0] in text or name=="JDDW（日本消化器関連学会週間）" and "JDDW" in text)
def candidates_from(text,links,org,known):
    out=[]
    # Split by conference heading, not arbitrary numbers; date strings stay attached to each event.
    head=re.compile(r"第\s*(\d{1,3})\s*回[^\n]{0,64}(?:総会|学術集会|大会|学会週間)")
    matches=list(head.finditer(text))
    for j,m in enumerate(matches):
        n=int(m[1])
        if n in known:continue
        chunk=text[m.start():min(m.start()+900,matches[j+1].start() if j+1<len(matches) else len(text))]
        p=parse_period(chunk,"meeting")
        if not p or int(p[0][:4])<NOW.year:continue
        if known and not (max(known)<n<=max(known)+4):continue
        venue=re.search(r"(?:会\s*場|開催地)\s*[:：]?\s*([^\n]{3,150})",chunk)
        urls=[u for u,t in links if re.search(r"第\s*"+str(n)+r"\s*回",t)]
        out.append(dict(society=org["id"],number=n,year=int(p[0][:4]),start=p[0],end=p[1],venue=venue[1] if venue else None,site=urls[0] if len(set(urls))==1 else None,source=org["url"],reason="新規開催回：会場・大会URLを要確認"))
    return out
def propose(m,field,old,new,source,reason):
    return dict(society=m["society"],number=m["number"],year=m["year"],field=field,old=old,new=new,source=source,reason=reason)
def update():
    data=json.loads((P/"dist/data.json").read_text());orgs=json.loads((P/"societies.json").read_text())
    data["societies"]=orgs;checks=[];cands=[];changed=False
    if "societies-additions.json" in [p.name for p in P.iterdir()]:print("Import via scripts/import_societies.py first")
    for org in orgs:
        rows=[m for m in data["meetings"] if m["society"]==org["id"]]
        try:
            root,links,source=fetch(org["url"])
            cands+=candidates_from(root,links,org,{m["number"] for m in rows})
            discovered=[(u,t) for u,t in links if re.search(r"学術集会|総会|大会|開催案内|会期|公式サイト",t) and u!=source]
            # A bounded link walk; only official outgoing links and known conference sources.
            for u,t in discovered[:4]:
                try:
                    txt,ln,_=fetch(u);cands+=candidates_from(txt,ln,org,{m["number"] for m in rows})
                except Exception:pass
            for m in rows:
                if m["year"]<NOW.year-1:continue
                # Re-discover current conference site using the exact meeting number.
                for u,t in links:
                    if not m.get("site") and re.search(r"第\s*"+str(m["number"])+r"\s*回",t):
                        try:
                            txt,ln,_=fetch(u)
                            if meeting_title(txt,m["number"],m["name"]):
                                cands.append(propose(m,"site",None,u,u,"大会サイト候補"))
                        except Exception:pass
                target=m.get("site")
                if not target:continue
                try:txt,ln,final=fetch(target)
                except Exception as e:
                    cands.append(propose(m,"site",target,None,target,"巡回失敗："+str(e)[:140]));continue
                if not meeting_title(txt,m["number"],m["name"]):
                    cands.append(propose(m,"site",target,None,target,"大会名・開催回の一致を確認できない"));continue
                # Do not write changed dates silently: official changes are reviewable.
                p=parse_period(txt,"meeting")
                if p and (p[0],p[1])!=(m["start"],m["end"]):
                    cands.append(propose(m,"meeting_dates",[m["start"],m["end"]],list(p[:2]),target,"開催日変更候補"))
                abstract=m.get("abstract")
                abstract_links=[u for u,t in ln if re.search(r"演題(募集|登録|応募)|Call for Abstract",t,re.I) and not re.search("採否|指定|結果|確認|修正",t)]
                if not abstract and len(set(abstract_links))==1:abstract=abstract_links[0]
                if not abstract:continue
                try:atxt,_,_=fetch(abstract)
                except Exception as e:
                    cands.append(propose(m,"abstract",abstract,None,abstract,"演題募集ページ取得失敗："+str(e)[:120]));continue
                if not meeting_title(atxt,m["number"],m["name"]) and abstract!=m.get("abstract"):
                    cands.append(propose(m,"abstract",None,abstract,abstract,"演題ページ候補：大会名未確認"));continue
                period=parse_period(atxt,"abstract")
                if period:
                    a,b,clock,planned=period
                    if dt.date.fromisoformat(b)>dt.date.fromisoformat(m["start"]):continue
                    if m.get("deadline") and (m["deadline"]!=b or m.get("time")!=clock):
                        cands.append(propose(m,"deadline",[m.get("deadline"),m.get("time")],[b,clock],abstract,"募集期間変更候補（延長情報も確認）"))
                    elif not m.get("deadline"):
                        m.update(opens=a,deadline=b,time=clock,planned=planned,abstract=abstract,verified=NOW.date().isoformat(),provenance="自動抽出（公式募集期間）");changed=True
                    elif not m.get("abstract"):
                        m["abstract"]=abstract;changed=True
                elif "延長" in atxt:
                    cands.append(propose(m,"deadline",m.get("deadline"),None,abstract,"延長表記あり・日程要確認"))
            checks.append(dict(name=org["name"],status="巡回済み（要確認候補は別記）"))
        except Exception as e:checks.append(dict(name=org["name"],status="取得失敗："+str(e)[:140]))
    # New conference records with explicit date + venue enter the list as unverified
    # candidates, preserving their primary source. Conflicting matches stay in review.
    by_key={}
    for c in cands:
        if "field" not in c and c.get("venue"):by_key.setdefault((c["society"],c["number"]),[]).append(c)
    for (sid,n),group in by_key.items():
        signatures={(c["start"],c["end"],c["venue"]) for c in group}
        if len(signatures)!=1 or any(m["society"]==sid and m["number"]==n for m in data["meetings"]):continue
        c=group[0];org=next(x for x in orgs if x["id"]==sid)
        data["meetings"].append(dict(id=f"{sid}-{n}",society=sid,number=n,year=c["year"],name=org["name"],start=c["start"],end=c["end"],city=None,venue=c["venue"],site=c["site"],abstract=None,opens=None,deadline=None,time=None,planned=False,source=c["source"],closed=False,note="新規自動検出・開催情報を公式サイトで要確認",verified=NOW.date().isoformat(),provenance="自動検出（未確認）"));changed=True
    unique={json.dumps(c,ensure_ascii=False,sort_keys=True):c for c in cands}
    data.update(lastRun=NOW.isoformat(),checks=checks,candidates=list(unique.values()))
    if changed:data["updated"]=NOW.date().isoformat()
    (P/"dist/data.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
    (P/"dist/data.js").write_text("window.CONGRESS_DATA="+json.dumps(data,ensure_ascii=False)+";")
    (P/"review.json").write_text(json.dumps(data["candidates"],ensure_ascii=False,indent=2))
    print(f"{len(checks)} societies checked; {len(unique)} review candidates; updated={changed}")
if __name__=="__main__":update()
