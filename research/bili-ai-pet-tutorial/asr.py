import os,time,subprocess
import numpy as np
from faster_whisper import WhisperModel
m=WhisperModel("large-v3-turbo",device="cpu",compute_type="int8",cpu_threads=8)
for n in range(1,13):
    a=f"audio/{n:02d}.wav"; o=f"transcripts/{n:02d}.txt"
    while not os.path.exists(a) or not os.path.exists(f"videos/{n:02d}.mp4"): time.sleep(10)
    time.sleep(3)
    if os.path.exists(o): continue
    t=time.time()
    seg,_=m.transcribe(np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i',a,'-f','f32le','-ac','1','-ar','16000','-'],capture_output=True).stdout,dtype=np.float32),language="zh",vad_filter=True,initial_prompt="以下是普通话的AI视频制作教程，使用简体中文。")
    with open(o+".tmp","w") as f:
        for s in seg: f.write(f"[{int(s.start//60):02d}:{int(s.start%60):02d}] {s.text.strip()}\n")
    os.rename(o+".tmp",o); print(n,time.time()-t,flush=True)
