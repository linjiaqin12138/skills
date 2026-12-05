import requests,subprocess,sys,os
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36","Referer":"https://www.bilibili.com/","Cookie":"buvid3=test"}
bv="BV1nGbP6QEdW"
v=requests.get(f"https://api.bilibili.com/x/web-interface/view?bvid={bv}",headers=H).json()["data"]
for p in v["pages"]:
    n=p["page"]; out=f"videos/{n:02d}.mp4"
    if os.path.exists(out): continue
    d=requests.get(f"https://api.bilibili.com/x/player/playurl?bvid={bv}&cid={p['cid']}&fnval=16&qn=32",headers=H).json()["data"]["dash"]
    vid=sorted(d["video"],key=lambda x:x["bandwidth"])
    vv=[x for x in vid if x["height"]<=720] or vid
    vu=vv[-1]["baseUrl"]; au=sorted(d["audio"],key=lambda x:x["bandwidth"])[-1]["baseUrl"]
    for u,f in((vu,f"/tmp/v{n}.m4s"),(au,f"/tmp/a{n}.m4s")):
        fh=open(f,"wb"); pos=0; tot=None
        while tot is None or pos<tot:
            r=requests.get(u,headers={**H,"Range":f"bytes={pos}-{pos+4*1024*1024-1}"},timeout=60)
            assert r.status_code in(200,206),r.status_code
            tot=int(r.headers["Content-Range"].split("/")[1]); fh.write(r.content); pos+=len(r.content)
        fh.close()
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",f"/tmp/v{n}.m4s","-i",f"/tmp/a{n}.m4s","-c","copy",out],check=True)
    subprocess.run(["ffmpeg","-y","-loglevel","error","-i",out,"-vn","-ac","1","-ar","16000",f"audio/{n:02d}.wav"],check=True)
    print(n,p["part"],flush=True)
