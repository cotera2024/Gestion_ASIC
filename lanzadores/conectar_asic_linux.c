#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <unistd.h>

#define PUERTO_BALIZA 50505
#define PUERTO_HTTPS_DEFECTO 8443
#define PREFIJO_PONG "ASIC_DISCOVER_PONG|"
#define INTENTOS_MAX 3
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
    char ip_emisor[INET_ADDRSTRLEN] = {0};
    if (!inet_ntop(AF_INET, &emisor_addr, ip_emisor, sizeof(ip_emisor))) {
        return 0;
    }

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

    struct in_addr addr;
    if (strcmp(host, "localhost") == 0) {
        inet_pton(AF_INET, "127.0.0.1", &addr);
    } else if (inet_pton(AF_INET, host, &addr) != 1) {
        return 0;
    }

    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) return 0;

    int flags = fcntl(s, F_GETFL, 0);
    fcntl(s, F_SETFL, flags | O_NONBLOCK);

    struct sockaddr_in srv;
    memset(&srv, 0, sizeof(srv));
    srv.sin_family = AF_INET;
    srv.sin_port = htons((uint16_t)puerto);
    srv.sin_addr = addr;

    int r = connect(s, (struct sockaddr *)&srv, sizeof(srv));
    int vivo = 0;
    if (r == 0) {
        vivo = 1;
    } else if (errno == EINPROGRESS) {
        fd_set fds;
        FD_ZERO(&fds);
        FD_SET(s, &fds);

        struct timeval tv;
        tv.tv_sec = 1;
        tv.tv_usec = 0;

        if (select(s + 1, NULL, &fds, NULL, &tv) > 0) {
            int so_error = 0;
            socklen_t len = sizeof(so_error);
            if (getsockopt(s, SOL_SOCKET, SO_ERROR, &so_error, &len) == 0 && so_error == 0) {
                vivo = 1;
            }
        }
    }
    close(s);
    return vivo;
}

static long long ahora_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (long long)tv.tv_sec * 1000LL + (tv.tv_usec / 1000LL);
}

static int barrer_subred_24_tcp(uint32_t prefijo_red_host_order, int mi_octeto, char *url_salida, size_t max_salida) {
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

        int socks[LOTE_BARRIDO_TCP];
        int octetos[LOTE_BARRIDO_TCP];
        int activos[LOTE_BARRIDO_TCP];
        int pendientes = 0;

        for (int j = 0; j < n; j++) {
            socks[j] = -1;
            octetos[j] = orden[inicio + j];
            activos[j] = 0;

            int s = socket(AF_INET, SOCK_STREAM, 0);
            if (s < 0) continue;

            int flags = fcntl(s, F_GETFL, 0);
            fcntl(s, F_SETFL, flags | O_NONBLOCK);

            struct sockaddr_in srv;
            memset(&srv, 0, sizeof(srv));
            srv.sin_family = AF_INET;
            srv.sin_port = htons(PUERTO_HTTPS_DEFECTO);
            srv.sin_addr.s_addr = htonl(prefijo_red_host_order | (uint32_t)octetos[j]);

            int r = connect(s, (struct sockaddr *)&srv, sizeof(srv));
            if (r == 0) {
                char ip_txt[INET_ADDRSTRLEN] = {0};
                inet_ntop(AF_INET, &srv.sin_addr, ip_txt, sizeof(ip_txt));
                snprintf(url_salida, max_salida, "https://%s:%d", ip_txt, PUERTO_HTTPS_DEFECTO);
                close(s);
                for (int k = 0; k < j; k++) {
                    if (socks[k] >= 0) close(socks[k]);
                }
                return 1;
            }
            if (errno == EINPROGRESS) {
                socks[j] = s;
                activos[j] = 1;
                pendientes++;
            } else {
                close(s);
            }
        }

        long long limite = ahora_ms() + TIMEOUT_LOTE_TCP_MS;
        int encontrado = 0;

        while (pendientes > 0 && !encontrado) {
            long long restante = limite - ahora_ms();
            if (restante <= 0) break;

            fd_set wfds;
            FD_ZERO(&wfds);
            int max_fd = -1;
            for (int j = 0; j < n; j++) {
                if (activos[j]) {
                    FD_SET(socks[j], &wfds);
                    if (socks[j] > max_fd) max_fd = socks[j];
                }
            }
            if (max_fd < 0) break;

            struct timeval tv;
            tv.tv_sec = (time_t)(restante / 1000LL);
            tv.tv_usec = (suseconds_t)((restante % 1000LL) * 1000LL);

            int listos = select(max_fd + 1, NULL, &wfds, NULL, &tv);
            if (listos <= 0) break;

            for (int j = 0; j < n; j++) {
                if (!activos[j] || !FD_ISSET(socks[j], &wfds)) continue;
                int so_error = 0;
                socklen_t len = sizeof(so_error);
                if (getsockopt(socks[j], SOL_SOCKET, SO_ERROR, &so_error, &len) == 0 && so_error == 0) {
                    struct in_addr in_ok;
                    in_ok.s_addr = htonl(prefijo_red_host_order | (uint32_t)octetos[j]);
                    char ip_txt[INET_ADDRSTRLEN] = {0};
                    if (inet_ntop(AF_INET, &in_ok, ip_txt, sizeof(ip_txt))) {
                        snprintf(url_salida, max_salida, "https://%s:%d", ip_txt, PUERTO_HTTPS_DEFECTO);
                        encontrado = 1;
                        break;
                    }
                }
                close(socks[j]);
                socks[j] = -1;
                activos[j] = 0;
                pendientes--;
            }
        }

        for (int j = 0; j < n; j++) {
            if (socks[j] >= 0) close(socks[j]);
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

    struct ifaddrs *ifaddr = NULL;
    if (getifaddrs(&ifaddr) != 0 || ifaddr == NULL) return 0;

    uint32_t prefijos_vistos[32];
    int num_vistos = 0;
    int encontrado = 0;

    for (struct ifaddrs *ifa = ifaddr; ifa != NULL && !encontrado; ifa = ifa->ifa_next) {
        if (!ifa->ifa_addr || ifa->ifa_addr->sa_family != AF_INET) continue;
        if (!(ifa->ifa_flags & IFF_UP) || (ifa->ifa_flags & IFF_LOOPBACK)) continue;

        struct in_addr ip_in = ((struct sockaddr_in *)ifa->ifa_addr)->sin_addr;
        char ip_txt[INET_ADDRSTRLEN] = {0};
        if (!inet_ntop(AF_INET, &ip_in, ip_txt, sizeof(ip_txt))) continue;
        if (!es_red_privada_o_local(ip_txt)) continue;

        uint32_t ip_h = ntohl(ip_in.s_addr);
        uint32_t prefijo = ip_h & 0xFFFFFF00U;
        int mi_octeto = (int)(ip_h & 0xFFU);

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

    freeifaddrs(ifaddr);
    return encontrado;
}

static void obtener_ruta_cache(char *ruta, size_t max_ruta) {
    const char *home = getenv("HOME");
    if (!home) {
        ruta[0] = '\0';
        return;
    }
    char dir[512];
    snprintf(dir, sizeof(dir), "%s/.config/sistema-asic", home);
    mkdir(dir, 0700);
    snprintf(ruta, max_ruta, "%s/ultimo_servidor.txt", dir);
}

static void guardar_cache_servidor(const char *url) {
    char ruta[512];
    obtener_ruta_cache(ruta, sizeof(ruta));
    if (ruta[0] == '\0') return;
    FILE *f = fopen(ruta, "w");
    if (f) {
        fputs(url, f);
        fclose(f);
    }
}

static int leer_cache_servidor(char *buffer, size_t max_buf) {
    char ruta[512];
    obtener_ruta_cache(ruta, sizeof(ruta));
    if (ruta[0] == '\0') return 0;
    FILE *f = fopen(ruta, "r");
    if (!f) return 0;
    if (fgets(buffer, (int)max_buf, f)) {
        size_t l = strlen(buffer);
        while (l > 0 && ((unsigned char)buffer[l - 1] <= 32)) {
            buffer[--l] = '\0';
        }
        fclose(f);
        return (l > 0);
    }
    fclose(f);
    return 0;
}

static void mostrar_aviso(const char *mensaje) {
    pid_t pid = fork();
    if (pid == 0) {
        setsid();
        execlp("zenity", "zenity", "--warning", "--title=Sistema ASIC", "--text", mensaje, (char *)NULL);
        execlp("kdialog", "kdialog", "--msgbox", mensaje, "--title", "Sistema ASIC", (char *)NULL);
        execlp("notify-send", "notify-send", "Sistema ASIC", mensaje, (char *)NULL);
        _exit(1);
    }
    fprintf(stderr, "%s\n", mensaje);
}

static void abrir_navegador(const char *url) {
    pid_t pid = fork();
    if (pid == 0) {
        setsid();
        int devnull = open("/dev/null", O_RDWR);
        if (devnull >= 0) {
            dup2(devnull, STDOUT_FILENO);
            dup2(devnull, STDERR_FILENO);
            close(devnull);
        }
        execlp("xdg-open", "xdg-open", url, (char *)NULL);
        _exit(1);
    }
}

static void enviar_pings_descubrimiento(int sock, const char *ping, int largo_ping, const char *host_cache) {
    struct sockaddr_in dest;
    memset(&dest, 0, sizeof(dest));
    dest.sin_family = AF_INET;
    dest.sin_port = htons(PUERTO_BALIZA);

    struct ifaddrs *ifaddr = NULL;
    if (getifaddrs(&ifaddr) == 0 && ifaddr != NULL) {
        for (struct ifaddrs *ifa = ifaddr; ifa != NULL; ifa = ifa->ifa_next) {
            if (!ifa->ifa_addr || ifa->ifa_addr->sa_family != AF_INET) continue;
            if (!(ifa->ifa_flags & IFF_UP) || (ifa->ifa_flags & IFF_LOOPBACK)) continue;

            uint32_t bcast = 0;
            if ((ifa->ifa_flags & IFF_BROADCAST) && ifa->ifa_broadaddr && ifa->ifa_broadaddr->sa_family == AF_INET) {
                bcast = ((struct sockaddr_in *)ifa->ifa_broadaddr)->sin_addr.s_addr;
            } else if (ifa->ifa_netmask && ifa->ifa_netmask->sa_family == AF_INET) {
                uint32_t ip = ((struct sockaddr_in *)ifa->ifa_addr)->sin_addr.s_addr;
                uint32_t mask = ((struct sockaddr_in *)ifa->ifa_netmask)->sin_addr.s_addr;
                if (ip != 0 && mask != 0) {
                    bcast = (ip & mask) | (~mask);
                }
            }
            if (bcast != 0) {
                dest.sin_addr.s_addr = bcast;
                sendto(sock, ping, largo_ping, 0, (struct sockaddr *)&dest, sizeof(dest));
            }
        }
        freeifaddrs(ifaddr);
    }

    dest.sin_addr.s_addr = htonl(INADDR_BROADCAST);
    sendto(sock, ping, largo_ping, 0, (struct sockaddr *)&dest, sizeof(dest));

    dest.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    sendto(sock, ping, largo_ping, 0, (struct sockaddr *)&dest, sizeof(dest));

    if (host_cache && host_cache[0] != '\0') {
        struct in_addr addr_cache;
        if (inet_pton(AF_INET, host_cache, &addr_cache) == 1 && addr_cache.s_addr != htonl(INADDR_BROADCAST)) {
            dest.sin_addr = addr_cache;
            sendto(sock, ping, largo_ping, 0, (struct sockaddr *)&dest, sizeof(dest));
        }
    }
}

int main(void) {
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    if (sock < 0) {
        mostrar_aviso("No se pudo crear el socket de red.");
        return 1;
    }

    int broadcast = 1;
    setsockopt(sock, SOL_SOCKET, SO_BROADCAST, &broadcast, sizeof(broadcast));

    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 900000;
    setsockopt(sock, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    char url_cache[512] = {0};
    char host_cache[128] = {0};
    if (leer_cache_servidor(url_cache, sizeof(url_cache)) && es_url_segura(url_cache, NULL)) {
        extraer_host_y_puerto(url_cache, host_cache, sizeof(host_cache), NULL);
    } else {
        url_cache[0] = '\0';
    }

    const char *ping = "ASIC_DISCOVER_PING";
    int largo_ping = (int)strlen(ping);

    char buffer[1024];
    char url_encontrada[512] = {0};
    int exito = 0;

    for (int i = 0; i < INTENTOS_MAX; i++) {
        enviar_pings_descubrimiento(sock, ping, largo_ping, host_cache);

        while (1) {
            struct sockaddr_in sender;
            socklen_t sender_len = sizeof(sender);
            ssize_t recibidos = recvfrom(sock, buffer, sizeof(buffer) - 1, 0, (struct sockaddr *)&sender, &sender_len);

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

                if (es_url_segura(inicio_url, &sender.sin_addr)) {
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
        usleep(100000);
    }

    close(sock);

    if (exito && strlen(url_encontrada) > 0) {
        abrir_navegador(url_encontrada);
        return 0;
    }

    if (url_cache[0] != '\0' && servidor_responde_tcp(url_cache)) {
        abrir_navegador(url_cache);
        return 0;
    }

    if (buscar_servidor_por_barrido_tcp(url_encontrada, sizeof(url_encontrada)) && strlen(url_encontrada) > 0) {
        guardar_cache_servidor(url_encontrada);
        abrir_navegador(url_encontrada);
        return 0;
    }

    mostrar_aviso(
        "No se pudo encontrar el servidor del Sistema ASIC en la red local.\n\n"
        "Verifique que este equipo esté conectado a la misma red Wi-Fi que el servidor ASIC "
        "y que el servidor esté encendido con el Modo Centralizado activo."
    );
    return 1;
}
