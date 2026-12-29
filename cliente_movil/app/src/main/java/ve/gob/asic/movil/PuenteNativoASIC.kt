package ve.gob.asic.movil

import android.content.Context
import android.util.Base64
import android.util.Log
import android.webkit.JavascriptInterface
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap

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
    private val alImprimir: () -> Unit,
    private val alVibrar: (Long) -> Unit,
    private val alHabilitarRecarga: (Boolean) -> Unit,
    private val alMantenerPantalla: (Boolean) -> Unit,
    private val alCompletarDescarga: (DescargaSegura.Resultado) -> Unit,
    private val alFallarDescarga: () -> Unit
) {
    private val streamsActivos = ConcurrentHashMap<String, DescargaSegura.EscritorStream>()

    companion object {
        private const val TAG = "PuenteNativoASIC"
        private const val MAX_STREAMS_SIMULTANEOS = 4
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
        if (streamsActivos.size >= MAX_STREAMS_SIMULTANEOS) {
            Log.w(TAG, "Límite de descargas simultáneas alcanzado")
            alFallarDescarga()
            return ""
        }
        return try {
            val escritor = DescargaSegura.abrirEscritorStream(appContext, nombre, mime)
            val id = UUID.randomUUID().toString()
            streamsActivos[id] = escritor
            id
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo abrir archivo para streaming: ${e.message}")
            alFallarDescarga()
            ""
        }
    }

    @JavascriptInterface
    fun escribirBloqueBase64(idStream: String, bloqueBase64: String): Boolean {
        val escritor = streamsActivos[idStream] ?: return false
        if (bloqueBase64.isEmpty()) return true
        return try {
            val limpio = bloqueBase64.substringAfter("base64,", bloqueBase64)
            val bytes = Base64.decode(limpio, Base64.DEFAULT)
            escritor.escribir(bytes)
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
        val escritor = streamsActivos.remove(idStream) ?: return
        try {
            val resultado = escritor.finalizar()
            alCompletarDescarga(resultado)
        } catch (e: Exception) {
            Log.w(TAG, "Error finalizando descarga en disco: ${e.message}")
            escritor.cancelar()
            alFallarDescarga()
        }
    }

    @JavascriptInterface
    fun cancelarDescargaStream(idStream: String) {
        streamsActivos.remove(idStream)?.cancelar()
    }

    fun cerrarStreamsPendientes() {
        val ids = streamsActivos.keys.toList()
        for (id in ids) {
            streamsActivos.remove(id)?.cancelar()
        }
    }
}
