package ve.gob.asic.movil

import android.content.ContentValues
import android.content.Context
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.webkit.CookieManager
import android.webkit.URLUtil
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

object DescargaSegura {

    private const val CARPETA = "ASIC"
    private const val TIEMPO_CONEXION_MS = 10_000
    private const val TIEMPO_LECTURA_MS = 60_000

    data class Resultado(val nombre: String, val uri: Uri, val mime: String)

    class SesionVencida : IOException("La sesión expiró")

    fun descargar(
        context: Context,
        url: String,
        userAgent: String?,
        contentDisposition: String?,
        mimeSugerido: String?
    ): Resultado {
        val conexion = ConfianzaServidor.abrirConexion(context, URL(url)).apply {
            connectTimeout = TIEMPO_CONEXION_MS
            readTimeout = TIEMPO_LECTURA_MS
            instanceFollowRedirects = false
            useCaches = false
            CookieManager.getInstance().getCookie(url)?.let { setRequestProperty("Cookie", it) }
            if (!userAgent.isNullOrEmpty()) setRequestProperty("User-Agent", userAgent)
        }

        try {
            val codigo = conexion.responseCode
            if (codigo in 300..399 || codigo == HttpURLConnection.HTTP_UNAUTHORIZED || codigo == HttpURLConnection.HTTP_FORBIDDEN) {

                throw SesionVencida()
            }
            if (codigo !in 200..299) throw IOException("El servidor respondió $codigo")

            val disposicion = conexion.getHeaderField("Content-Disposition") ?: contentDisposition
            val mime = conexion.contentType?.substringBefore(';')?.trim()?.ifEmpty { null }
                ?: mimeSugerido?.ifEmpty { null }
                ?: "application/octet-stream"
            val nombre = nombreSeguro(URLUtil.guessFileName(url, disposicion, mime))

            val uri = conexion.inputStream.use { entrada -> guardar(context, nombre, mime, entrada) }
            return Resultado(nombre, uri, mime)
        } finally {
            conexion.disconnect()
        }
    }

    fun guardarBytes(
        context: Context,
        nombrePropuesto: String?,
        mimeSugerido: String?,
        datos: ByteArray
    ): Resultado {
        val mime = mimeSugerido?.substringBefore(';')?.trim()?.ifEmpty { null }
            ?: "application/octet-stream"
        val nombre = nombreSeguro(nombrePropuesto?.takeIf { it.isNotBlank() } ?: "Documento_ASIC_${System.currentTimeMillis()}")
        val uri = datos.inputStream().use { entrada -> guardar(context, nombre, mime, entrada) }
        return Resultado(nombre, uri, mime)
    }

    private fun nombreSeguro(propuesto: String): String {
        val limpio = propuesto
            .replace(Regex("""[\\/:*?"<>|;\u0000-\u001F]"""), "_")
            .trim()
            .trimStart('.')
        return if (limpio.isEmpty() || limpio == "downloadfile.bin") {
            "Documento_ASIC_${System.currentTimeMillis()}"
        } else {
            limpio.take(120)
        }
    }

    private fun guardar(context: Context, nombre: String, mime: String, entrada: InputStream): Uri {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            guardarConMediaStore(context, nombre, mime, entrada)
        } else {
            guardarEnCarpetaPublica(context, nombre, mime, entrada)
        }
    }

    private fun guardarConMediaStore(context: Context, nombre: String, mime: String, entrada: InputStream): Uri {
        val resolver = context.contentResolver
        val valores = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, nombre)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.RELATIVE_PATH, "${Environment.DIRECTORY_DOWNLOADS}/$CARPETA")
            put(MediaStore.Downloads.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, valores)
            ?: throw IOException("No se pudo crear el archivo en Descargas")
        try {
            val salida = resolver.openOutputStream(uri) ?: throw IOException("No se pudo escribir el archivo")
            salida.use { entrada.copyTo(it) }
            valores.clear()
            valores.put(MediaStore.Downloads.IS_PENDING, 0)
            resolver.update(uri, valores, null, null)
            return uri
        } catch (e: Exception) {

            resolver.delete(uri, null, null)
            throw e
        }
    }

    @Suppress("DEPRECATION")
    private fun guardarEnCarpetaPublica(context: Context, nombre: String, mime: String, entrada: InputStream): Uri {
        val carpeta = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), CARPETA)
        if (!carpeta.exists() && !carpeta.mkdirs()) throw IOException("No se pudo crear la carpeta de descargas")

        var archivo = File(carpeta, nombre)
        var n = 1
        val base = nombre.substringBeforeLast('.', nombre)
        val extension = nombre.substringAfterLast('.', "").let { if (it.isEmpty()) "" else ".$it" }
        while (archivo.exists()) {
            archivo = File(carpeta, "$base ($n)$extension")
            n++
        }

        try {
            archivo.outputStream().use { entrada.copyTo(it) }
        } catch (e: Exception) {
            archivo.delete()
            throw e
        }

        var uri: Uri? = null
        val listo = CountDownLatch(1)
        MediaScannerConnection.scanFile(context, arrayOf(archivo.absolutePath), arrayOf(mime)) { _, u ->
            uri = u
            listo.countDown()
        }
        listo.await(5, TimeUnit.SECONDS)
        return uri ?: throw IOException("El archivo se guardó en Descargas/$CARPETA pero no se pudo registrar")
    }
}
