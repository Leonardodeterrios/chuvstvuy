#!/bin/bash
# Медитации для /spa/: синтез голосом Яндекс SpeechKit и загрузка в публичный бакет. Запуск в Cloud Shell.
set -e
FOLDER=b1g4ee9h4vh8thnpp6gm; BUCKET=chuvstvuy-audio; H=${H:-main}
curl -s -o /tmp/scripts.json https://raw.githubusercontent.com/Leonardodeterrios/chuvstvuy/$H/tools/med/scripts.json
yc storage bucket get $BUCKET >/dev/null 2>&1 || yc storage bucket create --name $BUCKET --default-storage-class standard --max-size 1073741824 --public-read >/dev/null
T=$(yc iam create-token)
mkdir -p /tmp/med && cd /tmp/med
for id in $(python3 -c "import json;print(' '.join(json.load(open('/tmp/scripts.json'))))"); do
  python3 -c "import json,sys;print(json.load(open('/tmp/scripts.json'))[sys.argv[1]])" $id > $id.ssml
  curl -sf -H "Authorization: Bearer $T" --data-urlencode "ssml@$id.ssml" -d lang=ru-RU -d voice=${VOICE:-marina} -d speed=0.85 -d format=mp3 -d folderId=$FOLDER \
    https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize -o $id.mp3 && echo "$id $(stat -c%s $id.mp3)" || echo "$id ОШИБКА"
done
unset T
for f in *.mp3; do yc storage s3api put-object --bucket $BUCKET --key med/$f --body $f --content-type audio/mpeg --acl public-read >/dev/null && echo "загружен $f"; done
echo "Готово: https://storage.yandexcloud.net/$BUCKET/med/<id>.mp3"
