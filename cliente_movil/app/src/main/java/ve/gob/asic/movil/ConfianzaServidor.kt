package ve.gob.asic.movil

import android.annotation.SuppressLint
import android.content.Context
import android.net.http.SslCertificate
import android.net.http.SslError
import android.os.Build
import android.util.Base64
import android.util.Log
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.IOException
import java.net.InetSocketAddress
import java.net.URL
import java.security.KeyStore
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import javax.net.ssl.HttpsURLConnection
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLHandshakeException
import javax.net.ssl.SSLPeerUnverifiedException
import javax.net.ssl.SSLSocket
import javax.net.ssl.TrustManagerFactory
import javax.net.ssl.X509TrustManager

object ConfianzaServidor {

    private const val TAG = "ConfianzaServidor"
    private const val PREFS = "asic_movil_prefs"
    private const val KEY_RAIZ_LEGADO = "raiz_servidor_der"
    private const val KEY_LLAVERO = "llavero_centros_json"
    private const val KEY_ULTIMA_HUELLA = "ultima_huella_activa"
    private const val RUTA_RAIZ = "/asic-certificado.crt"
    private const val RUTA_IDENTIDAD = "/app/identidad/"
    private const val TIEMPO_ESPERA_MS = 8000
    private const val TAMANO_MAXIMO_RAIZ = 64 * 1024

    enum class Veredicto {

        CONFIABLE,

        CAMBIO_CENTRO_CONOCIDO,

        VINCULADO_NUEVO,

        REQUIERE_CONFIRMACION_CENTRO,

        CERTIFICADO_DISTINTO,

        NO_VERIFICABLE
    }

    data class CentroConfiable(
        val huella: String,
        val raiz: X509Certificate,
        val plantel: DatosPlantel,
        val ultimoHost: String = ""
    ) {
        val codigoCorto: String
            get() = huella.take(8).chunked(4).joinToString("-")
    }

    data class ResultadoVerificacion(
        val veredicto: Veredicto,
        val centro: CentroConfiable? = null
    )

    @Synchronized
    fun obtenerLlavero(context: Context): Map<String, CentroConfiable> {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val resultado = LinkedHashMap<String, CentroConfiable>()

        val legado = prefs.getString(KEY_RAIZ_LEGADO, null)
        if (!legado.isNullOrEmpty() && !prefs.contains(KEY_LLAVERO)) {
            try {
                val cert = leerCertificado(Base64.decode(legado, Base64.NO_WRAP))
                val h = huella(cert)
                val centro = CentroConfiable(h, cert, DatosPlantel())
                resultado[h] = centro
                guardarLlavero(context, resultado, h)
                prefs.edit().remove(KEY_RAIZ_LEGADO).apply()
                return resultado
            } catch (ignored: Exception) {}
        }

        val jsonStr = prefs.getString(KEY_LLAVERO, null) ?: return resultado
        try {
            val arreglo = JSONArray(jsonStr)
            for (i in 0 until arreglo.length()) {
                val item = arreglo.optJSONObject(i) ?: continue
                val derB64 = item.optString("raiz_der", "")
                if (derB64.isEmpty()) continue
                val cert = leerCertificado(Base64.decode(derB64, Base64.NO_WRAP))
                val h = huella(cert)
                val plantel = DatosPlantel.fromJson(item)
                val ultimoHost = item.optString("ultimo_host", "")
                resultado[h] = CentroConfiable(h, cert, plantel, ultimoHost)
            }
        } catch (e: Exception) {
            Log.w(TAG, "Error leyendo llavero de centros: ${e.message}")
        }
        return resultado
    }

    @Synchronized
    private fun guardarLlavero(
        context: Context,
        llavero: Map<String, CentroConfiable>,
        huellaActiva: String? = null
    ) {
        val arreglo = JSONArray()
        for (centro in llavero.values) {
            val obj = centro.plantel.toJson().apply {
                put("huella", centro.huella)
                put("raiz_der", Base64.encodeToString(centro.raiz.encoded, Base64.NO_WRAP))
                put("ultimo_host", centro.ultimoHost)
            }
            arreglo.put(obj)
        }
        val editor = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString(KEY_LLAVERO, arreglo.toString())
        if (!huellaActiva.isNullOrEmpty()) {
            editor.putString(KEY_ULTIMA_HUELLA, huellaActiva)
        }
        editor.apply()
    }

    @Synchronized
    fun autorizarCentro(context: Context, centro: CentroConfiable) {
        val actual = LinkedHashMap(obtenerLlavero(context))
        actual[centro.huella] = centro
        guardarLlavero(context, actual, centro.huella)
    }

    fun raizGuardada(context: Context): X509Certificate? {
        val llavero = obtenerLlavero(context)
        if (llavero.isEmpty()) return null
        val ultima = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(KEY_ULTIMA_HUELLA, null)
        if (ultima != null && llavero.containsKey(ultima)) {
            return llavero[ultima]?.raiz
        }
        return llavero.values.last().raiz
    }

    fun huella(certificado: X509Certificate): String =
        MessageDigest.getInstance("SHA-256").digest(certificado.encoded)
            .joinToString("") { "%02X".format(it) }

    fun codigoCorto(certificado: X509Certificate): String =
        huella(certificado).take(8).chunked(4).joinToString("-")

    fun verificarServidor(
        context: Context,
        host: String,
        puerto: Int,
        hojaWebView: X509Certificate?,
        plantelAnunciado: DatosPlantel? = null
    ): ResultadoVerificacion {
        if (!DiscoveryService.esIpPrivadaValida(host)) {
            return ResultadoVerificacion(Veredicto.NO_VERIFICABLE)
        }

        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val ultimaHuella = prefs.getString(KEY_ULTIMA_HUELLA, null)
        val llavero = LinkedHashMap(obtenerLlavero(context))

        if (llavero.isNotEmpty()) {
            val ordenados = llavero.values.sortedByDescending { it.huella == ultimaHuella }
            for (registrado in ordenados) {
                try {
                    val cadena = cadenaVerificada(context, registrado.raiz, host, puerto)
                    if (hojaWebView != null && !mismaHoja(hojaWebView, cadena, host)) {
                        continue
                    }

                    val plantelActualizado = descargarDatosPlantel(context, host, puerto, registrado.raiz, plantelAnunciado ?: registrado.plantel)
                    val centroActualizado = registrado.copy(plantel = plantelActualizado, ultimoHost = host)
                    llavero[centroActualizado.huella] = centroActualizado
                    guardarLlavero(context, llavero, centroActualizado.huella)

                    val veredicto = if (ultimaHuella == null || ultimaHuella == centroActualizado.huella) {
                        Veredicto.CONFIABLE
                    } else {
                        Veredicto.CAMBIO_CENTRO_CONOCIDO
                    }
                    return ResultadoVerificacion(veredicto, centroActualizado)
                } catch (_: Exception) {

                }
            }
        }

        val nuevaRaiz = descargarRaiz(context, host, puerto) ?: return ResultadoVerificacion(Veredicto.NO_VERIFICABLE)
        if (!esRaizValida(nuevaRaiz)) {
            Log.w(TAG, "El servidor entregó un certificado raíz no válido")
            return ResultadoVerificacion(Veredicto.NO_VERIFICABLE)
        }

        val cadena = try {
            cadenaVerificada(context, nuevaRaiz, host, puerto)
        } catch (e: SSLHandshakeException) {
            Log.w(TAG, "Cadena rechazada para $host: ${e.message}")
            return ResultadoVerificacion(if (llavero.isEmpty()) Veredicto.NO_VERIFICABLE else Veredicto.CERTIFICADO_DISTINTO)
        } catch (e: SSLPeerUnverifiedException) {
            Log.w(TAG, "El certificado no corresponde a $host: ${e.message}")
            return ResultadoVerificacion(if (llavero.isEmpty()) Veredicto.NO_VERIFICABLE else Veredicto.CERTIFICADO_DISTINTO)
        } catch (e: IOException) {
            Log.w(TAG, "Sin respuesta de $host:$puerto: ${e.message}")
            return ResultadoVerificacion(Veredicto.NO_VERIFICABLE)
        }

        if (hojaWebView != null && !mismaHoja(hojaWebView, cadena, host)) {
            Log.w(TAG, "La WebView recibió un certificado distinto al verificado")
            return ResultadoVerificacion(Veredicto.CERTIFICADO_DISTINTO)
        }

        val datosPlantel = descargarDatosPlantel(
            context,
            host,
            puerto,
            nuevaRaiz,
            plantelAnunciado ?: DatosPlantel()
        )
        val nuevaHuella = huella(nuevaRaiz)
        val candidato = CentroConfiable(
            huella = nuevaHuella,
            raiz = nuevaRaiz,
            plantel = datosPlantel,
            ultimoHost = host
        )

        if (llavero.isEmpty()) {
            autorizarCentro(context, candidato)
            Log.i(TAG, "Primer centro ASIC vinculado (${datosPlantel.nombre}). Huella: $nuevaHuella")
            return ResultadoVerificacion(Veredicto.VINCULADO_NUEVO, candidato)
        }

        Log.i(TAG, "Detectado nuevo centro ASIC (${datosPlantel.nombre}, RIF: ${datosPlantel.rif}). Solicitando confirmación.")
        return ResultadoVerificacion(Veredicto.REQUIERE_CONFIRMACION_CENTRO, candidato)
    }

    private fun descargarDatosPlantel(
        context: Context,
        host: String,
        puerto: Int,
        raiz: X509Certificate,
        respaldo: DatosPlantel
    ): DatosPlantel {
        var conexion: HttpsURLConnection? = null
        return try {
            val urlIdentidad = URL("https", host, puerto, RUTA_IDENTIDAD)
            conexion = (RedLocalWifi.abrirConexionWifi(context, urlIdentidad) as HttpsURLConnection).apply {
                sslSocketFactory = contextoFijado(raiz).socketFactory
                hostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
                connectTimeout = TIEMPO_ESPERA_MS
                readTimeout = TIEMPO_ESPERA_MS
                instanceFollowRedirects = false
                useCaches = false
            }
            if (conexion.responseCode != 200) return respaldo
            val texto = conexion.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            val json = JSONObject(texto)
            DatosPlantel.fromJson(json, respaldo.nombre)
        } catch (e: Exception) {
            Log.w(TAG, "Usando datos de plantel de baliza (${e.message})")
            respaldo
        } finally {
            conexion?.disconnect()
        }
    }

    private fun mismaHoja(hoja: X509Certificate, cadena: List<X509Certificate>, host: String): Boolean {
        if (hoja.encoded.contentEquals(cadena.first().encoded)) return true
        val intermedio = cadena.getOrNull(1) ?: return false
        return try {
            hoja.checkValidity()
            hoja.verify(intermedio.publicKey)
            hoja.subjectAlternativeNames?.any { it.getOrNull(1) == host } == true
        } catch (e: Exception) {
            false
        }
    }

    private fun cadenaVerificada(
        context: Context,
        raiz: X509Certificate,
        host: String,
        puerto: Int
    ): List<X509Certificate> {
        val tcpSocket = RedLocalWifi.crearSocketTcpWifi(context)
        try {
            tcpSocket.connect(InetSocketAddress(host, puerto), TIEMPO_ESPERA_MS)
            tcpSocket.soTimeout = TIEMPO_ESPERA_MS
            val sslSocket = contextoFijado(raiz).socketFactory
                .createSocket(tcpSocket, host, puerto, true) as SSLSocket
            sslSocket.use { s ->
                s.soTimeout = TIEMPO_ESPERA_MS
                s.startHandshake()
                val sesion = s.session
                if (!HttpsURLConnection.getDefaultHostnameVerifier().verify(host, sesion)) {
                    throw SSLPeerUnverifiedException("El certificado no incluye la dirección $host")
                }
                return sesion.peerCertificates.map { it as X509Certificate }
            }
        } catch (e: Exception) {
            try { tcpSocket.close() } catch (ignored: Exception) {}
            throw e
        }
    }

    private fun esRaizValida(raiz: X509Certificate): Boolean = try {
        raiz.checkValidity()
        raiz.verify(raiz.publicKey)
        raiz.basicConstraints >= 0
    } catch (e: Exception) {
        false
    }

    @SuppressLint("CustomX509TrustManager", "TrustAllX509TrustManager", "BadHostnameVerifier")
    private fun descargarRaiz(context: Context, host: String, puerto: Int): X509Certificate? {
        val aceptarParaArranque = object : X509TrustManager {
            override fun checkClientTrusted(chain: Array<out X509Certificate>?, authType: String?) {}
            override fun checkServerTrusted(chain: Array<out X509Certificate>?, authType: String?) {}
            override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
        }
        val contexto = SSLContext.getInstance("TLS").apply {
            init(null, arrayOf(aceptarParaArranque), SecureRandom())
        }
        var conexion: HttpsURLConnection? = null
        return try {
            val urlRaiz = URL("https", host, puerto, RUTA_RAIZ)
            conexion = (RedLocalWifi.abrirConexionWifi(context, urlRaiz) as HttpsURLConnection).apply {
                sslSocketFactory = contexto.socketFactory
                hostnameVerifier = javax.net.ssl.HostnameVerifier { h, _ -> h == host }
                connectTimeout = TIEMPO_ESPERA_MS
                readTimeout = TIEMPO_ESPERA_MS
                instanceFollowRedirects = false
                useCaches = false
            }
            if (conexion.responseCode != 200) return null
            val datos = conexion.inputStream.use { entrada ->
                val buffer = java.io.ByteArrayOutputStream()
                val bloque = ByteArray(8192)
                var total = 0
                while (true) {
                    val leidos = entrada.read(bloque)
                    if (leidos < 0) break
                    total += leidos
                    if (total > TAMANO_MAXIMO_RAIZ) return null
                    buffer.write(bloque, 0, leidos)
                }
                buffer.toByteArray()
            }
            leerCertificado(datos)
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo obtener la raíz del servidor: ${e.message}")
            null
        } finally {
            conexion?.disconnect()
        }
    }

    private fun contextoFijado(raiz: X509Certificate): SSLContext {
        val almacen = KeyStore.getInstance(KeyStore.getDefaultType()).apply {
            load(null, null)
            setCertificateEntry("asic_raiz", raiz)
        }
        val fabrica = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()).apply {
            init(almacen)
        }
        return SSLContext.getInstance("TLS").apply { init(null, fabrica.trustManagers, SecureRandom()) }
    }

    fun abrirConexion(context: Context, url: URL): HttpsURLConnection {
        if (!url.protocol.equals("https", ignoreCase = true) || !DiscoveryService.esIpPrivadaValida(url.host)) {
            throw IOException("Solo se permiten descargas desde el servidor local")
        }
        val raiz = raizGuardada(context) ?: throw IOException("El servidor aún no está vinculado")
        return (RedLocalWifi.abrirConexionWifi(context, url) as HttpsURLConnection).apply {
            sslSocketFactory = contextoFijado(raiz).socketFactory
            hostnameVerifier = HttpsURLConnection.getDefaultHostnameVerifier()
        }
    }

    fun hojaDe(error: SslError?): X509Certificate? {
        val certificado = error?.certificate ?: return null
        return try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                certificado.x509Certificate
            } else {
                val der = SslCertificate.saveState(certificado).getByteArray("x509-certificate")
                der?.let { leerCertificado(it) }
            }
        } catch (e: Exception) {
            null
        }
    }

    private fun leerCertificado(datos: ByteArray): X509Certificate =
        CertificateFactory.getInstance("X.509")
            .generateCertificate(ByteArrayInputStream(datos)) as X509Certificate
}
