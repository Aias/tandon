set -e
cd "$(dirname "$0")"; export BATCH=$1 OMP_NUM_THREADS=1 PYTHONUNBUFFERED=1; T=$2; BASE=$3; shift 3; mkdir -p $BATCH auto crops matte; run="caffeinate -s -i nice -n 8"
if [ $# -gt 0 ]; then
$run bash dbg.sh find.py auto-$BATCH.json "$@" > $BATCH/find.log 2> $BATCH/find.err
$run bash dbg.sh register.py auto-$BATCH.json reg-$BATCH.json > $BATCH/reg.log 2> $BATCH/reg.err
fi
$run bash dbg.sh batch.py auto-$BATCH.json reg-$BATCH.json final-$BATCH.json $FLAGS > $BATCH/cut.log 2> $BATCH/cut.err
$run python3 owners.py $BATCH $T $BASE | tee $BATCH/owners.log
$run bash dbg.sh sheets.py $BATCH | tee $BATCH/sheets.log
grep -v ' reg ' $BATCH/cut.log | cut -c1-2500
