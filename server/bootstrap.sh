#!/usr/bin/env bash
# Создаёт владельца кабинета с номером телефона. PIN владелец задаёт сам при первом входе.
# Запуск в Cloud Shell после deploy.sh:  bash chuvstvuy/server/bootstrap.sh "Имя" "+79991234567"
set -euo pipefail
cd "$(dirname "$0")"
NAME="${1:?имя}"
PHONE="${2:?телефон}"
BUCKET=$(cat .bucket)
TMP=$(mktemp -d)
yc storage s3 cp "s3://$BUCKET/users.json" "$TMP/users.json" >/dev/null 2>&1 || true
# ключ подписи берём из Lockbox в переменную, на экран не выводим
SECRET=$(yc lockbox payload get --name cabinet --key SECRET)
LAST=$(cd cabinet && SECRET="$SECRET" STORE="$TMP" python3 -c "import index,sys; print(index.bootstrap(sys.argv[1], sys.argv[2]))" "$NAME" "$PHONE")
unset SECRET
yc storage s3 cp "$TMP/users.json" "s3://$BUCKET/users.json" >/dev/null
rm -rf "$TMP"
echo "Владелец добавлен, номер на …$LAST. Вход: https://chuvstvuy.com/master/"
