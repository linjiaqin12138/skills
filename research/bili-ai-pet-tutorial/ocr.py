import sys,cv2,numpy as np
from rapidocr_onnxruntime import RapidOCR
n=int(sys.argv[1]); step=float(sys.argv[2]) if len(sys.argv)>2 else 1.0
lim=int(sys.argv[3]) if len(sys.argv)>3 else None
o=RapidOCR(); cap=cv2.VideoCapture(f"videos/{n:02d}.mp4"); fps=cap.get(5); total=int(cap.get(7))
out=[]; prev=None; last=""; t=0.0
while True:
    cap.set(cv2.CAP_PROP_POS_FRAMES,int(t*fps)); ok,f=cap.read()
    if not ok or (lim and t>lim): break
    c=f[385:450,:]
    g=cv2.cvtColor(c,cv2.COLOR_BGR2GRAY)
    if prev is not None and np.mean(cv2.absdiff(g,prev))<1.5: t+=step; continue
    prev=g
    c2=cv2.resize(c,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
    r,_=o(c2)
    txt=""
    if r:
        items=[x for x in r if float(x[2])>0.6]
        items.sort(key=lambda x:x[0][0][0])
        txt="".join(x[1] for x in items).replace("—","").replace("_","").strip(" ·.")
    if txt and txt!=last:
        out.append(f"[{int(t//60):02d}:{int(t%60):02d}] {txt}"); last=txt
    elif not txt: last=""
    t+=step
open(f"transcripts/ocr/{n:02d}.txt" if not lim else f"/tmp/ocr_test{n}.txt","w").write("\n".join(out)+"\n")
