#!/bin/sh
# Przygotowanie danych do spell_lm.py:
#  1) pl_full.txt - lista frekwencyjna polskich slow (hermitdave/FrequencyWords, OpenSubtitles 2018)
#  2) dict/       - slownik Hunspell dla polskiego (wooorm/dictionaries) + biblioteka spylls
# Uruchom w katalogu ze spell_lm.py:  sh setup_dict.sh
set -e

# --- korpus frekwencyjny ---
if [ ! -s pl_full.txt ]; then
  echo "Pobieram pl_full.txt..."
  curl -fL -o pl_full.txt \
    https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/pl/pl_full.txt
else
  echo "pl_full.txt juz jest - pomijam"
fi

# --- slownik Hunspell ---
pip install spylls torch numpy
mkdir -p dict
for f in index.aff index.dic license; do
  curl -fL -o dict/$f \
    https://raw.githubusercontent.com/wooorm/dictionaries/main/dictionaries/pl/$f
done

echo "Gotowe. Uruchom: python spell_lm.py --lam 1.0"