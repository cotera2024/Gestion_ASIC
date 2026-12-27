#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    char base[PATH_MAX], python[PATH_MAX + 64], script[PATH_MAX + 64], carpeta[PATH_MAX + 64];
    ssize_t largo = readlink("/proc/self/exe", base, sizeof(base) - 1);
    if (largo <= 0) return 1;
    base[largo] = '\0';
    char *separador = strrchr(base, '/');
    if (separador) *separador = '\0';

    snprintf(python, sizeof(python), "%s/runtime/python/bin/python3", base);
    snprintf(carpeta, sizeof(carpeta), "%s/django_app", base);
    snprintf(script, sizeof(script), "%s/core_config/scripts/abrir_asic.py", carpeta);
    setenv("PYTHONUTF8", "1", 1);
    if (chdir(carpeta) != 0) {
        fprintf(stderr, "Falta la carpeta django_app. Descomprima de nuevo el paquete completo.\n");
        return 1;
    }
    char *argumentos[] = {python, script, NULL};
    execv(python, argumentos);
    fprintf(stderr, "Falta la carpeta runtime. Descomprima de nuevo el paquete completo.\n");
    return 1;
}
