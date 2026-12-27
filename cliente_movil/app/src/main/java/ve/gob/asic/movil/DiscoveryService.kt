package ve.gob.asic.movil

import android.annotation.SuppressLint
import android.content.Context
import android.net.wifi.WifiManager
import android.os.Handler
import android.os.Looper
import android.util.Log
import org.json.JSONObject
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.SocketTimeoutException
import java.net.URL
import java.security.SecureRandom
import java.security.cert.X509Certificate
import java.util.Collections
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import javax.net.ssl.HostnameVerifier
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

data class DatosPlantel(
    val nombre: String = "Sistema ASIC",
    val rif: String = "",
    val estado: String = "",
    val municipio: String = "",
    val parroquia: String = "",
    val direccion: String = ""
) {
    fun ubicacionResumen(): String =
        listOf(
            parroquia.trim().takeIf { it.isNotEmpty() }?.let { "Parr. $it" },
            municipio.trim().takeIf { it.isNotEmpty() }?.let { "Mun. $it" },
            estado.trim().takeIf { it.isNotEmpty() }?.let { "Edo. $it" }
        ).filterNotNull().joinToString(", ")

    fun toJson(): JSONObject = JSONObject().apply {
        put("nombre_plantel", nombre)
        put("rif", rif)
        put("estado", estado)
        put("municipio", municipio)
        put("parroquia", parroquia)
        put("direccion", direccion)
    }

    companion object {
        fun fromJson(json: JSONObject, nombreDefecto: String = "Sistema ASIC"): DatosPlantel {
            val nombre = json.optString("nombre_plantel", "").trim().ifEmpty {
                json.optString("plantel", "").trim().ifEmpty { nombreDefecto }
            }
            return DatosPlantel(
                nombre = nombre,
                rif = json.optString("rif", "").trim(),
                estado = json.optString("estado", "").trim(),
                municipio = json.optString("municipio", "").trim(),
                parroquia = json.optString("parroquia", "").trim(),
                direccion = json.optString("direccion", "").trim()
            )
        }
    }
}

object DiscoveryService {

    private const val TAG = "DiscoveryService"
    private const val PUERTO_UDP = 50505
    private const val PUERTO_HTTPS_DEFECTO = 8443
    private const val MENSAJE_PING = "ASIC_DISCOVER_PING"
    private const val VENTANA_SEGUNDO_SERVIDOR_MS = 350L
    private const val RUTA_IDENTIDAD = "/app/identidad/"
    private const val HILOS_BARRIDO_TCP = 64
    private const val TIMEOUT_BARRIDO_TCP_MS = 500

    data class ServerInfo(
        val url: String,
        val institution: String,
        val plantel: DatosPlantel = DatosPlantel(nombre = institution)
    )

    @Volatile
    private var socketActivo: DatagramSocket? = null

    @Volatile
    private var busquedaActualId: Long = 0L

    fun discoverServer(
        context: Context,
        timeoutMs: Long = 2200,
        permitirBarridoTcp: Boolean = true,
        onProgress: ((String) -> Unit)? = null,
        onFound: (ServerInfo) -> Unit,
        onNotFound: () -> Unit,
        onMultipleFound: ((List<ServerInfo>) -> Unit)? = null
    ) {
        val mainHandler = Handler(Looper.getMainLooper())
        val miBusquedaId = System.nanoTime()
        busquedaActualId = miBusquedaId

        try {
            socketActivo?.close()
        } catch (ignored: Exception) {}

        Thread {

            val encontradosUdp = descubrirPorUdp(context, timeoutMs, miBusquedaId)
            if (busquedaActualId != miBusquedaId) return@Thread

            if (encontradosUdp.isNotEmpty()) {
                entregarResultado(mainHandler, encontradosUdp, onFound, onMultipleFound)
                return@Thread
            }

            if (permitirBarridoTcp) {
                mainHandler.post {
                    onProgress?.invoke("Verificando red local (búsqueda directa)…")
                }

                val conocidos = descubrirEnIpsConocidasTcp(context)
                if (busquedaActualId != miBusquedaId) return@Thread
                if (conocidos.isNotEmpty()) {
                    entregarResultado(mainHandler, conocidos, onFound, onMultipleFound)
                    return@Thread
                }

                val escaneados = descubrirPorBarridoSubredTcp(context, miBusquedaId)
                if (busquedaActualId != miBusquedaId) return@Thread
                if (escaneados.isNotEmpty()) {
                    entregarResultado(mainHandler, escaneados, onFound, onMultipleFound)
                    return@Thread
                }
            }

            if (busquedaActualId == miBusquedaId) {
                mainHandler.post { onNotFound() }
            }
        }.start()
    }

    private fun entregarResultado(
        mainHandler: Handler,
        lista: List<ServerInfo>,
        onFound: (ServerInfo) -> Unit,
        onMultipleFound: ((List<ServerInfo>) -> Unit)?
    ) {
        mainHandler.post {
            if (lista.size > 1 && onMultipleFound != null) {
                onMultipleFound(lista)
            } else {
                onFound(lista.first())
            }
        }
    }

    private fun descubrirPorUdp(
        context: Context,
        timeoutMs: Long,
        miBusquedaId: Long
    ): List<ServerInfo> {
        var multicastLock: WifiManager.MulticastLock? = null
        var socket: DatagramSocket? = null
        val encontrados = LinkedHashMap<String, ServerInfo>()

        try {
            RedLocalWifi.asegurarAmarreWifi(context)

            val wifiManager = context.applicationContext.getSystemService(Context.WIFI_SERVICE) as? WifiManager
            if (wifiManager != null) {
                multicastLock = wifiManager.createMulticastLock("ASIC_DISCOVERY_LOCK").apply {
                    setReferenceCounted(true)
                    acquire()
                }
                try { Thread.sleep(40) } catch (ignored: Exception) {}
            }

            socket = DatagramSocket().apply {
                broadcast = true
                soTimeout = timeoutMs.toInt().coerceAtLeast(400)
            }
            RedLocalWifi.vincularDatagramaWifi(context, socket)
            socketActivo = socket

            val payload = MENSAJE_PING.toByteArray(Charsets.UTF_8)
            val broadcastTargets = getBroadcastAddresses(context)

            var tiempoLimite = System.currentTimeMillis() + timeoutMs
            var proximoEnvio = 0L
            val intervaloRafagaMs = 650L
            val buffer = ByteArray(4096)

            while (System.currentTimeMillis() < tiempoLimite && busquedaActualId == miBusquedaId) {
                val ahora = System.currentTimeMillis()
                if (ahora >= proximoEnvio && encontrados.isEmpty()) {
                    for (target in broadcastTargets) {
                        try {
                            val packet = DatagramPacket(payload, payload.size, target, PUERTO_UDP)
                            socket.send(packet)
                        } catch (e: Exception) {
                            Log.w(TAG, "Error enviando UDP a $target: ${e.message}")
                        }
                    }
                    proximoEnvio = ahora + intervaloRafagaMs
                }

                val restanteTotal = (tiempoLimite - System.currentTimeMillis()).toInt()
                if (restanteTotal <= 0) break
                val esperaLectura = if (encontrados.isEmpty()) {
                    restanteTotal.coerceAtMost(intervaloRafagaMs.toInt()).coerceAtLeast(150)
                } else {
                    restanteTotal.coerceAtLeast(150)
                }
                socket.soTimeout = esperaLectura

                try {
                    val responsePacket = DatagramPacket(buffer, buffer.size)
                    socket.receive(responsePacket)
                    val responseText = String(responsePacket.data, 0, responsePacket.length, Charsets.UTF_8).trim()
                    val senderIp = responsePacket.address?.hostAddress ?: ""
                    Log.i(TAG, "Respuesta UDP recibida de $senderIp")

                    val serverInfo = parseResponse(responseText, senderIp)
                    if (serverInfo != null && !encontrados.containsKey(serverInfo.url)) {
                        encontrados[serverInfo.url] = serverInfo
                        if (encontrados.size == 1) {
                            val ventanaCorta = System.currentTimeMillis() + VENTANA_SEGUNDO_SERVIDOR_MS
                            if (ventanaCorta < tiempoLimite) {
                                tiempoLimite = ventanaCorta
                            }
                        }
                    }
                } catch (_: SocketTimeoutException) {
                    if (encontrados.isNotEmpty()) break
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Descubrimiento UDP sin respuesta: ${e.message}")
        } finally {
            if (socketActivo === socket) {
                socketActivo = null
            }
            try { socket?.close() } catch (ignored: Exception) {}
            try {
                if (multicastLock?.isHeld == true) {
                    multicastLock.release()
                }
            } catch (ignored: Exception) {}
        }

        return encontrados.values.toList()
    }

    private fun descubrirEnIpsConocidasTcp(context: Context): List<ServerInfo> {
        val candidatas = LinkedHashSet<Pair<String, Int>>()
        try {
            val prefs = context.getSharedPreferences("asic_movil_prefs", Context.MODE_PRIVATE)
            val lastUrl = prefs.getString("last_server_url", null)
            if (!lastUrl.isNullOrBlank()) {
                val uri = android.net.Uri.parse(lastUrl)
                val host = uri.host ?: ""
                val puerto = if (uri.port > 0) uri.port else PUERTO_HTTPS_DEFECTO
                if (esIpPrivadaValida(host)) {
                    candidatas.add(Pair(host, puerto))
                }
            }
        } catch (ignored: Exception) {}

        try {
            for (centro in ConfianzaServidor.obtenerLlavero(context).values) {
                val host = centro.ultimoHost.trim()
                if (esIpPrivadaValida(host)) {
                    candidatas.add(Pair(host, PUERTO_HTTPS_DEFECTO))
                }
            }
        } catch (ignored: Exception) {}

        val resultado = mutableListOf<ServerInfo>()
        for ((host, puerto) in candidatas) {
            if (puertoTcpAbierto(context, host, puerto, 850)) {
                val verificado = sondarIdentidadAsic(context, host, puerto, 3000)
                if (verificado != null) {
                    resultado.add(verificado)
                    break
                }
            }
        }
        return resultado
    }

    private fun descubrirPorBarridoSubredTcp(context: Context, miBusquedaId: Long): List<ServerInfo> {
        val infoWifi = RedLocalWifi.obtenerIpv4YPrefijoWifi(context) ?: return emptyList()
        val miIp = infoWifi.first
        val prefijo = infoWifi.second
        val partes = miIp.split(".")
        if (partes.size != 4) return emptyList()
        val o1 = partes[0].toIntOrNull() ?: return emptyList()
        val o2 = partes[1].toIntOrNull() ?: return emptyList()
        val o3 = partes[2].toIntOrNull() ?: return emptyList()
        val miOcteto = partes[3].toIntOrNull() ?: -1

        val subredesAExplorar = LinkedHashSet<String>()
        subredesAExplorar.add("$o1.$o2.$o3")

        if (prefijo in 16..23) {
            val ipInt = (o1 shl 24) or (o2 shl 16) or (o3 shl 8) or miOcteto
            val mascara = (-1) shl (32 - prefijo)
            val baseInt = ipInt and mascara
            val baseO3 = (baseInt ushr 8) and 0xFF
            if (baseO3 != o3) {
                subredesAExplorar.add("$o1.$o2.$baseO3")
            }
            if (baseO3 == o3 && prefijo <= 23 && o3 < 255) {
                subredesAExplorar.add("$o1.$o2.${o3 + 1}")
            }
        }

        for (prefijoSubred in subredesAExplorar) {
            if (busquedaActualId != miBusquedaId) return emptyList()
            val saltarOcteto = if (prefijoSubred == "$o1.$o2.$o3") miOcteto else -1
            val encontrados = barrerBloque24Tcp(context, prefijoSubred, saltarOcteto, miBusquedaId)
            if (encontrados.isNotEmpty()) {
                return encontrados
            }
        }
        return emptyList()
    }

    private fun barrerBloque24Tcp(
        context: Context,
        prefijoSubred: String,
        saltarOcteto: Int,
        miBusquedaId: Long
    ): List<ServerInfo> {
        Log.i(TAG, "Iniciando barrido TCP :$PUERTO_HTTPS_DEFECTO en subred $prefijoSubred.0/24")

        val encontrados = Collections.synchronizedList(mutableListOf<ServerInfo>())
        val pool = Executors.newFixedThreadPool(HILOS_BARRIDO_TCP)

        try {
            val tareas = mutableListOf<Callable<Unit>>()
            for (i in 1..254) {
                if (i == saltarOcteto) continue
                val ipCandidata = "$prefijoSubred.$i"
                tareas.add(Callable {
                    if (busquedaActualId != miBusquedaId) return@Callable
                    if (puertoTcpAbierto(context, ipCandidata, PUERTO_HTTPS_DEFECTO, TIMEOUT_BARRIDO_TCP_MS)) {
                        Log.i(TAG, "Puerto $PUERTO_HTTPS_DEFECTO abierto en $ipCandidata; verificando identidad ASIC…")
                        val info = sondarIdentidadAsic(context, ipCandidata, PUERTO_HTTPS_DEFECTO, 3500)
                        if (info != null) {
                            encontrados.add(info)
                        }
                    }
                })
            }
            pool.invokeAll(tareas, 6000L, TimeUnit.MILLISECONDS)
        } catch (e: Exception) {
            Log.w(TAG, "Barrido TCP finalizado: ${e.message}")
        } finally {
            pool.shutdownNow()
        }

        val unicos = LinkedHashMap<String, ServerInfo>()
        for (item in encontrados) {
            unicos[item.url] = item
        }
        return unicos.values.toList()
    }

    fun verificarDireccionManual(context: Context, entrada: String): ServerInfo? {
        val limpia = entrada.trim()
        if (limpia.isEmpty()) return null

        val urlNormalizada = when {
            limpia.startsWith("https://", ignoreCase = true) -> limpia
            limpia.startsWith("http://", ignoreCase = true) -> "https://" + limpia.substring(7)
            else -> "https://$limpia"
        }

        val uri = android.net.Uri.parse(urlNormalizada)
        val host = uri.host?.trim() ?: return null
        if (!esIpPrivadaValida(host)) return null
        val puerto = if (uri.port > 0) uri.port else PUERTO_HTTPS_DEFECTO

        RedLocalWifi.asegurarAmarreWifi(context)
        if (!puertoTcpAbierto(context, host, puerto, 2500)) {
            return null
        }

        return sondarIdentidadAsic(context, host, puerto, 4500)
            ?: ServerInfo(
                url = "https://$host:$puerto",
                institution = "Sistema ASIC",
                plantel = DatosPlantel(nombre = "Sistema ASIC")
            )
    }

    private fun puertoTcpAbierto(context: Context, host: String, puerto: Int, timeoutMs: Int): Boolean {
        return try {
            RedLocalWifi.crearSocketTcpWifi(context).use { s ->
                s.connect(InetSocketAddress(host, puerto), timeoutMs)
                true
            }
        } catch (_: Exception) {
            false
        }
    }

    @SuppressLint("CustomX509TrustManager", "TrustAllX509TrustManager", "BadHostnameVerifier")
    private fun sondarIdentidadAsic(context: Context, host: String, puerto: Int, timeoutMs: Int): ServerInfo? {
        val tmSonda = object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<out X509Certificate>?, authType: String?) {}
            override fun checkServerTrusted(chain: Array<out X509Certificate>?, authType: String?) {}
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
        }
        var conexion: HttpsURLConnection? = null
        return try {
            val ctx = SSLContext.getInstance("TLS").apply {
                init(null, arrayOf(tmSonda), SecureRandom())
            }
            val urlIdentidad = URL("https", host, puerto, RUTA_IDENTIDAD)
            conexion = (RedLocalWifi.abrirConexionWifi(context, urlIdentidad) as HttpsURLConnection).apply {
                sslSocketFactory = ctx.socketFactory
                hostnameVerifier = HostnameVerifier { h, _ -> h == host }
                connectTimeout = timeoutMs
                readTimeout = timeoutMs
                instanceFollowRedirects = false
                useCaches = false
            }
            if (conexion.responseCode != 200) return null
            val cuerpo = conexion.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val json = JSONObject(cuerpo)
            val sistema = json.optString("sistema", "").trim()
            if (!sistema.equals("ASIC", ignoreCase = true) && !json.has("nombre_plantel")) {
                return null
            }
            val plantel = DatosPlantel.fromJson(json, "Sistema ASIC")
            ServerInfo("https://$host:$puerto", plantel.nombre, plantel)
        } catch (e: Exception) {
            Log.d(TAG, "Sonda identidad $host:$puerto descartada: ${e.message}")
            null
        } finally {
            conexion?.disconnect()
        }
    }

    internal fun parseResponse(raw: String, senderIp: String): ServerInfo? {
        try {
            var url = ""
            var nombrePlantel = "Sistema ASIC"
            var datosPlantel: DatosPlantel? = null

            if (raw.startsWith("{")) {
                val json = JSONObject(raw)
                url = json.optString("url", "").trim()
                nombrePlantel = json.optString("nombre_plantel", json.optString("plantel", "Sistema ASIC")).trim()
                datosPlantel = DatosPlantel.fromJson(json, nombrePlantel)
            } else if (raw.contains("ASIC_DISCOVER_PONG") || raw.contains("|")) {
                val partes = raw.split("|", limit = 4)
                if (partes.size >= 2) {
                    url = partes[1].trim()
                    nombrePlantel = if (partes.size > 2 && partes[2].isNotBlank()) partes[2].trim() else "Sistema ASIC"
                    if (partes.size > 3 && partes[3].trim().startsWith("{")) {
                        try {
                            val jsonExtra = JSONObject(partes[3].trim())
                            datosPlantel = DatosPlantel.fromJson(jsonExtra, nombrePlantel)
                            if (datosPlantel.nombre.isNotBlank()) {
                                nombrePlantel = datosPlantel.nombre
                            }
                        } catch (ignored: Exception) {}
                    }
                }
            }

            if (url.isNotEmpty()) {
                val uri = android.net.Uri.parse(url)
                val host = uri.host ?: ""

                if (uri.scheme == "https" && esIpPrivadaValida(host)) {
                    val ipRemitenteEsLocal = senderIp.isEmpty() || senderIp == "127.0.0.1" || senderIp == "10.0.2.2"
                    val coincideHost = host == senderIp || ipRemitenteEsLocal || estanEnMismaSubred(host, senderIp)
                    if (!coincideHost) {
                        Log.w(TAG, "Rechazado paquete UDP: el host anunciado ($host) no coincide con el emisor ($senderIp)")
                        return null
                    }
                    val plantelFinal = datosPlantel ?: DatosPlantel(nombre = nombrePlantel)
                    return ServerInfo(url, plantelFinal.nombre, plantelFinal)
                } else {
                    Log.w(TAG, "Rechazada URL con host o esquema no válido: $url")
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "Error parseando respuesta: ${e.message}")
        }
        return null
    }

    fun esIpPrivadaValida(host: String): Boolean {
        if (host.isEmpty()) return false
        if (host == "localhost" || host == "127.0.0.1") return true

        val regexIpv4 = Regex("""^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$""")
        val match = regexIpv4.matchEntire(host) ?: return false
        val (p1, p2, p3, p4) = match.destructured
        val o1 = p1.toIntOrNull() ?: return false
        val o2 = p2.toIntOrNull() ?: return false
        val o3 = p3.toIntOrNull() ?: return false
        val o4 = p4.toIntOrNull() ?: return false
        if (o1 !in 0..255 || o2 !in 0..255 || o3 !in 0..255 || o4 !in 0..255) return false

        if (o1 == 10) return true
        if (o1 == 192 && o2 == 168) return true
        if (o1 == 172 && o2 in 16..31) return true
        if (o1 == 127) return true

        return false
    }

    fun estanEnMismaSubred(ip1: String, ip2: String): Boolean {
        if (!esIpPrivadaValida(ip1) || !esIpPrivadaValida(ip2)) return false
        val p1 = ip1.split(".")
        val p2 = ip2.split(".")
        if (p1.size == 4 && p2.size == 4) {
            val a1 = p1[0].toIntOrNull() ?: return false
            val a2 = p2[0].toIntOrNull() ?: return false
            val b1 = p1[1].toIntOrNull() ?: return false
            val b2 = p2[1].toIntOrNull() ?: return false
            val c1 = p1[2].toIntOrNull() ?: return false
            val c2 = p2[2].toIntOrNull() ?: return false

            if (a1 == 192 && a2 == 192 && b1 == b2 && c1 == c2) return true
            if (a1 == 10 && a2 == 10 && b1 == b2) return true
            if (a1 == 172 && a2 == 172 && b1 == b2) return true
            if (a1 == a2 && b1 == b2 && c1 == c2) return true
        }
        return false
    }

    fun servidorRespondeTcp(url: String, timeoutMs: Int = 1200, context: Context? = null): Boolean {
        return try {
            val uri = android.net.Uri.parse(url)
            val host = uri.host ?: return false
            if (!esIpPrivadaValida(host)) return false
            val puerto = if (uri.port > 0) uri.port else PUERTO_HTTPS_DEFECTO
            val socket = if (context != null) RedLocalWifi.crearSocketTcpWifi(context) else java.net.Socket()
            socket.use { s ->
                s.connect(InetSocketAddress(host, puerto), timeoutMs)
                true
            }
        } catch (_: Exception) {
            false
        }
    }

    private fun getBroadcastAddresses(context: Context? = null): List<InetAddress> {
        val broadcastList = mutableListOf<InetAddress>()

        if (context != null) {
            RedLocalWifi.obtenerBroadcastWifi(context)?.let { bcast ->
                if (!broadcastList.contains(bcast)) {
                    broadcastList.add(bcast)
                }
            }
        }

        try {
            val interfaces = NetworkInterface.getNetworkInterfaces()
            while (interfaces != null && interfaces.hasMoreElements()) {
                val networkInterface = interfaces.nextElement()
                if (networkInterface.isLoopback || !networkInterface.isUp) continue

                for (interfaceAddress in networkInterface.interfaceAddresses) {
                    val broadcast = interfaceAddress.broadcast
                    if (broadcast != null && !broadcastList.contains(broadcast)) {
                        broadcastList.add(broadcast)
                    }
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Error obteniendo interfaces de red: ${e.message}")
        }

        try {
            val globalBcast = InetAddress.getByName("255.255.255.255")
            if (!broadcastList.contains(globalBcast)) {
                broadcastList.add(globalBcast)
            }
        } catch (ignored: Exception) {}

        if (context != null) {
            val hostsConocidos = LinkedHashSet<String>()
            try {
                val prefs = context.getSharedPreferences("asic_movil_prefs", Context.MODE_PRIVATE)
                val lastUrl = prefs.getString("last_server_url", null)
                if (!lastUrl.isNullOrEmpty()) {
                    val lastHost = android.net.Uri.parse(lastUrl).host ?: ""
                    if (esIpPrivadaValida(lastHost)) hostsConocidos.add(lastHost)
                }
            } catch (ignored: Exception) {}

            try {
                for (centro in ConfianzaServidor.obtenerLlavero(context).values) {
                    if (esIpPrivadaValida(centro.ultimoHost)) {
                        hostsConocidos.add(centro.ultimoHost)
                    }
                }
            } catch (ignored: Exception) {}

            for (h in hostsConocidos) {
                try {
                    val addr = InetAddress.getByName(h)
                    if (!broadcastList.contains(addr)) {
                        broadcastList.add(addr)
                    }
                } catch (ignored: Exception) {}
            }
        }

        return broadcastList
    }
}
