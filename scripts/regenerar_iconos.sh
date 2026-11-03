#!/usr/bin/env bash
# Regenera web/vendor/fonts/MaterialSymbolsOutlined.woff2 con solo los íconos que usa el front (SC-009).
# Añade el nombre nuevo a ICONOS y vuelve a correrlo. Descarga una vez de fonts.googleapis.com; en ejecución el front no pide nada a Google.
set -eu
cd "$(dirname "$0")/.."
ICONOS="account_balance add add_circle analytics arrow_back arrow_downward arrow_upward bar_chart calendar_month check_circle chevron_left chevron_right close compare_arrows crop_free dashboard database delete edit error event_busy expand_more filter_alt find_in_page history info inventory_2 location_city location_off lock login logout map menu_book model_training open_in_full progress_activity query_stats receipt_long refresh remove restore_from_trash save schedule search search_off today touch_app trending_down trending_flat trending_up unfold_less update verified visibility warning"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
LISTA=$(echo $ICONOS | tr ' ' '\n' | sort | paste -sd, -)
URL=$(curl -s -A "$UA" "https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&icon_names=$LISTA&display=block" | grep -o 'https://[^)]*' | head -1)
[ -n "$URL" ] || { echo "No se obtuvo la fuente (¿nombre de ícono inválido?)"; exit 1; }
curl -sL "$URL" -o web/vendor/fonts/MaterialSymbolsOutlined.woff2
ls -l web/vendor/fonts/MaterialSymbolsOutlined.woff2
