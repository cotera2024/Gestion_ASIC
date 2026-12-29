package ve.gob.asic.movil

import android.content.Context
import android.util.Base64
import android.util.Log
import android.webkit.JavascriptInterface
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.ExecutorService
import java.util.concurrent.RejectedExecutionException

/**
 * Puente nativo expuesto al WebView como `window.ASICNativo`.
 *
 * Antes las descargas de URLs `blob:` pasaban el archivo entero en un solo String Base64.
 * Eso inflaba el tamaño un 33 % y mantenía tres copias en RAM a la vez (heap del WebView,
 * String en Kotlin y ByteArray decodificado), causando OutOfMemoryError en teléfonos con
 * poca memoria como el Tecno Spark 10.
 *
 * Ahora las descargas `https://` bajan por streaming directo desde `DescargaSegura.descargar`
 * reutilizando las cookies de sesión del WebView, y las `blob:` se escriben a disco en bloques
 * pequeños de 256 KB mediante este puente, manteniendo el consumo de RAM casi plano sin
 * importar el tamaño del archivo.
 */
class PuenteNativoASIC(
    private val appContext: Context,
    private val hiloRed: ExecutorService,
    private val alImprimir: () -> Unit,
    private val alVibrar: (Long) -> Unit,
    private val alHabilitarRecarga: (Boolean) -> Unit,
    private val alMantenerPantalla: (Boolean) -> Unit,
    private val alCompletarDescarga: (DescargaSegura.Resultado) -> Unit,
    private val alFallarDescarga: () -> Unit
) {
    private data class StreamActivo(
        val escritor: DescargaSegura.EscritorStream,
        @Volatile var ultimaActividadMs: Long
    )

    private val streamsActivos = ConcurrentHashMap<String, StreamActivo>()

    companion object {
        private const val TAG = "PuenteNativoASIC"
        private const val MAX_STREAMS_SIMULTANEOS = 4
        // Si el usuario recarga o abandona la vista a mitad de un blob, el JS muere sin avisar.
        // Además de limpiar en onPageStarted, este TTL purga cualquier stream huérfano.
        private const val TTL_INACTIVIDAD_MS = 90_000L
    }

    @JavascriptInterface
    fun imprimir() {
        alImprimir()
    }

    @JavascriptInterface
    fun vibrar(duracionMs: Long) {
        alVibrar(duracionMs.coerceIn(15L, 800L))
    }

    @JavascriptInterface
    fun habilitarRecarga(habilitada: Boolean) {
        alHabilitarRecarga(habilitada)
    }

    @JavascriptInterface
    fun mantenerPantalla(activa: Boolean) {
        alMantenerPantalla(activa)
    }

    @JavascriptInterface
    fun iniciarDescargaStream(nombre: String, mime: String): String {
        purgarStreamsInactivos()
        if (streamsActivos.size >= MAX_STREAMS_SIMULTANEOS) {
            Log.w(TAG, "Límite de descargas simultáneas alcanzado")
            alFallarDescarga()
            return ""
        }
        return try {
            val escritor = DescargaSegura.abrirEscritorStream(appContext, nombre, mime)
            val id = UUID.randomUUID().toString()
            streamsActivos[id] = StreamActivo(escritor, System.currentTimeMillis())
            id
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo abrir archivo para streaming: ${e.message}")
            alFallarDescarga()
            ""
        }
    }

    @JavascriptInterface
    fun escribirBloqueBase64(idStream: String, bloqueBase64: String): Boolean {
        val activo = streamsActivos[idStream] ?: return false
        activo.ultimaActividadMs = System.currentTimeMillis()
        if (bloqueBase64.isEmpty()) return true
        return try {
            val limpio = bloqueBase64.substringAfter("base64,", bloqueBase64)
            val bytes = Base64.decode(limpio, Base64.DEFAULT)
            activo.escritor.escribir(bytes)
            true
        } catch (e: Exception) {
            Log.w(TAG, "Error escribiendo bloque de descarga: ${e.message}")
            cancelarDescargaStream(idStream)
            alFallarDescarga()
            false
        }
    }

    @JavascriptInterface
    fun finalizarDescargaStream(idStream: String) {
        val activo = streamsActivos.remove(idStream) ?: return
        // Se ejecuta en hiloRed porque en Android 7-9 registrarEnMediaScanner() puede esperar
        // hasta 5 s y bloquearía el único hilo JavaBridge del WebView.
        try {
            hiloRed.execute {
                try {
                    val resultado = activo.escritor.finalizar()
                    alCompletarDescarga(resultado)
                } catch (e: Exception) {
                    Log.w(TAG, "Error finalizando descarga en disco: ${e.message}")
                    activo.escritor.cancelar()
                    alFallarDescarga()
                }
            }
        } catch (_: RejectedExecutionException) {
            // Si onDestroy() ya detuvo hiloRed justo al terminar el blob:, cancelamos
            // el escritor para no dejar un registro pendiente (IS_PENDING = 1) en MediaStore.
            activo.escritor.cancelar()
        }
    }

    @JavascriptInterface
    fun cancelarDescargaStream(idStream: String) {
        streamsActivos.remove(idStream)?.escritor?.cancelar()
    }

    @JavascriptInterface
    fun notificarFalloDescarga() {
        alFallarDescarga()
    }

    fun cerrarStreamsPendientes() {
        val ids = streamsActivos.keys.toList()
        for (id in ids) {
            streamsActivos.remove(id)?.escritor?.cancelar()
        }
    }

    private fun purgarStreamsInactivos() {
        val ahora = System.currentTimeMillis()
        for ((id, activo) in streamsActivos.entries.toList()) {
            if (ahora - activo.ultimaActividadMs > TTL_INACTIVIDAD_MS) {
                streamsActivos.remove(id)?.escritor?.cancelar()
            }
        }
    }
}
