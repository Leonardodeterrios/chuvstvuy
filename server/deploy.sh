#!/usr/bin/env bash
# Развёртывание кабинета мастера в Yandex Cloud. Запускать в Cloud Shell консоли Yandex Cloud:
#   git clone https://github.com/Leonardodeterrios/chuvstvuy && bash chuvstvuy/server/deploy.sh
# Повторный запуск безопасен: создаёт только то, чего нет, и выкладывает новую версию функции.
# Секрет подписи генерируется здесь и сразу кладётся в Lockbox, на экран не выводится.
set -euo pipefail
cd "$(dirname "$0")"

FOLDER=${FOLDER:-$(yc config get folder-id 2>/dev/null || true)}
if [ -z "$FOLDER" ]; then FOLDER=$(yc resource-manager folder list --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)[0]["id"])'); fi
SA=cabinet-fn
FN=cabinet
GW=cabinet-gw
SECRET_NAME=cabinet
BUCKET_FILE=.bucket

echo "Каталог: $FOLDER"

# 1. Сервисный аккаунт функции
if ! yc iam service-account get --name $SA >/dev/null 2>&1; then
  yc iam service-account create --name $SA --description "Кабинет мастера: функция" >/dev/null
fi
SA_ID=$(yc iam service-account get --name $SA --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')

# 2. Закрытый бакет для данных
BUCKET=$(yc storage bucket list --format json | python3 -c 'import json,sys;b=[x["name"] for x in json.load(sys.stdin) if x["name"].startswith("chuvstvuy-cabinet-")];print(b[0] if b else "")')
if [ -z "$BUCKET" ]; then
  BUCKET="chuvstvuy-cabinet-$(openssl rand -hex 4)"
  yc storage bucket create --name "$BUCKET" --default-storage-class standard --max-size 1073741824 >/dev/null
fi
echo "Бакет: $BUCKET"

# 3. Секрет подписи сессий в Lockbox
if ! yc lockbox secret get --name $SECRET_NAME >/dev/null 2>&1; then
  yc lockbox secret create --name $SECRET_NAME --description "Кабинет мастера: ключ подписи" \
    --payload "[{\"key\":\"SECRET\",\"text_value\":\"$(openssl rand -hex 32)\"}]" >/dev/null
fi
SECRET_ID=$(yc lockbox secret get --name $SECRET_NAME --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')

# TG_API: адрес прокси Telegram (Cloudflare Worker), хранится в .tgapi рядом со скриптом
TG_API=${TG_API:-$(cat .tgapi 2>/dev/null || true)}; [ -n "$TG_API" ] && echo "$TG_API" > .tgapi

# 3б. Токен Telegram-бота: секрет cabinet-tg с ключом TG_TOKEN владелец создаёт сам в консоли (Lockbox)
TG_ARGS=()
TG_ID=$(yc lockbox secret get --name cabinet-tg --format json 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])' 2>/dev/null || true)
if [ -n "$TG_ID" ]; then TG_ARGS=(--secret id=$TG_ID,key=TG_TOKEN,environment-variable=TG_TOKEN); echo "Бот: токен найден"; fi
# Метрика: ключ METRIKA_TOKEN в том же секрете (если владелец его добавил); значение не выводим
if [ -n "$TG_ID" ] && yc lockbox payload get --id $TG_ID --format json 2>/dev/null | python3 -c 'import json,sys;sys.exit(0 if any(e["key"]=="METRIKA_TOKEN" for e in json.load(sys.stdin)["entries"]) else 1)'; then
  TG_ARGS+=(--secret id=$TG_ID,key=METRIKA_TOKEN,environment-variable=METRIKA_TOKEN); echo "Метрика: токен найден"
fi
# Конкурс: ключ OPENROUTER_KEY (если есть, используется вместо OpenAI)
if [ -n "$TG_ID" ] && yc lockbox payload get --id $TG_ID --format json 2>/dev/null | python3 -c 'import json,sys;sys.exit(0 if any(e["key"]=="OPENROUTER_KEY" for e in json.load(sys.stdin)["entries"]) else 1)'; then
  TG_ARGS+=(--secret id=$TG_ID,key=OPENROUTER_KEY,environment-variable=OPENROUTER_KEY); echo "OpenRouter: ключ найден"
fi
# Конкурс «Отпусти год»: ключ OPENAI_KEY в том же секрете (запросы идут через воркер Cloudflare, путь /oai)
if [ -n "$TG_ID" ] && yc lockbox payload get --id $TG_ID --format json 2>/dev/null | python3 -c 'import json,sys;sys.exit(0 if any(e["key"]=="OPENAI_KEY" for e in json.load(sys.stdin)["entries"]) else 1)'; then
  TG_ARGS+=(--secret id=$TG_ID,key=OPENAI_KEY,environment-variable=OPENAI_KEY); echo "OpenAI: ключ найден"
fi

# 4. Права сервисного аккаунта: только этот бакет и этот секрет
yc storage bucket update --name "$BUCKET" --grants grant-type=grant-type-account,grantee-id=$SA_ID,permission=permission-full-control >/dev/null 2>&1 || true
yc resource-manager folder add-access-binding "$FOLDER" --role storage.editor --subject serviceAccount:$SA_ID >/dev/null 2>&1 || true
yc lockbox secret add-access-binding --id $SECRET_ID --role lockbox.payloadViewer --subject serviceAccount:$SA_ID >/dev/null 2>&1 || true
[ -n "$TG_ID" ] && { yc lockbox secret add-access-binding --id $TG_ID --role lockbox.payloadViewer --subject serviceAccount:$SA_ID >/dev/null 2>&1 || true; }

# 5. Функция
if ! yc serverless function get --name $FN >/dev/null 2>&1; then
  yc serverless function create --name $FN --description "Кабинет мастера" >/dev/null
fi
FN_ID=$(yc serverless function get --name $FN --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
yc serverless function version create --function-name $FN --runtime python312 --entrypoint index.handler \
  --memory 256m --execution-timeout 60s --source-path ./cabinet --service-account-id $SA_ID \
  --environment STORE=/function/storage/cab${TG_API:+,TG_API=$TG_API} \
  --secret id=$SECRET_ID,key=SECRET,environment-variable=SECRET "${TG_ARGS[@]}" \
  --mount type=object-storage,mount-point=cab,bucket=$BUCKET,mode=rw >/dev/null
echo "Функция: $FN_ID"

# 6. API-шлюз: все пути на функцию, функция закрыта, шлюз вызывает её от сервисного аккаунта
yc serverless function add-access-binding --name $FN --role functions.functionInvoker --subject serviceAccount:$SA_ID >/dev/null 2>&1 || true
SPEC=$(mktemp)
cat > "$SPEC" <<YAML
openapi: 3.0.0
info: {title: cabinet, version: 1.0.0}
paths:
  /{path+}:
    x-yc-apigateway-any-method:
      parameters:
        - {name: path, in: path, required: true, schema: {type: string}}
      x-yc-apigateway-integration:
        type: cloud_functions
        function_id: $FN_ID
        service_account_id: $SA_ID
        payload_format_version: "1.0"
YAML
if yc serverless api-gateway get --name $GW >/dev/null 2>&1; then
  yc serverless api-gateway update --name $GW --spec "$SPEC" >/dev/null
else
  yc serverless api-gateway create --name $GW --spec "$SPEC" >/dev/null
fi
rm -f "$SPEC"
DOMAIN=$(yc serverless api-gateway get --name $GW --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["domain"])')
echo "API: https://$DOMAIN"
echo "$BUCKET" > "$BUCKET_FILE"

# 7. Таймеры бота (время UTC): 06:00 = 9:00 Москвы отчёт владельцам, 18:50 = 21:50 Москвы вопросы в рабочие чаты, управляющей и владельцам
if [ -n "$TG_ID" ]; then
  yc serverless trigger delete --name cabinet-ask >/dev/null 2>&1  # старый вопрос в 21:00, теперь всё в 21:50
  for T in "report 0 6" "close 50 18"; do
    set -- $T
    C="$2 $3 ? * * *"
    [ "$(yc serverless trigger get --name cabinet-$1 --format json 2>/dev/null | grep -o '"cron_expression": *"[^"]*"' | sed 's/.*: *"//;s/"$//')" = "$C" ] && continue
    yc serverless trigger delete --name cabinet-$1 >/dev/null 2>&1
    yc serverless trigger create timer --name cabinet-$1 \
      --cron-expression "$C" --payload "$1" --invoke-function-id $FN_ID \
      --invoke-function-service-account-id $SA_ID >/dev/null
  done
  echo "Таймеры бота: есть"
fi
