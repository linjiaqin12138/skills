(for n in 1 7 4 3 8 10 12; do taskset -c 0-3 python3 ocr2.py $n; done) &
(for n in 5 2 6 9 11; do taskset -c 4-7 python3 ocr2.py $n; done) &
wait
