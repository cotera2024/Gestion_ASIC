package ve.gob.asic.movil

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.net.http.SslError
import android.provider.MediaStore
import android.util.Log
import android.view.View
import android.webkit.GeolocationPermissions
import android.webkit.PermissionRequest
import android.webkit.SslErrorHandler
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ProgressBar
import android.widget.Toast
import androidx.activity.result.ActivityResult
import androidx.activity.result.ActivityResultLauncher
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import java.io.File
import java.util.Collections
import java.util.concurrent.ExecutorService

/**
 * Configura el WebView, su cliente TLS/navegación, permisos de hardware (micrófono,
 * geolocalización) y el selector de archivos/cámara fuera de MainActivity.
 */
class GestorWebViewASIC(
    private val activity: AppCompatActivity,
    private val webView: WebView,
    private val progressBarCarga: ProgressBar,
    private val hiloRed: ExecutorService,
    private val fileChooserLauncher: ActivityResultLauncher<Intent>,
    private val obtenerHostServidor: () -> String,
    private val obtenerPlantelAnunciado: () -> DatosPlantel?,
    private val alLimpiarSesion: () -> Unit,
    private val alVibrar: (Long) -> Unit,
    private val alConfirmarNuevoCentro: (ConfianzaServidor.CentroConfiable, String?, SslErrorHandler) -> Unit,
    private val alErrorSeguridad: () -> Unit,
    private val alFalloConexion: () -> Unit,
    private val alServidorEnMantenimiento: () -> Unit,
    private val alPaginaCargada: () -> Unit,
    private val codigoPermisoAudio: Int,
    private val codigoPermisoUbicacion: Int
) {
    val hojasVerificadas: MutableSet<String> = Collections.synchronizedSet(mutableSetOf())

    private var pendingPermissionRequest: PermissionRequest? = null
    private var fileChooserCallback: ValueCallback<Array<Uri>>? = null
    private var archivoFotoCamara: File? = null
    private var uriFotoCamara: Uri? = null
    private var geolocationCallback: GeolocationPermissions.Callback? = null
    private var geolocationOrigin: String? = null
    private var puenteNativoActivo: PuenteNativoASIC? = null

    companion object {
        private const val TAG = "GestorWebViewASIC"
    }

    @SuppressLint("SetJavaScriptEnabled")
    fun configurar(puenteNativo: PuenteNativoASIC, gestorDescargas: GestorDescargasWeb) {
        val settings = webView.settings
        settings.javaScriptEnabled = true
        settings.domStorageEnabled = true
        settings.databaseEnabled = true
        settings.setGeolocationEnabled(true)
        settings.mediaPlaybackRequiresUserGesture = false
        settings.cacheMode = WebSettings.LOAD_DEFAULT

        settings.allowFileAccess = false
        settings.allowContentAccess = false
        settings.useWideViewPort = true
        settings.loadWithOverviewMode = true

        settings.builtInZoomControls = true
        settings.displayZoomControls = false
        settings.setSupportMultipleWindows(false)

        puenteNativoActivo = puenteNativo
        webView.addJavascriptInterface(puenteNativo, "ASICNativo")
        webView.webViewClient = crearWebViewClient()
        webView.webChromeClient = crearWebChromeClient()
        webView.setDownloadListener { url, userAgent, contentDisposition, mimetype, _ ->
            gestorDescargas.descargarArchivo(url, userAgent, contentDisposition, mimetype)
        }
    }

    fun alResultadoSelectorArchivos(result: ActivityResult) {
        if (result.resultCode == Activity.RESULT_OK) {
            val data = result.data
            val uris: Array<Uri>? = when {
                data?.clipData != null -> {
                    val clipData = data.clipData!!
                    Array(clipData.itemCount) { i -> clipData.getItemAt(i).uri }
                }
                data?.data != null -> arrayOf(data.data!!)
                uriFotoCamara != null && archivoFotoCamara?.exists() == true && archivoFotoCamara!!.length() > 0L -> {
                    arrayOf(uriFotoCamara!!)
                }
                else -> null
            }
            if (uris != null && (data?.data != null || data?.clipData != null)) {
                limpiarArchivoTemporalCamara()
            }
            fileChooserCallback?.onReceiveValue(uris)
        } else {
            limpiarArchivoTemporalCamara()
            fileChooserCallback?.onReceiveValue(null)
        }
        fileChooserCallback = null
        uriFotoCamara = null
        archivoFotoCamara = null
    }

    fun alResultadoPermisoAudio(grantResults: IntArray) {
        if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            pendingPermissionRequest?.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
        } else {
            pendingPermissionRequest?.deny()
        }
        pendingPermissionRequest = null
    }

    fun alResultadoPermisoUbicacion(grantResults: IntArray) {
        val concedido = grantResults.any { it == PackageManager.PERMISSION_GRANTED }
        val origen = geolocationOrigin
        if (!origen.isNullOrEmpty()) {
            geolocationCallback?.invoke(origen, concedido, false)
        }
        geolocationCallback = null
        geolocationOrigin = null
    }

    fun liberar() {
        limpiarArchivoTemporalCamara()
        fileChooserCallback?.onReceiveValue(null)
        fileChooserCallback = null
        geolocationCallback = null
        pendingPermissionRequest = null
    }

    private fun crearWebViewClient(): WebViewClient = object : WebViewClient() {
        override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
            super.onPageStarted(view, url, favicon)
            // Al navegar o recargar el contexto JS anterior muere sin cerrar sus streams;
            // los cerramos aquí para no fugar file descriptors ni quemar cupos de descarga.
            puenteNativoActivo?.cerrarStreamsPendientes()
        }

        @SuppressLint("WebViewClientOnReceivedSslError")
        override fun onReceivedSslError(view: WebView?, handler: SslErrorHandler?, error: SslError?) {
            if (handler == null) return
            val uri = Uri.parse(error?.url ?: "")
            val host = uri.host ?: ""
            val puerto = if (uri.port > 0) uri.port else 443

            if (uri.scheme != "https" || host != obtenerHostServidor() || !DiscoveryService.esIpPrivadaValida(host)) {
                Log.w(TAG, "Certificado rechazado para host no autorizado: $host")
                handler.cancel()
                return
            }

            val hoja = ConfianzaServidor.hojaDe(error)
            val clave = hoja?.let { ConfianzaServidor.huella(it) }
            if (clave != null && clave in hojasVerificadas) {
                handler.proceed()
                return
            }

            val plantelAnunciado = obtenerPlantelAnunciado()
            hiloRed.execute {
                val resultado = ConfianzaServidor.verificarServidor(
                    activity.applicationContext,
                    host,
                    puerto,
                    hoja,
                    plantelAnunciado
                )
                activity.runOnUiThread {
                    if (activity.isFinishing || activity.isDestroyed) {
                        handler.cancel()
                        return@runOnUiThread
                    }
                    when (resultado.veredicto) {
                        ConfianzaServidor.Veredicto.CONFIABLE -> {
                            clave?.let { hojasVerificadas.add(it) }
                            handler.proceed()
                        }
                        ConfianzaServidor.Veredicto.CAMBIO_CENTRO_CONOCIDO -> {
                            alLimpiarSesion()
                            clave?.let { hojasVerificadas.add(it) }
                            handler.proceed()
                            alVibrar(45L)
                            resultado.centro?.let { centro ->
                                val etiqueta = if (centro.plantel.rif.isNotEmpty()) {
                                    "${centro.plantel.nombre} (${centro.plantel.rif})"
                                } else {
                                    centro.plantel.nombre
                                }
                                Toast.makeText(
                                    activity,
                                    activity.getString(R.string.cambio_centro_conocido, etiqueta),
                                    Toast.LENGTH_LONG
                                ).show()
                            }
                        }
                        ConfianzaServidor.Veredicto.VINCULADO_NUEVO -> {
                            clave?.let { hojasVerificadas.add(it) }
                            handler.proceed()
                            alVibrar(60L)
                            resultado.centro?.let { centro ->
                                Toast.makeText(
                                    activity,
                                    activity.getString(R.string.servidor_vinculado, centro.plantel.nombre, centro.codigoCorto),
                                    Toast.LENGTH_LONG
                                ).show()
                            }
                        }
                        ConfianzaServidor.Veredicto.REQUIERE_CONFIRMACION_CENTRO -> {
                            val centro = resultado.centro
                            if (centro != null) {
                                alConfirmarNuevoCentro(centro, clave, handler)
                            } else {
                                handler.cancel()
                                alErrorSeguridad()
                            }
                        }
                        ConfianzaServidor.Veredicto.CERTIFICADO_DISTINTO -> {
                            handler.cancel()
                            alErrorSeguridad()
                        }
                        ConfianzaServidor.Veredicto.NO_VERIFICABLE -> {
                            handler.cancel()
                            alFalloConexion()
                        }
                    }
                }
            }
        }

        override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
            val uri = request?.url ?: return false
            val scheme = uri.scheme?.lowercase() ?: ""

            if (scheme in listOf("tel", "mailto", "whatsapp", "sms", "geo")) {
                try {
                    activity.startActivity(Intent(Intent.ACTION_VIEW, uri))
                } catch (_: Exception) {
                    Toast.makeText(activity, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
                }
                return true
            }

            val host = uri.host ?: ""
            val serverHost = obtenerHostServidor()
            if (serverHost.isNotEmpty() && host.isNotEmpty() && host != serverHost && !DiscoveryService.esIpPrivadaValida(host)) {
                return try {
                    activity.startActivity(Intent(Intent.ACTION_VIEW, uri))
                    true
                } catch (_: Exception) {
                    false
                }
            }

            return false
        }

        override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
            super.onReceivedError(view, request, error)
            if (request?.isForMainFrame == true) {
                alFalloConexion()
            }
        }

        override fun onReceivedHttpError(
            view: WebView?,
            request: WebResourceRequest?,
            errorResponse: WebResourceResponse?
        ) {
            super.onReceivedHttpError(view, request, errorResponse)
            if (request?.isForMainFrame == true) {
                val codigo = errorResponse?.statusCode ?: 0
                if (codigo in listOf(502, 503, 504)) {
                    alServidorEnMantenimiento()
                }
            }
        }

        override fun onPageFinished(view: WebView?, url: String?) {
            super.onPageFinished(view, url)
            view?.evaluateJavascript(
                "if (window.ASICNativo) { window.print = function() { window.ASICNativo.imprimir(); }; }",
                null
            )
            alPaginaCargada()
        }
    }

    private fun crearWebChromeClient(): WebChromeClient = object : WebChromeClient() {
        override fun onProgressChanged(view: WebView?, newProgress: Int) {
            super.onProgressChanged(view, newProgress)
            if (newProgress in 1..99) {
                progressBarCarga.visibility = View.VISIBLE
                progressBarCarga.progress = newProgress
            } else {
                progressBarCarga.visibility = View.GONE
            }
        }

        override fun onPermissionRequest(request: PermissionRequest?) {
            if (request == null) return
            for (resource in request.resources) {
                if (resource == PermissionRequest.RESOURCE_AUDIO_CAPTURE) {
                    if (ContextCompat.checkSelfPermission(activity, Manifest.permission.RECORD_AUDIO)
                        == PackageManager.PERMISSION_GRANTED
                    ) {
                        request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                    } else {
                        pendingPermissionRequest = request
                        ActivityCompat.requestPermissions(
                            activity,
                            arrayOf(Manifest.permission.RECORD_AUDIO),
                            codigoPermisoAudio
                        )
                    }
                    return
                }
            }
            request.deny()
        }

        override fun onGeolocationPermissionsShowPrompt(
            origin: String?,
            callback: GeolocationPermissions.Callback?
        ) {
            if (callback == null || origin.isNullOrEmpty()) return
            val hostOrigen = Uri.parse(origin).host ?: ""
            if (hostOrigen != obtenerHostServidor() || !DiscoveryService.esIpPrivadaValida(hostOrigen)) {
                callback.invoke(origin, false, false)
                return
            }

            val tienePermiso = ContextCompat.checkSelfPermission(
                activity,
                Manifest.permission.ACCESS_FINE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(
                activity,
                Manifest.permission.ACCESS_COARSE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED

            if (tienePermiso) {
                callback.invoke(origin, true, false)
            } else {
                geolocationOrigin = origin
                geolocationCallback = callback
                ActivityCompat.requestPermissions(
                    activity,
                    arrayOf(
                        Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.ACCESS_COARSE_LOCATION
                    ),
                    codigoPermisoUbicacion
                )
            }
        }

        override fun onShowFileChooser(
            webView: WebView?,
            filePathCallback: ValueCallback<Array<Uri>>?,
            fileChooserParams: FileChooserParams?
        ): Boolean {
            fileChooserCallback?.onReceiveValue(null)
            fileChooserCallback = filePathCallback

            val tiposAceptados = fileChooserParams?.acceptTypes?.joinToString(",")?.lowercase() ?: ""
            val admiteImagen = tiposAceptados.isEmpty() ||
                tiposAceptados.contains("image") ||
                tiposAceptados.contains("*/*") ||
                tiposAceptados.contains(".jpg") ||
                tiposAceptados.contains(".jpeg") ||
                tiposAceptados.contains(".png")

            val intentCamara = if (admiteImagen) prepararIntentCamara() else null
            if (fileChooserParams?.isCaptureEnabled == true && intentCamara != null) {
                try {
                    fileChooserLauncher.launch(intentCamara)
                    return true
                } catch (_: Exception) {}
            }

            val intentArchivos = fileChooserParams?.createIntent() ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                type = "*/*"
                addCategory(Intent.CATEGORY_OPENABLE)
            }

            val chooser = Intent.createChooser(intentArchivos, activity.getString(R.string.adjuntar_archivo_titulo)).apply {
                if (intentCamara != null) {
                    putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(intentCamara))
                }
            }

            try {
                fileChooserLauncher.launch(chooser)
            } catch (_: Exception) {
                limpiarArchivoTemporalCamara()
                fileChooserCallback?.onReceiveValue(null)
                fileChooserCallback = null
                return false
            }
            return true
        }
    }

    private fun prepararIntentCamara(): Intent? {
        return try {
            val directorio = File(activity.cacheDir, "capturas_camara")
            if (!directorio.exists()) {
                directorio.mkdirs()
            } else {
                // Purga capturas viejas (>24 h) para que las fotos subidas no se acumulen en caché.
                val limite = System.currentTimeMillis() - 24L * 60L * 60L * 1000L
                directorio.listFiles()?.forEach { viejo ->
                    if (viejo.isFile && viejo.lastModified() < limite) {
                        try { viejo.delete() } catch (_: Exception) {}
                    }
                }
            }
            val archivo = File(directorio, "ASIC_Captura_${System.currentTimeMillis()}.jpg")
            val uri = FileProvider.getUriForFile(
                activity,
                "${activity.applicationContext.packageName}.fileprovider",
                archivo
            )
            archivoFotoCamara = archivo
            uriFotoCamara = uri
            Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
                putExtra(MediaStore.EXTRA_OUTPUT, uri)
                addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo preparar captura de cámara: ${e.message}")
            archivoFotoCamara = null
            uriFotoCamara = null
            null
        }
    }

    private fun limpiarArchivoTemporalCamara() {
        try {
            archivoFotoCamara?.delete()
        } catch (_: Exception) {}
    }
}
