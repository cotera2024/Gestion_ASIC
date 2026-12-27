#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winsock2.h>
#include <ws2tcpip.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PUERTO_BALIZA 50505
#define PUERTO_HTTPS_DEFECTO 8443
#define PREFIJO_PONG "ASIC_DISCOVER_PONG|"
#define INTENTOS_MAX 3
#define TIMEOUT_INTENTO_MS 900
#define LOTE_BARRIDO_TCP 60
#define TIMEOUT_LOTE_TCP_MS 380

static int extraer_host_y_puerto(const char *url, char *host_salida, size_t max_salida, int *puerto_salida) {
    if (!url || !host_salida || max_salida < 8) return 0;
    const char *inicio = NULL;
    int puerto_defecto = PUERTO_HTTPS_DEFECTO;

    if (strncmp(url, "https://", 8) == 0) {
        inicio = url + 8;
        puerto_defecto = PUERTO_HTTPS_DEFECTO;
    } else if (strncmp(url, "http://", 7) == 0) {
        inicio = url + 7;
        puerto_defecto = 8000;
    } else {
        return 0;
    }

    size_t i = 0;
    while (inicio[i] && inicio[i] != ':' && inicio[i] != '/' && inicio[i] != '?' && i < (max_salida - 1)) {
        host_salida[i] = inicio[i];
        i++;
    }
    host_salida[i] = '\0';

    if (puerto_salida) {
        *puerto_salida = puerto_defecto;
        if (inicio[i] == ':') {
            int p = atoi(inicio + i + 1);
            if (p > 0 && p <= 65535) {
                *puerto_salida = p;
            }
        }
    }
    return (i > 0);
}

static int es_red_privada_o_local(const char *host) {
    if (!host || strlen(host) < 3) return 0;
    if (strcmp(host, "127.0.0.1") == 0 || strcmp(host, "localhost") == 0) return 1;

    int a = 0, b = 0, c = 0, d = 0;
    char extra = 0;
    if (sscanf(host, "%d.%d.%d.%d%c", &a, &b, &c, &d, &extra) == 4) {
        if (a >= 0 && a <= 255 && b >= 0 && b <= 255 && c >= 0 && c <= 255 && d >= 0 && d <= 255) {
            if (a == 127) return 1;
            if (a == 10) return 1;
            if (a == 192 && b == 168) return 1;
            if (a == 172 && (b >= 16 && b <= 31)) return 1;
        }
        return 0;
    }

    size_t len = strlen(host);
    if (len > 6 && strcmp(host + len - 6, ".local") == 0) {
        return 1;
    }
    return 0;
}

static int coincide_con_emisor(const char *host, struct in_addr emisor_addr) {
    char ip_emisor[64] = {0};
    const char *ntoa_res = inet_ntoa(emisor_addr);
    if (!ntoa_res) return 0;
    strncpy(ip_emisor, ntoa_res, sizeof(ip_emisor) - 1);

    if (strcmp(host, ip_emisor) == 0) return 1;
    if (strcmp(host, "127.0.0.1") == 0 || strcmp(host, "localhost") == 0) return 1;
    if (strcmp(ip_emisor, "127.0.0.1") == 0) return 1;

    int a1, b1, c1, d1, a2, b2, c2, d2;
    if (sscanf(host, "%d.%d.%d.%d", &a1, &b1, &c1, &d1) == 4 &&
        sscanf(ip_emisor, "%d.%d.%d.%d", &a2, &b2, &c2, &d2) == 4) {
        if (a1 == 192 && a2 == 192 && b1 == b2 && c1 == c2) return 1;
        if (a1 == 10 && a2 == 10 && b1 == b2) return 1;
        if (a1 == 172 && a2 == 172 && b1 == b2) return 1;
        if (a1 == a2 && b1 == b2 && c1 == c2) return 1;
    }
    return 0;
}

static int es_url_segura(const char *url, struct in_addr *emisor_opt) {
    if (!url) return 0;
    if (strncmp(url, "https://", 8) != 0 && strncmp(url, "http://", 7) != 0) {
        return 0;
    }
    size_t len = strlen(url);
    if (len < 10 || len > 256) {
        return 0;
    }
    for (size_t i = 0; i < len; i++) {
        char c = url[i];
        if (c <= 32 || c >= 127) return 0;
        if (c == '"' || c == '\'' || c == '`' || c == '<' || c == '>' ||
            c == ';' || c == '&' || c == '|' || c == '$' || c == '\\') {
            return 0;
        }
    }

    char host[128] = {0};
    if (!extraer_host_y_puerto(url, host, sizeof(host), NULL)) {
        return 0;
    }
    if (!es_red_privada_o_local(host)) {
        return 0;
    }
    if (emisor_opt != NULL && !coincide_con_emisor(host, *emisor_opt)) {
        return 0;
    }
    return 1;
}

static int servidor_responde_tcp(const char *url) {
    char host[128] = {0};
    int puerto = PUERTO_HTTPS_DEFECTO;
    if (!extraer_host_y_puerto(url, host, sizeof(host), &puerto)) return 0;

    unsigned long ip_addr;
    if (strcmp(host, "localhost") == 0) {
        ip_addr = inet_addr("127.0.0.1");
    } else {
        ip_addr = inet_addr(host);
    }
    if (ip_addr == INADDR_NONE) return 0;

    SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == INVALID_SOCKET) return 0;

    u_long modo_no_bloqueante = 1;
    ioctlsocket(s, FIONBIO, &modo_no_bloqueante);

    struct sockaddr_in srv;
    memset(&srv, 0, sizeof(srv));
    srv.sin_family = AF_INET;
    srv.sin_port = htons((u_short)puerto);
    srv.sin_addr.s_addr = ip_addr;

    connect(s, (struct sockaddr *)&srv, sizeof(srv));

    fd_set fds;
    FD_ZERO(&fds);
    FD_SET(s, &fds);

    struct timeval tv;
    tv.tv_sec = 1;
    tv.tv_usec = 0;

    int vivo = 0;
    if (select(0, NULL, &fds, NULL, &tv) > 0) {
        int err = 0;
        int len = sizeof(err);
        if (getsockopt(s, SOL_SOCKET, SO_ERROR, (char *)&err, &len) == 0 && err == 0) {
            vivo = 1;
        }
    }
    closesocket(s);
    return vivo;
}

static int barrer_subred_24_tcp(unsigned long prefijo_red_host_order, int mi_octeto, char *url_salida, size_t max_salida) {
    int orden[254];
    int total = 0;
    for (int oct = 2; oct <= 254; oct++) {
        if (oct != mi_octeto) orden[total++] = oct;
    }
    if (mi_octeto != 1) {
        orden[total++] = 1;
    }

    for (int inicio = 0; inicio < total; inicio += LOTE_BARRIDO_TCP) {
        int fin = inicio + LOTE_BARRIDO_TCP;
        if (fin > total) fin = total;
        int n = fin - inicio;

        SOCKET socks[LOTE_BARRIDO_TCP];
        int octetos[LOTE_BARRIDO_TCP];
        int activos[LOTE_BARRIDO_TCP];
        int pendientes = 0;

        for (int j = 0; j < n; j++) {
            socks[j] = INVALID_SOCKET;
            octetos[j] = orden[inicio + j];
            activos[j] = 0;

            SOCKET s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
            if (s == INVALID_SOCKET) continue;

            u_long no_bloq = 1;
            ioctlsocket(s, FIONBIO, &no_bloq);

            struct sockaddr_in srv;
            memset(&srv, 0, sizeof(srv));
            srv.sin_family = AF_INET;
            srv.sin_port = htons(PUERTO_HTTPS_DEFECTO);
            srv.sin_addr.s_addr = htonl(prefijo_red_host_order | (unsigned long)octetos[j]);

            int r = connect(s, (struct sockaddr *)&srv, sizeof(srv));
            if (r == 0) {
                unsigned long ip_encontrada = htonl(prefijo_red_host_order | (unsigned long)octetos[j]);
                struct in_addr in_ok;
                in_ok.s_addr = ip_encontrada;
                snprintf(url_salida, max_salida, "https://%s:%d", inet_ntoa(in_ok), PUERTO_HTTPS_DEFECTO);
                closesocket(s);
                for (int k = 0; k < j; k++) {
                    if (socks[k] != INVALID_SOCKET) closesocket(socks[k]);
                }
                return 1;
            }
            if (WSAGetLastError() == WSAEWOULDBLOCK) {
                socks[j] = s;
                activos[j] = 1;
                pendientes++;
            } else {
                closesocket(s);
            }
        }

        DWORD limite = GetTickCount() + TIMEOUT_LOTE_TCP_MS;
        int encontrado = 0;

        while (pendientes > 0 && !encontrado) {
            DWORD ahora = GetTickCount();
            if ((int)(limite - ahora) <= 0) break;
            DWORD restante_ms = limite - ahora;

            fd_set wfds, efds;
            FD_ZERO(&wfds);
            FD_ZERO(&efds);
            for (int j = 0; j < n; j++) {
                if (activos[j]) {
                    FD_SET(socks[j], &wfds);
                    FD_SET(socks[j], &efds);
                }
            }

            struct timeval tv;
            tv.tv_sec = (long)(restante_ms / 1000);
            tv.tv_usec = (long)((restante_ms % 1000) * 1000);

            int listos = select(0, NULL, &wfds, &efds, &tv);
            if (listos <= 0) break;

            for (int j = 0; j < n; j++) {
                if (!activos[j]) continue;
                if (FD_ISSET(socks[j], &wfds)) {
                    int err = 0;
                    int len = sizeof(err);
                    if (getsockopt(socks[j], SOL_SOCKET, SO_ERROR, (char *)&err, &len) == 0 && err == 0) {
                        struct in_addr in_ok;
                        in_ok.s_addr = htonl(prefijo_red_host_order | (unsigned long)octetos[j]);
                        snprintf(url_salida, max_salida, "https://%s:%d", inet_ntoa(in_ok), PUERTO_HTTPS_DEFECTO);
                        encontrado = 1;
                        break;
                    }
                    closesocket(socks[j]);
                    socks[j] = INVALID_SOCKET;
                    activos[j] = 0;
                    pendientes--;
                } else if (FD_ISSET(socks[j], &efds)) {
                    closesocket(socks[j]);
                    socks[j] = INVALID_SOCKET;
                    activos[j] = 0;
                    pendientes--;
                }
            }
        }

        for (int j = 0; j < n; j++) {
            if (socks[j] != INVALID_SOCKET) closesocket(socks[j]);
        }

        if (encontrado) return 1;
    }

    return 0;
}

static int buscar_servidor_por_barrido_tcp(char *url_salida, size_t max_salida) {
    if (servidor_responde_tcp("https://127.0.0.1:8443")) {
        snprintf(url_salida, max_salida, "https://127.0.0.1:%d", PUERTO_HTTPS_DEFECTO);
        return 1;
    }

    SOCKET s_info = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (s_info == INVALID_SOCKET) return 0;

    INTERFACE_INFO interfaces[32];
    DWORD bytes_retornados = 0;
    unsigned long prefijos_vistos[32];
    int num_vistos = 0;
    int encontrado = 0;

    if (WSAIoctl(s_info, SIO_GET_INTERFACE_LIST, NULL, 0, interfaces, sizeof(interfaces), &bytes_retornados, NULL, NULL) == 0) {
        int num_interfaces = (int)(bytes_retornados / sizeof(INTERFACE_INFO));
        for (int i = 0; i < num_interfaces && !encontrado; i++) {
            u_long flags = interfaces[i].iiFlags;
            if (!(flags & IFF_UP) || (flags & IFF_LOOPBACK)) continue;

            struct in_addr ip_in = interfaces[i].iiAddress.AddressIn.sin_addr;
            const char *ip_txt = inet_ntoa(ip_in);
            if (!ip_txt || !es_red_privada_o_local(ip_txt)) continue;

            unsigned long ip_h = ntohl(ip_in.s_addr);
            unsigned long prefijo = ip_h & 0xFFFFFF00UL;
            int mi_octeto = (int)(ip_h & 0xFFUL);

            int repetido = 0;
            for (int k = 0; k < num_vistos; k++) {
                if (prefijos_vistos[k] == prefijo) {
                    repetido = 1;
                    break;
                }
            }
            if (repetido || num_vistos >= 32) continue;
            prefijos_vistos[num_vistos++] = prefijo;

            if (barrer_subred_24_tcp(prefijo, mi_octeto, url_salida, max_salida)) {
                if (es_url_segura(url_salida, NULL)) {
                    encontrado = 1;
                } else {
                    url_salida[0] = '\0';
                }
            }
        }
    }

    closesocket(s_info);
    return encontrado;
}

static void obtener_ruta_cache(wchar_t *ruta_salida, size_t max_caracteres) {
    (void)max_caracteres;
    wchar_t appdata[MAX_PATH];
    if (GetEnvironmentVariableW(L"APPDATA", appdata, MAX_PATH) > 0) {
        wsprintfW(ruta_salida, L"%s\\SistemaASIC", appdata);
        CreateDirectoryW(ruta_salida, NULL);
        wsprintfW(ruta_salida, L"%s\\SistemaASIC\\ultimo_servidor.txt", appdata);
    } else {
        ruta_salida[0] = L'\0';
    }
}

static void guardar_cache_servidor(const char *url) {
    wchar_t ruta[MAX_PATH];
    obtener_ruta_cache(ruta, MAX_PATH);
    if (ruta[0] == L'\0') return;
    FILE *f = _wfopen(ruta, L"w");
    if (f) {
        fputs(url, f);
        fclose(f);
    }
}

static int leer_cache_servidor(char *buffer_salida, size_t max_buffer) {
    wchar_t ruta[MAX_PATH];
    obtener_ruta_cache(ruta, MAX_PATH);
    if (ruta[0] == L'\0') return 0;
    FILE *f = _wfopen(ruta, L"r");
    if (!f) return 0;
    if (fgets(buffer_salida, (int)max_buffer, f)) {
        size_t l = strlen(buffer_salida);
        while (l > 0 && ((unsigned char)buffer_salida[l - 1] <= 32)) {
            buffer_salida[--l] = '\0';
        }
        fclose(f);
        return (l > 0);
    }
    fclose(f);
    return 0;
}

static void enviar_pings_descubrimiento(SOCKET sock, const char *mensaje_ping, int largo_ping, const char *host_cache) {
    struct sockaddr_in destino;
    memset(&destino, 0, sizeof(destino));
    destino.sin_family = AF_INET;
    destino.sin_port = htons(PUERTO_BALIZA);

    INTERFACE_INFO interfaces[32];
    DWORD bytes_retornados = 0;
    if (WSAIoctl(sock, SIO_GET_INTERFACE_LIST, NULL, 0, interfaces, sizeof(interfaces), &bytes_retornados, NULL, NULL) == 0) {
        int num_interfaces = (int)(bytes_retornados / sizeof(INTERFACE_INFO));
        for (int i = 0; i < num_interfaces; i++) {
            u_long flags = interfaces[i].iiFlags;
            if (!(flags & IFF_UP) || (flags & IFF_LOOPBACK)) continue;

            u_long ip = interfaces[i].iiAddress.AddressIn.sin_addr.s_addr;
            u_long mask = interfaces[i].iiNetmask.AddressIn.sin_addr.s_addr;
            if (ip != 0 && mask != 0) {
                destino.sin_addr.s_addr = (ip & mask) | (~mask);
                sendto(sock, mensaje_ping, largo_ping, 0, (struct sockaddr *)&destino, sizeof(destino));
            }
        }
    }

    destino.sin_addr.s_addr = htonl(INADDR_BROADCAST);
    sendto(sock, mensaje_ping, largo_ping, 0, (struct sockaddr *)&destino, sizeof(destino));

    destino.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    sendto(sock, mensaje_ping, largo_ping, 0, (struct sockaddr *)&destino, sizeof(destino));

    if (host_cache && host_cache[0] != '\0') {
        unsigned long ip_cache = inet_addr(host_cache);
        if (ip_cache != INADDR_NONE && ip_cache != htonl(INADDR_BROADCAST)) {
            destino.sin_addr.s_addr = ip_cache;
            sendto(sock, mensaje_ping, largo_ping, 0, (struct sockaddr *)&destino, sizeof(destino));
        }
    }
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hInstance;
    (void)hPrevInstance;
    (void)lpCmdLine;
    (void)nCmdShow;

    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        MessageBoxW(
            NULL,
            L"Error al inicializar la pila de red de Windows (Winsock2).",
            L"Sistema ASIC - Error de red",
            MB_ICONERROR | MB_OK
        );
        return 1;
    }

    SOCKET sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (sock == INVALID_SOCKET) {
        WSACleanup();
        MessageBoxW(
            NULL,
            L"No se pudo crear el socket de conexión de red.",
            L"Sistema ASIC - Error",
            MB_ICONERROR | MB_OK
        );
        return 1;
    }

    BOOL broadcast = TRUE;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, (const char *)&broadcast, sizeof(broadcast));

    DWORD timeout = TIMEOUT_INTENTO_MS;
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, (const char *)&timeout, sizeof(timeout));

    char url_cache[512] = {0};
    char host_cache[128] = {0};
    if (leer_cache_servidor(url_cache, sizeof(url_cache)) && es_url_segura(url_cache, NULL)) {
        extraer_host_y_puerto(url_cache, host_cache, sizeof(host_cache), NULL);
    } else {
        url_cache[0] = '\0';
    }

    const char *mensaje_ping = "ASIC_DISCOVER_PING";
    int largo_ping = (int)strlen(mensaje_ping);

    char buffer[1024];
    char url_encontrada[512] = {0};
    int exito = 0;

    for (int i = 0; i < INTENTOS_MAX; i++) {
        enviar_pings_descubrimiento(sock, mensaje_ping, largo_ping, host_cache);

        while (1) {
            struct sockaddr_in emisor;
            int tam_emisor = sizeof(emisor);
            int recibidos = recvfrom(sock, buffer, sizeof(buffer) - 1, 0, (struct sockaddr *)&emisor, &tam_emisor);

            if (recibidos <= 0) {
                break;
            }

            buffer[recibidos] = '\0';
            if (strncmp(buffer, PREFIJO_PONG, strlen(PREFIJO_PONG)) == 0) {
                char *inicio_url = buffer + strlen(PREFIJO_PONG);
                char *fin_url = strchr(inicio_url, '|');
                if (fin_url) {
                    *fin_url = '\0';
                }
                size_t l = strlen(inicio_url);
                while (l > 0 && ((unsigned char)inicio_url[l - 1] <= 32)) {
                    inicio_url[--l] = '\0';
                }

                if (es_url_segura(inicio_url, &emisor.sin_addr)) {
                    strncpy(url_encontrada, inicio_url, sizeof(url_encontrada) - 1);
                    url_encontrada[sizeof(url_encontrada) - 1] = '\0';
                    exito = 1;
                    guardar_cache_servidor(url_encontrada);
                    break;
                }
            }
        }

        if (exito) {
            break;
        }
        Sleep(100);
    }

    closesocket(sock);

    if (exito && strlen(url_encontrada) > 0) {
        WSACleanup();
        wchar_t url_w[1024];
        MultiByteToWideChar(CP_UTF8, 0, url_encontrada, -1, url_w, 1024);
        ShellExecuteW(NULL, L"open", url_w, NULL, NULL, SW_SHOWNORMAL);
        return 0;
    }

    if (url_cache[0] != '\0' && servidor_responde_tcp(url_cache)) {
        WSACleanup();
        wchar_t url_w[1024];
        MultiByteToWideChar(CP_UTF8, 0, url_cache, -1, url_w, 1024);
        ShellExecuteW(NULL, L"open", url_w, NULL, NULL, SW_SHOWNORMAL);
        return 0;
    }

    if (buscar_servidor_por_barrido_tcp(url_encontrada, sizeof(url_encontrada)) && strlen(url_encontrada) > 0) {
        guardar_cache_servidor(url_encontrada);
        WSACleanup();
        wchar_t url_w[1024];
        MultiByteToWideChar(CP_UTF8, 0, url_encontrada, -1, url_w, 1024);
        ShellExecuteW(NULL, L"open", url_w, NULL, NULL, SW_SHOWNORMAL);
        return 0;
    }

    WSACleanup();

    MessageBoxW(
        NULL,
        L"No se pudo encontrar el servidor del Sistema ASIC en la red local.\n\n"
        L"Por favor verifique que:\n"
        L"1. Este equipo esté conectado a la misma red Wi-Fi o cableada que el servidor ASIC.\n"
        L"2. El servidor ASIC esté encendido con el «Modo centralizado (WiFi con HTTPS)» activado en el panel.\n"
        L"3. Si tiene firewall activado, permita la comunicación en la red local.",
        L"Sistema ASIC - Servidor no encontrado",
        MB_ICONWARNING | MB_OK
    );

    return 1;
}
