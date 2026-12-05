import sys, os, re, cv2, numpy as np
from rapidocr_onnxruntime import RapidOCR

n = int(sys.argv[1])
lim = None
if len(sys.argv) > 2 and sys.argv[2] not in ("x", "-", "none", ""):
    lim = float(sys.argv[2])
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else 0

part_path = f"transcripts/ocr/{n:02d}.part"
txt_path = f"transcripts/ocr/{n:02d}.txt"
out_path = txt_path if lim is None else f"/tmp/t{n}.txt"

o = RapidOCR()
cap = cv2.VideoCapture(f"videos/{n:02d}.mp4")
fps = cap.get(5)
BAD = re.compile(r"AI短视频|短视频教程|教程教学|bilibili|上量|SHANGLIANG|TECHNOLOGY|LIBTV|LIB TV", re.I)

last = ""
if lim is None and t0 > 0 and os.path.exists(part_path):
    fo = open(part_path, "a")
    lines = [ln.rstrip("\n") for ln in open(part_path) if ln.strip()]
    if lines:
        m = re.match(r"\[\d+:\d+\] (.*)", lines[-1])
        if m:
            last = m.group(1)
else:
    fo = open(part_path, "w") if lim is None else None

out = []
prev = None
t = t0
while True:
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
    ok, f = cap.read()
    if not ok or (lim is not None and t > lim):
        break
    g = cv2.cvtColor(f[385:450, 200:650], cv2.COLOR_BGR2GRAY)
    if prev is not None and np.mean(cv2.absdiff(g, prev)) < 1.5:
        t += 1
        continue
    prev = g
    r, _ = o(f)
    items = []
    for b, tx, c in (r or []):
        if float(c) < 0.5:
            continue
        ys = [p[1] for p in b]
        xs = [p[0] for p in b]
        cy = sum(ys) / 4
        cx = sum(xs) / 4
        if max(ys) - min(ys) >= 18 and 395 <= cy <= 445 and 200 <= cx <= 650 and not BAD.search(tx):
            items.append((min(xs), tx))
    items.sort()
    txt = "".join(x[1] for x in items).strip()
    if txt and txt != last:
        line = f"[{int(t//60):02d}:{int(t%60):02d}] {txt}"
        out.append(line)
        last = txt
        if fo:
            fo.write(line + "\n")
            fo.flush()
    elif not txt:
        last = ""
    t += 1

if fo:
    fo.close()
if lim is None:
    # Always write the complete .part (includes any resumed prefix).
    open(out_path, "w").write(open(part_path).read() if os.path.exists(part_path) else "\n".join(out) + "\n")
else:
    open(out_path, "w").write("\n".join(out) + "\n")
print(f"done {n:02d} lines={sum(1 for _ in open(out_path))} last={open(out_path).read().strip().splitlines()[-1] if os.path.getsize(out_path) else 'empty'}", flush=True)
