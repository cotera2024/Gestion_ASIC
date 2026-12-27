#include <windows.h>

#define LARGO 32768

static void avisar(const wchar_t *mensaje) {
    MessageBoxW(NULL, mensaje, L"Sistema ASIC", MB_OK | MB_ICONERROR);
}

int WINAPI WinMain(HINSTANCE actual, HINSTANCE previa, LPSTR argumentos, int mostrar) {
    (void)actual; (void)previa; (void)argumentos; (void)mostrar;
    static wchar_t base[LARGO], python[LARGO], comando[LARGO], carpeta[LARGO];
    STARTUPINFOW inicio = {0};
    PROCESS_INFORMATION proceso = {0};
    wchar_t *separador;

    GetModuleFileNameW(NULL, base, LARGO);
    separador = wcsrchr(base, L'\\');
    if (separador) *separador = L'\0';

    wsprintfW(python, L"%s\\runtime\\python\\python.exe", base);
    wsprintfW(carpeta, L"%s\\django_app", base);
    wsprintfW(comando, L"\"%s\" \"%s\\core_config\\scripts\\abrir_asic.py\"", python, carpeta);
    SetEnvironmentVariableW(L"PYTHONUTF8", L"1");

    inicio.cb = sizeof(inicio);
    if (!CreateProcessW(python, comando, NULL, NULL, FALSE, CREATE_NO_WINDOW, NULL, carpeta, &inicio, &proceso)) {
        avisar(L"No se pudo abrir el sistema: falta la carpeta runtime. Descomprima de nuevo el paquete completo.");
        return 1;
    }
    CloseHandle(proceso.hThread);
    CloseHandle(proceso.hProcess);
    return 0;
}
