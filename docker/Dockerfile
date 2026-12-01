# Official Excalidraw image + one patch: allow loading libraries from localhost
# (default allowlist is excalidraw.com and the excalidraw-libraries GitHub repo).
# Lets open_diagram.py use ?addLibrary=http://localhost:5051/... to preinstall our AWS lib.
FROM excalidraw/excalidraw:latest
RUN set -e; \
    files=$(grep -l '"raw.githubusercontent.com/excalidraw/excalidraw-libraries"]' /usr/share/nginx/html/assets/*.js); \
    [ -n "$files" ] || { echo "allowlist pattern not found - Excalidraw bundle changed"; exit 1; }; \
    for f in $files; do \
      sed -i 's#"raw.githubusercontent.com/excalidraw/excalidraw-libraries"\]#"raw.githubusercontent.com/excalidraw/excalidraw-libraries","localhost","127.0.0.1"]#' "$f"; \
    done; \
    grep -q '"localhost","127.0.0.1"]' $files
