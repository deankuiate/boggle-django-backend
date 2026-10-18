#!/usr/bin/env bash
# Plays with the API for you. Start the server first:  python3 manage.py runserver
# Then in ANOTHER terminal:  bash try_it.sh
BASE="${BASE:-http://127.0.0.1:8000/api}"
J='Content-Type: application/json'
id() { python3 -c "import sys,json; print(json.load(sys.stdin)['$1'])"; }

echo "1) Make a 4x4 game";                    GAME=$(curl -s "$BASE/game/4/");           echo "$GAME" | head -c 300; echo
GID=$(echo "$GAME" | id id)
echo; echo "2) See all games";                 curl -s "$BASE/games/" | head -c 300; echo
echo; echo "3) Get ONE game";                  curl -s "$BASE/games/$GID/" | head -c 300; echo
echo; echo "4) Rename the game (update)";      curl -s -X PUT "$BASE/games/$GID/" -H "$J" -d '{"name":"My first game"}' | head -c 200; echo
echo; echo "5) Put a score on the leaderboard"
ENTRY=$(curl -s -X POST "$BASE/games/$GID/leaderboard/" -H "$J" -d '{"player_name":"Sam","words_found_count":5,"total_time_seconds":60}')
echo "$ENTRY"; EID=$(echo "$ENTRY" | id id)
echo; echo "6) Look at the leaderboard";       curl -s "$BASE/games/$GID/leaderboard/"; echo
echo; echo "7) Get that one score by its id";  curl -s "$BASE/leaderboard-entries/$EID/"; echo
echo; echo "8) Delete the score";              curl -s -o /dev/null -w "HTTP %{http_code}\n" -X DELETE "$BASE/leaderboard-entries/$EID/"
echo; echo "9) Delete the game";               curl -s -o /dev/null -w "HTTP %{http_code}\n" -X DELETE "$BASE/games/$GID/"
