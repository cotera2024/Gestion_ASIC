#!/bin/bash

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DJANGO_DIR="$BASE_DIR/django_app"
HELPER="$DJANGO_DIR/core_config/scripts/leer_config.py"
LOG_DIR="$DJANGO_DIR/core_config/data/logs"

error_exit() {
    echo ""
    echo "=========================================="
    echo "            ERROR CRÍTICO                 "
    echo "=========================================="
    echo "$1"
    echo ""
    echo "Presione Enter para salir..."
    read -r
    exit 1
}

if [ -x "$BASE_DIR/runtime/python/bin/python3" ]; then
    PYTHON_BIN="$BASE_DIR/runtime/python/bin/python3"
elif [ -x "$BASE_DIR/.venv/bin/python" ]; then
    PYTHON_BIN="$BASE_DIR/.venv/bin/python"
elif [ -x "$BASE_DIR/venv/bin/python" ]; then
    PYTHON_BIN="$BASE_DIR/venv/bin/python"
elif [ -x "$HOME/.pyenv/versions/CDI/bin/python" ]; then
    PYTHON_BIN="$HOME/.pyenv/versions/CDI/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="$(command -v python3)"
else
    error_exit "No se encontró Python. Falta la carpeta runtime/python en esta copia del sistema."
fi

cd "$DJANGO_DIR" || error_exit "No se pudo acceder a $DJANGO_DIR"
DETALLE_DEP="$("$PYTHON_BIN" "$HELPER" dependencias 2>&1)" || error_exit "Python no tiene las librerías del sistema. $DETALLE_DEP"

"$PYTHON_BIN" core_config/scripts/diagnostics.py >/dev/null 2>&1 || echo "ADVERTENCIA: El diagnóstico de hardware falló, se usarán valores estándar."

if ! "$PYTHON_BIN" "$HELPER" listo; then
    "$PYTHON_BIN" core_config/scripts/config_gui.py
    if [ $? -ne 0 ]; then
        error_exit "La instalación no terminó. Corrija el problema mostrado y abra el sistema de nuevo: el asistente volverá a aparecer."
    fi
    if ! "$PYTHON_BIN" "$HELPER" listo; then
        echo "El asistente se cerró sin completar la instalación. Abra el sistema de nuevo para continuar."
        exit 0
    fi
fi

mkdir -p "$LOG_DIR"
setsid nohup "$PYTHON_BIN" core_config/scripts/panel.py > "$LOG_DIR/panel.log" 2>&1 < /dev/null &
PID_PANEL=$!
sleep 2
if ! kill -0 "$PID_PANEL" 2>/dev/null && [ -s "$LOG_DIR/panel.log" ]; then
    tail -8 "$LOG_DIR/panel.log"
    error_exit "No se pudo abrir el panel de control."
fi
echo "Panel de ASIC abierto en la barra del sistema."
