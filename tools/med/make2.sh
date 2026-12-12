#!/bin/bash
# Медитации v2: тёплые тексты, голос Алёна (good), своя фоновая музыка. Запуск в Cloud Shell: H=<коммит> bash make2.sh
set -e
H=${H:-main}; BUCKET=chuvstvuy-audio; V=${V:-v2}
python3 -m pip install -q --user --break-system-packages numpy imageio-ffmpeg 2>&1 | tail -1
for f in scripts.json make2.py; do curl -s -o /tmp/$f https://raw.githubusercontent.com/Leonardodeterrios/chuvstvuy/$H/tools/med/$f; done
T=$(yc iam create-token) python3 /tmp/make2.py /tmp/scripts.json
for f in /tmp/med2/*.mp3; do yc storage s3api put-object --bucket $BUCKET --key med/$V/$(basename $f) --body $f --content-type audio/mpeg --acl public-read >/dev/null && echo "загружен $(basename $f)"; done
echo "Готово: https://storage.yandexcloud.net/$BUCKET/med/$V/<id>.mp3"
