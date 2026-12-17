"""Owner-only YouTube uploader. Private by default; never silently retry an ambiguous upload."""
import argparse
import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from episode_slots import SLOTS,SLOT_ID
from episode_seo import description,youtube_tags

UPLOAD_SCOPE="https://www.googleapis.com/auth/youtube.upload"
READ_SCOPE="https://www.googleapis.com/auth/youtube.readonly"

def refresh():
    required=("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN")
    missing=[k for k in required if not os.environ.get("KPOP_YOUTUBE_"+k)]
    if missing:
        raise SystemExit("Missing KPOP_YOUTUBE credential names: "+", ".join(missing))
    data=urlencode({"client_id":os.environ["KPOP_YOUTUBE_CLIENT_ID"],"client_secret":os.environ["KPOP_YOUTUBE_CLIENT_SECRET"],"refresh_token":os.environ["KPOP_YOUTUBE_REFRESH_TOKEN"],"grant_type":"refresh_token"}).encode()
    try:
        with urlopen(Request("https://oauth2.googleapis.com/token",data=data),timeout=30) as r:
            token=json.load(r)
    except HTTPError as e:
        raise SystemExit("OAuth refresh failed: HTTP "+str(e.code)) from None
    scopes=set(token.get("scope","").split())
    if scopes and UPLOAD_SCOPE not in scopes and "https://www.googleapis.com/auth/youtube" not in scopes and "https://www.googleapis.com/auth/youtube.force-ssl" not in scopes:
        raise SystemExit("Token does not grant YouTube upload permission")
    return token["access_token"],scopes

def service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    token,scopes=refresh()
    return build("youtube","v3",credentials=Credentials(token=token),cache_discovery=False),scopes

def verify_channel(api):
    expected=json.loads(Path(__file__).with_name("settings.json").read_text())["publish"]["youtube"]["channelId"]
    if os.environ.get("KPOP_YOUTUBE_CHANNEL_ID",expected)!=expected:
        raise SystemExit("Channel configuration mismatch")
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",expected):
        raise SystemExit("Set KPOP_YOUTUBE_CHANNEL_ID to the new channel's actual ID before uploading")
    result=api.channels().list(part="id,snippet",mine=True).execute(num_retries=0)
    matches=[c for c in result.get("items",[]) if c["id"]==expected]
    if len(matches)!=1 or len(result.get("items",[]))!=1:
        raise SystemExit("Authenticated channel does not match the expected K-POP channel")
    print("Channel verified:",expected)
    return expected

def save_state(path,state):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state,indent=2))
    tmp.replace(path)

def thumbnail(api,video_id,path):
    from googleapiclient.http import MediaFileUpload
    for _ in range(40):
        result=api.videos().list(part="processingDetails,status",id=video_id).execute(num_retries=0)
        items=result.get("items",[])
        if not items: raise RuntimeError("Video not found")
        processing=items[0].get("processingDetails",{}).get("processingStatus")
        if processing=="succeeded":
            api.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(path),mimetype="image/jpeg")).execute(num_retries=0)
            return
        if processing in ("failed","terminated"):
            raise RuntimeError("YouTube processing failed")
        time.sleep(15)
    raise RuntimeError("Video processing pending; rerun to apply thumbnail without uploading again")

def recent_videos(api):
    channels=api.channels().list(part="contentDetails",mine=True).execute(num_retries=0)["items"]
    playlist=channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items=api.playlistItems().list(part="contentDetails",playlistId=playlist,maxResults=50).execute(num_retries=0).get("items",[])
    ids=[x["contentDetails"]["videoId"] for x in items]
    if not ids:return []
    return api.videos().list(part="snippet,status",id=",".join(ids),maxResults=50).execute(num_retries=0).get("items",[])

def inspect_latest(api):
    """Read-only deployment check. Do not log unrelated channel content."""
    import datetime as dt
    kst=dt.timezone(dt.timedelta(hours=9))
    now=dt.datetime.now(kst)
    hour,key=next(((h,k) for h,k in SLOTS if h<=now.hour),SLOTS[0])
    target=now.replace(hour=hour,minute=0,second=0,microsecond=0)
    if target>now:target-=dt.timedelta(days=1)
    slot=str(target.date())+"-"+key
    marker="KPOP episode: "+slot
    videos=recent_videos(api)
    found=0
    recent=0
    for v in videos:
        snippet=v.get("snippet",{})
        stamp=snippet.get("publishedAt")
        if stamp and dt.datetime.fromisoformat(stamp.replace("Z","+00:00"))>=target:
            recent+=1
        if marker in snippet.get("description","").splitlines():
            found+=1
            status=v.get("status",{})
            print("Episode status:",slot,status.get("uploadStatus"),status.get("privacyStatus"))
    print("Read-only channel check:",slot,"marker matches:",found,"uploads since slot:",recent,"checked:",len(videos))

def find_slot_video(api,slot):
    marker="KPOP episode: "+slot
    videos=recent_videos(api)
    matches=[v for v in videos if marker in v["snippet"].get("description","").splitlines()]
    if len(matches)>1:raise RuntimeError("Duplicate channel episode marker; inspect")
    return matches[0]["id"] if matches else None

def upload(episode,privacy):
    from googleapiclient.http import MediaFileUpload
    api,_=service()
    expected=verify_channel(api)
    metadata=json.loads((episode/"metadata.json").read_text())
    if metadata.get("distribution_approved") is not True:
        raise SystemExit("Distribution permission missing")
    video=episode/"short.mp4";cover=episode/"thumbnail.jpg"
    if not video.is_file() or not cover.is_file():
        raise SystemExit("Render and review short.mp4 and thumbnail.jpg first")
    statefile=episode/"youtube.json"
    state=json.loads(statefile.read_text()) if statefile.exists() else {}
    if state and (state.get("channel")!=expected or state.get("privacy")!=privacy):
        raise SystemExit("Existing state differs from requested channel or visibility; inspect manually")
    if state.get("status")=="upload_requested" and not state.get("video_id"):
        raise SystemExit("Previous upload outcome unknown. Inspect YouTube Studio before resetting state.")
    if not state.get("video_id") and SLOT_ID.fullmatch(metadata.get("id","")):
        prior=find_slot_video(api,metadata["id"])
        if prior:
            state={"status":"uploaded","channel":expected,"privacy":privacy,"video_id":prior}
            save_state(statefile,state)
    if not state.get("video_id"):
        state={"status":"upload_requested","channel":expected,"privacy":privacy}
        save_state(statefile,state)
        desc=description(metadata)+"\n\nKPOP episode: "+metadata["id"]
        tags=youtube_tags(metadata)
        body={"snippet":{"title":metadata["title"][:100],"description":desc,"categoryId":"24","tags":tags,"defaultLanguage":"en"},"status":{"privacyStatus":privacy,"selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}
        request=api.videos().insert(part="snippet,status",body=body,notifySubscribers=(privacy=="public"),media_body=MediaFileUpload(str(video),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True))
        response=None
        while response is None:
            _,response=request.next_chunk(num_retries=0)
        state["video_id"]=response["id"];state["status"]="uploaded"
        save_state(statefile,state)
        if response.get("snippet",{}).get("channelId")!=expected:
            raise RuntimeError("Upload channel mismatch; inspect immediately")
    if state.get("status")!="thumbnail_set":
        thumbnail(api,state["video_id"],cover)
        state["status"]="thumbnail_set";save_state(statefile,state)
    actual=api.videos().list(part="status",id=state["video_id"]).execute(num_retries=0).get("items",[])
    visibility=actual[0]["status"]["privacyStatus"] if actual else "unknown"
    state["actual_privacy"]=visibility;save_state(statefile,state)
    print("YouTube video:",state["video_id"],"actual visibility:",visibility)
    if visibility!=privacy:raise RuntimeError("YouTube did not grant requested visibility: "+visibility)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--check",action="store_true")
    p.add_argument("--verify-channel",action="store_true")
    p.add_argument("--inspect-latest",action="store_true")
    p.add_argument("--episode",type=Path)
    p.add_argument("--approved",action="store_true")
    p.add_argument("--privacy",choices=("private","unlisted","public"),default="private")
    a=p.parse_args()
    if a.check:
        _,scopes=refresh()
        print("OAuth refresh succeeded; no upload made.")
        print("Read-only scope present:",READ_SCOPE in scopes)
    elif a.inspect_latest:
        api,_=service();verify_channel(api);inspect_latest(api)
    elif a.verify_channel:
        api,_=service();verify_channel(api)
    elif a.episode and a.approved: upload(a.episode,a.privacy)
    else: p.error("Use --check, --verify-channel, or --episode PATH --approved")
if __name__=="__main__":
    main()
