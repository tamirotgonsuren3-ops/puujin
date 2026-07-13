#!/usr/bin/env bash

# This file is loaded by the entrypoint script, which sets the KIM_KEY
source ~/.kim_api.env

# Calculate the model run time (a few hours in the past)
run=$(date -u -d '5 hours ago' +'%Y%m%d%H')00



rawdir=./kim_raw/$run; mkdir -p "$rawdir"

echo "Fetching KIM data for run: $run"

curl -sG 'https://apihub.kma.go.kr/api/typ02/openApi/NwpModelInfoService/getKimPrs' \
     --data-urlencode "authKey=$KIM_KEY" \
     --data-urlencode "base_time=$run" \
     --data-urlencode "dataType=JSON" | \
jq -r '.response.body.items[].fileUrl' | \
grep 'prs' | \
xargs -I{} wget -nc -q -P "$rawdir" {}