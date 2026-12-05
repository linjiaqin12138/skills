#!/bin/bash
cd /workspace/bili-ai-pet-tutorial
# remaining jobs as: episode:start_sec
JOBS=( "4:71" "6:59" "3:65" "8:121" "9:0" "12:0" "11:0" "10:0" )
idx=0
log=/tmp/ocr_queue.log
echo "$(date '+%H:%M:%S') queue start" >> $log
is_busy() {
  # count ocr2.py processes that are NOT the original 1 and 5 (81111, 81112)
  pgrep -af 'python3 ocr2.py' | grep -v 'ocr2.py 1$' | grep -v 'ocr2.py 5$' | grep -v grep | wc -l
}
while [ $idx -lt ${#JOBS[@]} ]; do
  running=$(is_busy)
  if [ "$running" -lt 2 ]; then
    job=${JOBS[$idx]}
    n=${job%%:*}
    t0=${job##*:}
    if [ -f "transcripts/ocr/$(printf %02d $n).txt" ]; then
      echo "$(date '+%H:%M:%S') skip $n, txt exists" >> $log
      idx=$((idx+1))
      continue
    fi
    echo "$(date '+%H:%M:%S') start $n from $t0 (busy=$running)" >> $log
    nohup python3 ocr2.py $n x $t0 > /tmp/ocr2_$(printf %02d $n).log 2>&1 &
    idx=$((idx+1))
    sleep 3
  else
    sleep 20
  fi
done
# wait until no ocr2 remains
while pgrep -f 'python3 ocr2.py' >/dev/null; do sleep 20; done
echo "$(date '+%H:%M:%S') all ocr done" >> $log
for n in $(seq -w 1 12); do
  if [ -f transcripts/ocr/$n.part ] && [ ! -f transcripts/ocr/$n.txt ]; then
    cp transcripts/ocr/$n.part transcripts/ocr/$n.txt
    echo "$(date '+%H:%M:%S') copied $n.part to txt" >> $log
  fi
done
