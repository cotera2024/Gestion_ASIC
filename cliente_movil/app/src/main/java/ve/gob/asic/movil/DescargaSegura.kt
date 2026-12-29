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
import java.io.BufferedOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

object DescargaSegura {

    private const val CARPETA = "ASIC"
    private const val TIEMPO_CONEXION_MS = 10_000
    private const val TIEMPO_LECTURA_MS = 60_000
    private const val BUFFER_STREAM_BYTES = 16 * 1024

    data class Resultado(val nombre: String, val uri: Uri, val mime: String)

    class SesionVencida : IOException("La sesión expiró")

    /**
     * Escritor incremental directo a disco. Evita acumular archivos completos en RAM
     * cuando una descarga llega en bloques desde WebView (URLs blob: o data:).
     */
    class EscritorStream internal constructor(
        private val context: Context,
        val nombre: String,
        val mime: String,
        private val salida: OutputStream,
        private val uriMediaStore: Uri?,
        private val archivoLegado: File?
    ) {
        private var cerrado = false

        @Synchronized
        fun escribir(datos: ByteArray, offset: Int = 0, longitud: Int = datos.size) {
            if (cerrado) throw IOException("El stream de descarga ya fue cerrado")
            salida.write(datos, offset, longitud)
        }

        @Synchronized
        fun finalizar(): Resultado {
            if (cerrado) throw IOException("El stream de descarga ya fue finalizado")
            cerrado = true
            salida.flush()
            salida.close()

            if (uriMediaStore != null) {
                val valores = ContentValues().apply {
                    put(MediaStore.Downloads.IS_PENDING, 0)
                }
                context.contentResolver.update(uriMediaStore, valores, null, null)
                return Resultado(nombre, uriMediaStore, mime)
            }

            val archivo = archivoLegado ?: throw IOException("No se encontró el archivo destino")
            val uri = registrarEnMediaScanner(context, archivo, mime)
            return Resultado(nombre, uri, mime)
        }

        @Synchronized
        fun cancelar() {
            if (cerrado) return
            cerrado = true
            try { salida.close() } catch (_: Exception) {}
            if (uriMediaStore != null) {
                try { context.contentResolver.delete(uriMediaStore, null, null) } catch (_: Exception) {}
            }
            if (archivoLegado != null) {
                try { archivoLegado.delete() } catch (_: Exception) {}
            }
        }
    }

    fun abrirEscritorStream(
        context: Context,
        nombrePropuesto: String?,
        mimeSugerido: String?
    ): EscritorStream {
        val mime = mimeSugerido?.substringBefore(';')?.trim()?.ifEmpty { null }
            ?: "application/octet-stream"
        val nombre = nombreSeguro(
            nombrePropuesto?.takeIf { it.isNotBlank() } ?: "Documento_ASIC_${System.currentTimeMillis()}"
        )

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val resolver = context.contentResolver
            val valores = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, nombre)
                put(MediaStore.Downloads.MIME_TYPE, mime)
                put(MediaStore.Downloads.RELATIVE_PATH, "${Environment.DIRECTORY_DOWNLOADS}/$CARPETA")
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, valores)
                ?: throw IOException("No se pudo crear el archivo en Descargas")
            val rawOut = try {
                resolver.openOutputStream(uri) ?: throw IOException("No se pudo escribir el archivo")
            } catch (e: Exception) {
                resolver.delete(uri, null, null)
                throw e
            }
            return EscritorStream(
                context = context.applicationContext,
                nombre = nombre,
                mime = mime,
                salida = BufferedOutputStream(rawOut, BUFFER_STREAM_BYTES),
                uriMediaStore = uri,
                archivoLegado = null
            )
        }

        val archivo = crearArchivoLegadoUnico(nombre)
        val rawOut = try {
            archivo.outputStream()
        } catch (e: Exception) {
            archivo.delete()
            throw e
        }
        return EscritorStream(
            context = context.applicationContext,
            nombre = nombre,
            mime = mime,
            salida = BufferedOutputStream(rawOut, BUFFER_STREAM_BYTES),
            uriMediaStore = null,
            archivoLegado = archivo
        )
    }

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
    private fun crearArchivoLegadoUnico(nombre: String): File {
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
        return archivo
    }

    private fun registrarEnMediaScanner(context: Context, archivo: File, mime: String): Uri {
        var uri: Uri? = null
        val listo = CountDownLatch(1)
        MediaScannerConnection.scanFile(context, arrayOf(archivo.absolutePath), arrayOf(mime)) { _, u ->
            uri = u
            listo.countDown()
        }
        listo.await(5, TimeUnit.SECONDS)
        return uri ?: throw IOException("El archivo se guardó en Descargas/$CARPETA pero no se pudo registrar")
    }

    @Suppress("DEPRECATION")
    private fun guardarEnCarpetaPublica(context: Context, nombre: String, mime: String, entrada: InputStream): Uri {
        val archivo = crearArchivoLegadoUnico(nombre)

        try {
            archivo.outputStream().use { entrada.copyTo(it) }
        } catch (e: Exception) {
            archivo.delete()
            throw e
        }

        return registrarEnMediaScanner(context, archivo, mime)
    }
}
