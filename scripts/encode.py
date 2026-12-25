name: Titan Encode

on:
  repository_dispatch:
    types: [encode]
  schedule:
    - cron: "*/5 * * * *"
  workflow_dispatch:

concurrency:
  group: titan-encode-queue
  cancel-in-progress: false

jobs:
  claim:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    outputs:
      matrix: ${{ steps.poll.outputs.matrix }}
      count: ${{ steps.poll.outputs.count }}
    steps:
      - name: برداشتن کار از صف ورکر
        id: poll
        env:
          WORKER_URL: ${{ secrets.WORKER_URL }}
          WORKER_SECRET: ${{ secrets.WORKER_SECRET }}
        run: |
          python3 - <<'PY' >> "$GITHUB_OUTPUT"
          import json, os, urllib.request
          base = os.environ["WORKER_URL"].rstrip("/")
          req = urllib.request.Request(
              base + "/gh-poll",
              data=b"{}",
              headers={
                  "Content-Type": "application/json",
                  "x-worker-secret": os.environ["WORKER_SECRET"],
              },
          )
          data = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
          jobs = data.get("jobs", [])
          items = []
          for j in jobs:
              try:
                  qs = json.loads(j.get("qualities") or "[]")
              except Exception:
                  qs = []
              if not qs:
                  qs = ["720"]
              for q in qs:
                  items.append({
                      "id": j.get("id") or "",
                      "quality": str(q),
                      "qualities": j.get("qualities") or "[]",
                      "formats": j.get("formats") or "[]",
                      "magnet": j.get("magnet") or "",
                      "title": j.get("title") or "",
                      "episode": j.get("episode") or "",
                      "sub_file_id": j.get("sub_file_id") or "",
                      "sub_name": j.get("sub_name") or "",
                      "dest_chat": j.get("dest_chat") or "",
                      "caption": j.get("caption") or "",
                  })
          print("matrix=" + json.dumps({"include": items}))
          print("count=" + str(len(items)))
          PY

  encode:
    needs: claim
    if: needs.claim.outputs.count != '0' && needs.claim.outputs.count != ''
    runs-on: ubuntu-latest
    timeout-minutes: 350
    strategy:
      fail-fast: false
      matrix: ${{ fromJSON(needs.claim.outputs.matrix) }}
    steps:
      - name: گرفتن کد ریپو
        uses: actions/checkout@v4

      - name: نصب ابزارها
        run: |
          sudo apt-get update -qq
          sudo apt-get install -y -qq aria2 mkvtoolnix ffmpeg fonts-noto-core

      - name: پایتون
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: نصب Telethon
        run: pip install --quiet telethon

      - name: انکود و آپلود
        env:
          JOB_ID: ${{ matrix.id }}
          QUALITY: ${{ matrix.quality }}
          QUALITIES: ${{ matrix.qualities }}
          FORMATS: ${{ matrix.formats }}
          MAGNET: ${{ matrix.magnet }}
          TITLE: ${{ matrix.title }}
          EPISODE: ${{ matrix.episode }}
          SUB_FILE_ID: ${{ matrix.sub_file_id }}
          SUB_NAME: ${{ matrix.sub_name }}
          DEST_CHAT: ${{ matrix.dest_chat }}
          CAPTION: ${{ matrix.caption }}
          WORKER_URL: ${{ secrets.WORKER_URL }}
          WORKER_SECRET: ${{ secrets.WORKER_SECRET }}
          BOT_TOKEN: ${{ secrets.BOT_TOKEN }}
          TELEGRAM_API_ID: ${{ secrets.TELEGRAM_API_ID }}
          TELEGRAM_API_HASH: ${{ secrets.TELEGRAM_API_HASH }}
          TELEGRAM_SESSION: ${{ secrets.TELEGRAM_SESSION }}
        run: python scripts/encode.py
