#!/bin/zsh
#
# Misst die integrierte Lautheit (Integrated Loudness, LUFS nach EBU R128)
# aller MP3s in einem Verzeichnis (rekursiv) und listet sie sortiert auf,
# damit man auf einen Blick sieht, welche Dateien im Vergleich zu leise
# oder zu laut sind.
#
# LUFS ist die Metrik, die auch Streaming-Dienste (Spotify, YouTube, etc.)
# zur Lautstaerke-Normalisierung nutzen - im Gegensatz zu reinem dB ist sie
# an die menschliche Lautheitswahrnehmung angepasst und daher zwischen
# unterschiedlichen Aufnahmen besser vergleichbar.
#
# Aufruf:
#   ./scripts/mp3-loudness-scan.sh <Verzeichnis> [CSV-Ausgabedatei]
#
# Ohne CSV-Pfad wird nur eine nach Lautheit sortierte Tabelle auf stdout
# ausgegeben. Dateien, die mehr als 3 LU vom Durchschnitt aller gefundenen
# Dateien abweichen, werden markiert.

set -uo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <Verzeichnis> [CSV-Ausgabedatei]" >&2
  exit 1
fi

SRC_ROOT="$1"
CSV_OUT="${2:-}"
FFMPEG="${FFMPEG_BIN:-$(command -v ffmpeg)}"

if [[ ! -d "$SRC_ROOT" ]]; then
  echo "FEHLER: Verzeichnis nicht gefunden: $SRC_ROOT" >&2
  exit 1
fi
if [[ -z "$FFMPEG" || ! -x "$FFMPEG" ]]; then
  echo "FEHLER: ffmpeg nicht gefunden (installieren oder FFMPEG_BIN setzen)" >&2
  exit 1
fi

TMP_LIST=$(mktemp)
trap 'rm -f "$TMP_LIST"' EXIT

count_ok=0
count_failed=0

while IFS= read -r file; do
  raw=$("$FFMPEG" -i "$file" -af loudnorm=print_format=json -f null - < /dev/null 2>&1)
  lufs=$(print -r -- "$raw" | grep '"input_i"' | head -1 | sed -E 's/.*"input_i"[[:space:]]*:[[:space:]]*"([^"]+)".*/\1/')

  if [[ -z "$lufs" || "$lufs" == "-inf" ]]; then
    echo "FEHLER: Konnte Lautheit nicht messen, überspringe: $file" >&2
    count_failed=$((count_failed + 1))
    continue
  fi

  printf '%s\t%s\n' "$lufs" "$file" >> "$TMP_LIST"
  count_ok=$((count_ok + 1))
done < <(find "$SRC_ROOT" -name "*.mp3" | sort)

if [[ $count_ok -eq 0 ]]; then
  echo "Keine auswertbaren MP3s gefunden unter: $SRC_ROOT" >&2
  exit 1
fi

avg=$(awk -F'\t' '{sum += $1; n++} END {printf "%.2f", sum/n}' "$TMP_LIST")

echo ""
echo "LUFS (integriert) | Abw. vom Schnitt | Datei"
echo "-------------------------------------------------------------"
sort -t $'\t' -k1,1n "$TMP_LIST" | while IFS=$'\t' read -r lufs file; do
  dev=$(awk -v a="$lufs" -v b="$avg" 'BEGIN {printf "%.1f", a-b}')
  flag=""
  awk -v d="$dev" 'BEGIN {exit !(d < -3 || d > 3)}' && flag=" ⚠️"
  printf "%-18s | %-17s | %s%s\n" "${lufs} LUFS" "${dev} LU" "$file" "$flag"
done

echo "-------------------------------------------------------------"
echo "Durchschnitt: ${avg} LUFS über ${count_ok} Datei(en), ${count_failed} fehlgeschlagen."
echo "⚠️  = weicht mehr als 3 LU vom Durchschnitt ab"

if [[ -n "$CSV_OUT" ]]; then
  {
    echo "lufs,deviation_lu,file"
    sort -t $'\t' -k1,1n "$TMP_LIST" | while IFS=$'\t' read -r lufs file; do
      dev=$(awk -v a="$lufs" -v b="$avg" 'BEGIN {printf "%.1f", a-b}')
      printf '%s,%s,"%s"\n' "$lufs" "$dev" "$file"
    done
  } > "$CSV_OUT"
  echo ""
  echo "CSV geschrieben nach: $CSV_OUT"
fi
