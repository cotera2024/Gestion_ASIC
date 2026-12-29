package ve.gob.asic.movil

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.util.Base64
import android.util.Log
import android.webkit.URLUtil
import android.webkit.WebView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.google.android.material.snackbar.Snackbar
import org.json.JSONObject
import java.util.concurrent.ExecutorService

/**
 * Gestiona todas las descargas disparadas desde el WebView.
 *
 * - URLs `https://` del servidor ASIC: streaming directo a disco vía `DescargaSegura.descargar`
 *   reutilizando las cookies de sesión del WebView y el pinning TLS local.
 * - URLs `blob:`: lectura por trozos de 256 KB desde JS hacia `PuenteNativoASIC` para escribir
 *   directo a disco sin cargar el archivo completo en RAM.
 * - URLs `data:`: decodificación por bloques directo a disco.
 */
class GestorDescargasWeb(
    private val activity: AppCompatActivity,
    private val webView: WebView,
    private val hiloRed: ExecutorService,
    private val obtenerHostServidor: () -> String,
    private val alVibrar: (Long) -> Unit,
    private val codigoPermisoAlmacenamiento: Int
) {
    private data class DescargaPendiente(
        val url: String,
        val userAgent: String?,
        val contentDisposition: String?,
        val mimetype: String?
    )

    private var descargaPendiente: DescargaPendiente? = null

    companion object {
        private const val TAG = "GestorDescargasWeb"
        // Múltiplo de 3 bytes (256 KB - 1 byte -> 262143) para que cada trozo Base64 cierre
        // exacto sin relleno intermedio y el uso de RAM se mantenga mínimo.
        private const val TAMANO_BLOQUE_BLOB_BYTES = 262_143
        private const val TAMANO_BLOQUE_DATA_CHARS = 327_680
    }

    fun descargarArchivo(
        url: String,
        userAgent: String?,
        contentDisposition: String?,
        mimetype: String?
    ) {
        val uri = Uri.parse(url)
        val esLocalEnMemoria = uri.scheme == "data" || uri.scheme == "blob"

        if (!esLocalEnMemoria && uri.host != obtenerHostServidor()) {
            try {
                activity.startActivity(Intent(Intent.ACTION_VIEW, uri))
            } catch (_: Exception) {
                Toast.makeText(activity, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
            }
            return
        }

        // En Android 7-9 cualquier escritura a Descargas (incluyendo data: y blob:)
        // necesita WRITE_EXTERNAL_STORAGE antes de abrir el archivo en disco.
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q &&
            ContextCompat.checkSelfPermission(activity, Manifest.permission.WRITE_EXTERNAL_STORAGE)
            != PackageManager.PERMISSION_GRANTED
        ) {
            descargaPendiente = DescargaPendiente(url, userAgent, contentDisposition, mimetype)
            ActivityCompat.requestPermissions(
                activity,
                arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE),
                codigoPermisoAlmacenamiento
            )
            return
        }

        if (uri.scheme == "data") {
            descargarDataUrlPorBloques(url, contentDisposition, mimetype)
            return
        }

        if (uri.scheme == "blob") {
            descargarBlobPorBloques(url, contentDisposition, mimetype)
            return
        }

        Toast.makeText(activity, R.string.descargando, Toast.LENGTH_SHORT).show()
        hiloRed.execute {
            val resultado = try {
                Result.success(
                    DescargaSegura.descargar(
                        activity.applicationContext,
                        url,
                        userAgent,
                        contentDisposition,
                        mimetype
                    )
                )
            } catch (e: Exception) {
                Log.w(TAG, "Descarga fallida: ${e.message}")
                Result.failure(e)
            }
            activity.runOnUiThread {
                if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                resultado
                    .onSuccess {
                        alVibrar(70L)
                        avisarDescargaCompleta(it)
                    }
                    .onFailure { e ->
                        val mensaje = if (e is DescargaSegura.SesionVencida) {
                            R.string.descarga_sesion_vencida
                        } else {
                            R.string.descarga_fallida
                        }
                        Snackbar.make(webView, mensaje, Snackbar.LENGTH_LONG).show()
                    }
            }
        }
    }

    fun alResultadoPermisoAlmacenamiento(grantResults: IntArray) {
        val pendiente = descargaPendiente
        descargaPendiente = null
        if (pendiente != null && grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            descargarArchivo(pendiente.url, pendiente.userAgent, pendiente.contentDisposition, pendiente.mimetype)
        } else if (pendiente != null) {
            Toast.makeText(activity, R.string.descarga_sin_permiso, Toast.LENGTH_LONG).show()
        }
    }

    fun avisarDescargaCompleta(resultado: DescargaSegura.Resultado) {
        Snackbar.make(webView, activity.getString(R.string.descarga_completa, resultado.nombre), Snackbar.LENGTH_LONG)
            .setAction(R.string.abrir) {
                val abrir = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(resultado.uri, resultado.mime)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                try {
                    activity.startActivity(abrir)
                } catch (_: Exception) {
                    Toast.makeText(activity, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
                }
            }
            .show()
    }

    private fun descargarBlobPorBloques(url: String, contentDisposition: String?, mimetype: String?) {
        val mimeBlob = mimetype?.ifEmpty { "application/octet-stream" } ?: "application/octet-stream"
        val nombreBlob = URLUtil.guessFileName(url, contentDisposition, mimeBlob)
        // JSONObject.quote escapa saltos de línea, comillas y caracteres de control para no romper el JS.
        val urlJson = JSONObject.quote(url)
        val nomJson = JSONObject.quote(nombreBlob)
        val mimeJson = JSONObject.quote(mimeBlob)

        Toast.makeText(activity, R.string.descargando, Toast.LENGTH_SHORT).show()

        val js = """
            (function() {
                if (!window.ASICNativo || !window.ASICNativo.iniciarDescargaStream) return;
                fetch($urlJson)
                    .then(function(r) { return r.blob(); })
                    .then(function(blob) {
                        var mimeFinal = blob.type || $mimeJson;
                        var idStream = window.ASICNativo.iniciarDescargaStream($nomJson, mimeFinal);
                        if (!idStream) return;
                        var tamanoBloque = $TAMANO_BLOQUE_BLOB_BYTES;
                        var offset = 0;
                        function leerSiguiente() {
                            if (offset >= blob.size) {
                                window.ASICNativo.finalizarDescargaStream(idStream);
                                return;
                            }
                            var trozo = blob.slice(offset, offset + tamanoBloque);
                            var reader = new FileReader();
                            reader.onloadend = function() {
                                var ok = false;
                                if (reader.result) {
                                    ok = window.ASICNativo.escribirBloqueBase64(idStream, String(reader.result));
                                }
                                if (!ok) {
                                    window.ASICNativo.cancelarDescargaStream(idStream);
                                    return;
                                }
                                offset += tamanoBloque;
                                leerSiguiente();
                            };
                            reader.onerror = function() {
                                window.ASICNativo.cancelarDescargaStream(idStream);
                                window.ASICNativo.notificarFalloDescarga();
                            };
                            reader.readAsDataURL(trozo);
                        }
                        leerSiguiente();
                    })
                    .catch(function() {
                        if (window.ASICNativo && window.ASICNativo.notificarFalloDescarga) {
                            window.ASICNativo.notificarFalloDescarga();
                        }
                    });
            })();
        """.trimIndent()
        activity.runOnUiThread { webView.evaluateJavascript(js, null) }
    }

    private fun descargarDataUrlPorBloques(url: String, contentDisposition: String?, mimetype: String?) {
        val mimeData = url.substringAfter("data:", "").substringBefore(";").ifEmpty { mimetype ?: "application/octet-stream" }
        val nombreData = URLUtil.guessFileName(url, contentDisposition, mimeData)
        Toast.makeText(activity, R.string.descargando, Toast.LENGTH_SHORT).show()

        hiloRed.execute {
            val resultado = try {
                val escritor = DescargaSegura.abrirEscritorStream(activity.applicationContext, nombreData, mimeData)
                try {
                    if (url.contains(";base64,")) {
                        // Iteramos directo sobre url sin copiar la cadena completa en RAM;
                        // cada trozo acumula múltiplos de 4 caracteres Base64 válidos.
                        var idx = url.indexOf(";base64,") + 8
                        val largo = url.length
                        val acumulador = StringBuilder(TAMANO_BLOQUE_DATA_CHARS)
                        while (idx < largo) {
                            val ch = url[idx++]
                            if (!ch.isWhitespace()) {
                                acumulador.append(ch)
                                if (acumulador.length == TAMANO_BLOQUE_DATA_CHARS) {
                                    escritor.escribir(Base64.decode(acumulador.toString(), Base64.DEFAULT))
                                    acumulador.setLength(0)
                                }
                            }
                        }
                        if (acumulador.isNotEmpty()) {
                            escritor.escribir(Base64.decode(acumulador.toString(), Base64.DEFAULT))
                        }
                    } else {
                        val bytes = Uri.decode(url.substringAfter(",", "")).toByteArray(Charsets.UTF_8)
                        escritor.escribir(bytes)
                    }
                    Result.success(escritor.finalizar())
                } catch (e: Exception) {
                    escritor.cancelar()
                    throw e
                }
            } catch (e: Exception) {
                Log.w(TAG, "Descarga data: fallida: ${e.message}")
                Result.failure(e)
            }

            activity.runOnUiThread {
                if (activity.isFinishing || activity.isDestroyed) return@runOnUiThread
                resultado
                    .onSuccess {
                        alVibrar(70L)
                        avisarDescargaCompleta(it)
                    }
                    .onFailure {
                        Snackbar.make(webView, R.string.descarga_fallida, Snackbar.LENGTH_LONG).show()
                    }
            }
        }
    }
}
