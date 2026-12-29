package ve.gob.asic.movil

import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.net.Uri
import android.net.http.SslError
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.util.Log
import android.view.View
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.GeolocationPermissions
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.SslErrorHandler
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.core.content.pm.PackageInfoCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.button.MaterialButton
import com.google.android.material.snackbar.Snackbar
import org.json.JSONObject
import java.io.File
import java.net.URL
import java.util.Collections
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var swipeRefresh: SwipeRefreshLayout
    private lateinit var loadingLayout: LinearLayout
    private lateinit var errorLayout: LinearLayout
    private lateinit var reconnectingBanner: LinearLayout
    private lateinit var txtLoadingTitle: TextView
    private lateinit var txtLoadingSubtitle: TextView
    private lateinit var txtBannerStatus: TextView
    private lateinit var btnReintentar: MaterialButton
    private lateinit var btnConectarManual: MaterialButton
    private lateinit var txtErrorTitle: TextView
    private lateinit var txtErrorDesc: TextView
    private lateinit var progressBarCarga: ProgressBar

    private var momentoUltimoAtras = 0L
    private lateinit var prefs: SharedPreferences
    private var pendingPermissionRequest: PermissionRequest? = null
    private var fileChooserCallback: ValueCallback<Array<Uri>>? = null
    private var archivoFotoCamara: File? = null
    private var uriFotoCamara: Uri? = null

    private var geolocationCallback: GeolocationPermissions.Callback? = null
    private var geolocationOrigin: String? = null

    private var currentServerUrl: String = ""
    private var plantelAnunciadoActual: DatosPlantel? = null

    private val reconnectHandler = Handler(Looper.getMainLooper())
    private var reconnectAttempts = 0
    private val maxReconnectAttempts = 3
    private var isConnectedOnce = false
    private var buscandoServidor = false
    private var actualizacionComprobada = false

    private val hiloRed: ExecutorService = Executors.newCachedThreadPool()

    private val hojasVerificadas: MutableSet<String> = Collections.synchronizedSet(mutableSetOf())

    private var dialogoActivo: AlertDialog? = null
    private var huellaEnConfirmacion: String? = null
    private val handlersPendientesConfirmacion = mutableListOf<SslErrorHandler>()

    private data class DescargaPendiente(
        val url: String, val userAgent: String?, val contentDisposition: String?, val mimetype: String?
    )
    private var descargaPendiente: DescargaPendiente? = null

    companion object {
        private const val TAG = "MainActivity"
        private const val PREFS_NAME = "asic_movil_prefs"
        private const val KEY_LAST_URL = "last_server_url"
        private const val KEY_VERSION_OMITIDA = "apk_version_omitida"
        private const val PERMISSION_REQUEST_AUDIO = 1001
        private const val PERMISSION_REQUEST_ALMACENAMIENTO = 1002
        private const val PERMISSION_REQUEST_UBICACION = 1003
    }

    private val fileChooserLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == RESULT_OK) {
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
            if (uris != null && data?.data != null) {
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

    override fun onCreate(savedInstanceState: Bundle?) {

        setTheme(R.style.Theme_ASICMovil)
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        prefs = getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

        RedLocalWifi.vincularProcesoAWifi(this)

        inicializarVistas()
        configurarWebView()
        configurarManejoAtras()

        solicitarPermisosBase()
        iniciarConexion()
    }

    private fun inicializarVistas() {
        webView = findViewById(R.id.webView)
        swipeRefresh = findViewById(R.id.swipeRefresh)
        loadingLayout = findViewById(R.id.loadingLayout)
        errorLayout = findViewById(R.id.errorLayout)
        reconnectingBanner = findViewById(R.id.reconnectingBanner)
        txtLoadingTitle = findViewById(R.id.txtLoadingTitle)
        txtLoadingSubtitle = findViewById(R.id.txtLoadingSubtitle)
        txtBannerStatus = findViewById(R.id.txtBannerStatus)
        btnReintentar = findViewById(R.id.btnReintentar)
        btnConectarManual = findViewById(R.id.btnConectarManual)
        txtErrorTitle = findViewById(R.id.txtErrorTitle)
        txtErrorDesc = findViewById(R.id.txtErrorDesc)
        progressBarCarga = findViewById(R.id.progressBarCarga)

        swipeRefresh.setOnChildScrollUpCallback { _, _ ->
            webView.canScrollVertically(-1) || webView.scrollY > 0
        }

        webView.setOnScrollChangeListener { _, _, _, _, _ ->
            swipeRefresh.isEnabled = !(webView.canScrollVertically(-1) || webView.scrollY > 0)
        }

        swipeRefresh.setOnRefreshListener {
            if (currentServerUrl.isNotEmpty()) {
                webView.reload()
            } else {
                iniciarConexion()
            }
        }

        btnReintentar.setOnClickListener {
            reconnectAttempts = 0
            iniciarConexion()
        }

        btnConectarManual.setOnClickListener {
            mostrarDialogoConexionManual()
        }
    }

    inner class PuenteNativoASIC {
        @JavascriptInterface
        fun imprimir() {
            runOnUiThread {
                imprimirPaginaActual()
            }
        }

        @JavascriptInterface
        fun vibrar(duracionMs: Long) {
            vibrarDispositivo(duracionMs.coerceIn(15L, 800L))
        }

        @JavascriptInterface
        fun habilitarRecarga(habilitada: Boolean) {
            runOnUiThread {
                swipeRefresh.isEnabled = habilitada
            }
        }

        @JavascriptInterface
        fun mantenerPantalla(activa: Boolean) {
            runOnUiThread {
                if (activa) {
                    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                } else {
                    window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                }
            }
        }

        @JavascriptInterface
        fun guardarArchivoBase64(nombre: String, mime: String, base64Data: String) {
            if (base64Data.isBlank()) return
            // Tope de ~30 MB decodificados (40 millones de caracteres Base64): en teléfonos
            // con poca RAM como el Tecno Spark 10, decodificar cargas mayores en memoria
            // agotaba la RAM y cerraba la app con OutOfMemoryError.
            val maxCaracteresBase64 = 40 * 1024 * 1024
            hiloRed.execute {
                val resultado = try {
                    val limpio = base64Data.substringAfter("base64,", base64Data)
                    if (limpio.length > maxCaracteresBase64) {
                        throw IllegalArgumentException("Archivo demasiado grande para decodificar en memoria")
                    }
                    val bytes = android.util.Base64.decode(limpio, android.util.Base64.DEFAULT)
                    Result.success(DescargaSegura.guardarBytes(applicationContext, nombre, mime, bytes))
                } catch (e: Exception) {
                    Log.w(TAG, "Descarga base64 fallida: ${e.message}")
                    Result.failure(e)
                }
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    resultado
                        .onSuccess {
                            vibrarDispositivo(70L)
                            avisarDescargaCompleta(it)
                        }
                        .onFailure {
                            Snackbar.make(webView, R.string.descarga_fallida, Snackbar.LENGTH_LONG).show()
                        }
                }
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configurarWebView() {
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

        webView.addJavascriptInterface(PuenteNativoASIC(), "ASICNativo")

        webView.webViewClient = object : WebViewClient() {
            @SuppressLint("WebViewClientOnReceivedSslError")
            override fun onReceivedSslError(view: WebView?, handler: SslErrorHandler?, error: SslError?) {
                if (handler == null) return
                val uri = Uri.parse(error?.url ?: "")
                val host = uri.host ?: ""
                val puerto = if (uri.port > 0) uri.port else 443

                if (uri.scheme != "https" || host != hostServidorActual() || !DiscoveryService.esIpPrivadaValida(host)) {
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

                val plantelAnunciado = plantelAnunciadoActual

                hiloRed.execute {
                    val resultado = ConfianzaServidor.verificarServidor(
                        applicationContext,
                        host,
                        puerto,
                        hoja,
                        plantelAnunciado
                    )
                    runOnUiThread {
                        if (isFinishing || isDestroyed) {
                            handler.cancel()
                            return@runOnUiThread
                        }
                        when (resultado.veredicto) {
                            ConfianzaServidor.Veredicto.CONFIABLE -> {
                                clave?.let { hojasVerificadas.add(it) }
                                handler.proceed()
                            }
                            ConfianzaServidor.Veredicto.CAMBIO_CENTRO_CONOCIDO -> {

                                limpiarSesionWebView()
                                clave?.let { hojasVerificadas.add(it) }
                                handler.proceed()
                                vibrarDispositivo(45L)
                                resultado.centro?.let { centro ->
                                    val etiqueta = if (centro.plantel.rif.isNotEmpty()) {
                                        "${centro.plantel.nombre} (${centro.plantel.rif})"
                                    } else {
                                        centro.plantel.nombre
                                    }
                                    Toast.makeText(
                                        this@MainActivity,
                                        getString(R.string.cambio_centro_conocido, etiqueta),
                                        Toast.LENGTH_LONG
                                    ).show()
                                }
                            }
                            ConfianzaServidor.Veredicto.VINCULADO_NUEVO -> {
                                clave?.let { hojasVerificadas.add(it) }
                                handler.proceed()
                                vibrarDispositivo(60L)
                                resultado.centro?.let { centro ->
                                    Toast.makeText(
                                        this@MainActivity,
                                        getString(R.string.servidor_vinculado, centro.plantel.nombre, centro.codigoCorto),
                                        Toast.LENGTH_LONG
                                    ).show()
                                }
                            }
                            ConfianzaServidor.Veredicto.REQUIERE_CONFIRMACION_CENTRO -> {
                                val centro = resultado.centro
                                if (centro != null) {
                                    mostrarDialogoConfirmarNuevoCentro(centro, clave, handler)
                                } else {
                                    handler.cancel()
                                    mostrarErrorSeguridad()
                                }
                            }
                            ConfianzaServidor.Veredicto.CERTIFICADO_DISTINTO -> {
                                handler.cancel()
                                mostrarErrorSeguridad()
                            }
                            ConfianzaServidor.Veredicto.NO_VERIFICABLE -> {
                                handler.cancel()
                                manejarFalloConexion()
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
                        val intent = Intent(Intent.ACTION_VIEW, uri)
                        startActivity(intent)
                    } catch (e: Exception) {
                        Toast.makeText(this@MainActivity, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
                    }
                    return true
                }

                val host = uri.host ?: ""
                val serverHost = hostServidorActual()
                if (serverHost.isNotEmpty() && host.isNotEmpty() && host != serverHost && !DiscoveryService.esIpPrivadaValida(host)) {
                    try {
                        val intent = Intent(Intent.ACTION_VIEW, uri)
                        startActivity(intent)
                        return true
                    } catch (e: Exception) {
                        return false
                    }
                }

                return false
            }

            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                super.onReceivedError(view, request, error)
                if (request?.isForMainFrame == true) {
                    manejarFalloConexion()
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
                        manejarServidorEnMantenimiento()
                    }
                }
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                swipeRefresh.isRefreshing = false
                btnReintentar.isEnabled = true
                loadingLayout.visibility = View.GONE
                errorLayout.visibility = View.GONE
                reconnectingBanner.visibility = View.GONE
                webView.visibility = View.VISIBLE
                isConnectedOnce = true
                reconnectAttempts = 0

                view?.evaluateJavascript(
                    "if (window.ASICNativo) { window.print = function() { window.ASICNativo.imprimir(); }; }",
                    null
                )
                verificarActualizacionApkSiCorresponde()
            }
        }

        webView.webChromeClient = object : WebChromeClient() {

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

                val requestedResources = request.resources
                for (resource in requestedResources) {
                    if (resource == PermissionRequest.RESOURCE_AUDIO_CAPTURE) {
                        if (ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.RECORD_AUDIO)
                            == PackageManager.PERMISSION_GRANTED) {
                            request.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                        } else {
                            pendingPermissionRequest = request
                            ActivityCompat.requestPermissions(
                                this@MainActivity,
                                arrayOf(Manifest.permission.RECORD_AUDIO),
                                PERMISSION_REQUEST_AUDIO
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
                if (hostOrigen != hostServidorActual() || !DiscoveryService.esIpPrivadaValida(hostOrigen)) {
                    callback.invoke(origin, false, false)
                    return
                }

                val tienePermiso = ContextCompat.checkSelfPermission(
                    this@MainActivity,
                    Manifest.permission.ACCESS_FINE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED || ContextCompat.checkSelfPermission(
                    this@MainActivity,
                    Manifest.permission.ACCESS_COARSE_LOCATION
                ) == PackageManager.PERMISSION_GRANTED

                if (tienePermiso) {
                    callback.invoke(origin, true, false)
                } else {
                    geolocationOrigin = origin
                    geolocationCallback = callback
                    ActivityCompat.requestPermissions(
                        this@MainActivity,
                        arrayOf(
                            Manifest.permission.ACCESS_FINE_LOCATION,
                            Manifest.permission.ACCESS_COARSE_LOCATION
                        ),
                        PERMISSION_REQUEST_UBICACION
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
                    } catch (ignored: Exception) {

                    }
                }

                val intentArchivos = fileChooserParams?.createIntent() ?: Intent(Intent.ACTION_GET_CONTENT).apply {
                    type = "*/*"
                    addCategory(Intent.CATEGORY_OPENABLE)
                }

                val chooser = Intent.createChooser(intentArchivos, getString(R.string.adjuntar_archivo_titulo)).apply {
                    if (intentCamara != null) {
                        putExtra(Intent.EXTRA_INITIAL_INTENTS, arrayOf(intentCamara))
                    }
                }

                try {
                    fileChooserLauncher.launch(chooser)
                } catch (e: Exception) {
                    limpiarArchivoTemporalCamara()
                    fileChooserCallback?.onReceiveValue(null)
                    fileChooserCallback = null
                    return false
                }
                return true
            }
        }

        webView.setDownloadListener { url, userAgent, contentDisposition, mimetype, _ ->
            descargarArchivo(url, userAgent, contentDisposition, mimetype)
        }
    }

    private fun prepararIntentCamara(): Intent? {
        return try {
            val directorio = File(cacheDir, "capturas_camara")
            if (!directorio.exists()) directorio.mkdirs()
            val archivo = File(directorio, "ASIC_Captura_${System.currentTimeMillis()}.jpg")
            val uri = FileProvider.getUriForFile(
                this,
                "${applicationContext.packageName}.fileprovider",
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
        } catch (ignored: Exception) {}
    }

    private fun imprimirPaginaActual() {
        try {
            val printManager = getSystemService(Context.PRINT_SERVICE) as? PrintManager
            if (printManager == null) {
                Toast.makeText(this, R.string.impresion_error, Toast.LENGTH_SHORT).show()
                return
            }
            val titulo = webView.title?.takeIf { it.isNotBlank() } ?: getString(R.string.app_name)
            val nombreTrabajo = "ASIC_${titulo.replace(Regex("[^a-zA-Z0-9_-]"), "_").take(40)}"
            val adaptador = webView.createPrintDocumentAdapter(nombreTrabajo)
            val atributos = PrintAttributes.Builder()
                .setMediaSize(PrintAttributes.MediaSize.NA_LETTER)
                .build()
            Toast.makeText(this, R.string.imprimiendo_documento, Toast.LENGTH_SHORT).show()
            printManager.print(nombreTrabajo, adaptador, atributos)
        } catch (e: Exception) {
            Log.e(TAG, "Error iniciando impresión nativa: ${e.message}")
            Toast.makeText(this, R.string.impresion_error, Toast.LENGTH_SHORT).show()
        }
    }

    @Suppress("DEPRECATION")
    private fun vibrarDispositivo(duracionMs: Long = 50L) {
        try {
            val vibrator: Vibrator? = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                val vm = getSystemService(Context.VIBRATOR_MANAGER_SERVICE) as? VibratorManager
                vm?.defaultVibrator
            } else {
                getSystemService(Context.VIBRATOR_SERVICE) as? Vibrator
            }
            if (vibrator == null || !vibrator.hasVibrator()) return
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                vibrator.vibrate(VibrationEffect.createOneShot(duracionMs, VibrationEffect.DEFAULT_AMPLITUDE))
            } else {
                vibrator.vibrate(duracionMs)
            }
        } catch (ignored: Exception) {}
    }

    private fun mostrarDialogoConfirmarNuevoCentro(
        centro: ConfianzaServidor.CentroConfiable,
        claveHoja: String?,
        handler: SslErrorHandler
    ) {
        handlersPendientesConfirmacion.add(handler)
        if (dialogoActivo?.isShowing == true && huellaEnConfirmacion == centro.huella) {
            return
        }
        huellaEnConfirmacion = centro.huella

        val p = centro.plantel
        val detalles = buildString {
            append("Se ha detectado un servidor del Sistema ASIC que aún no está registrado en este teléfono.\n\n")
            append("• Institución: ${p.nombre}\n")
            if (p.rif.isNotEmpty()) {
                append("• RIF: ${p.rif}\n")
            }
            val ubicacion = p.ubicacionResumen()
            if (ubicacion.isNotEmpty()) {
                append("• Ubicación: $ubicacion\n")
            }
            if (p.direccion.isNotEmpty()) {
                append("• Dirección: ${p.direccion}\n")
            }
            if (centro.ultimoHost.isNotEmpty()) {
                append("• Servidor local: ${centro.ultimoHost}\n")
            }
            append("• Código de seguridad: ${centro.codigoCorto}\n\n")
            append("¿Deseas autorizar y conectarte a este centro de salud?")
        }

        dialogoActivo?.dismiss()
        dialogoActivo = AlertDialog.Builder(this)
            .setTitle(R.string.nuevo_centro_titulo)
            .setMessage(detalles)
            .setCancelable(false)
            .setPositiveButton(R.string.nuevo_centro_vincular) { _, _ ->

                limpiarSesionWebView()
                ConfianzaServidor.autorizarCentro(applicationContext, centro)
                claveHoja?.let { hojasVerificadas.add(it) }
                val pendientes = ArrayList(handlersPendientesConfirmacion)
                handlersPendientesConfirmacion.clear()
                huellaEnConfirmacion = null
                for (h in pendientes) {
                    h.proceed()
                }
                vibrarDispositivo(60L)
                Toast.makeText(
                    this,
                    getString(R.string.servidor_vinculado, p.nombre, centro.codigoCorto),
                    Toast.LENGTH_LONG
                ).show()
            }
            .setNegativeButton(R.string.cancelar) { _, _ ->
                val pendientes = ArrayList(handlersPendientesConfirmacion)
                handlersPendientesConfirmacion.clear()
                huellaEnConfirmacion = null
                for (h in pendientes) {
                    h.cancel()
                }
                webView.stopLoading()
                mostrarCanceladoPorUsuario()
            }
            .show()
    }

    private fun mostrarDialogoSeleccionarCentro(servidores: List<DiscoveryService.ServerInfo>) {
        val opciones = servidores.map { info ->
            val p = info.plantel
            val host = Uri.parse(info.url).host ?: info.url
            buildString {
                append(p.nombre)
                if (p.rif.isNotEmpty()) append(" • RIF: ${p.rif}")
                val ubic = p.ubicacionResumen()
                if (ubic.isNotEmpty()) append("\n$ubic")
                append(" ($host)")
            }
        }.toTypedArray()

        dialogoActivo?.dismiss()
        dialogoActivo = AlertDialog.Builder(this)
            .setTitle(R.string.seleccionar_centro_titulo)
            .setItems(opciones) { _, which ->
                val elegido = servidores[which]
                guardarYConectar(elegido)
            }
            .setNegativeButton(R.string.cancelar) { _, _ ->
                mostrarCanceladoPorUsuario()
            }
            .setOnCancelListener {
                mostrarCanceladoPorUsuario()
            }
            .show()
    }

    private fun limpiarSesionWebView() {
        hojasVerificadas.clear()
        try {
            val cm = CookieManager.getInstance()
            cm.removeAllCookies(null)
            cm.flush()
        } catch (ignored: Exception) {}
    }

    private fun descargarArchivo(
        url: String,
        userAgent: String?,
        contentDisposition: String?,
        mimetype: String?
    ) {
        val uri = Uri.parse(url)

        if (uri.scheme == "data") {
            val mimeData = url.substringAfter("data:", "").substringBefore(";").ifEmpty { mimetype ?: "application/octet-stream" }
            val nombreData = URLUtil.guessFileName(url, contentDisposition, mimeData)
            Toast.makeText(this, R.string.descargando, Toast.LENGTH_SHORT).show()
            hiloRed.execute {
                val resultado = try {
                    val bytes = if (url.contains(";base64,")) {
                        android.util.Base64.decode(url.substringAfter(";base64,"), android.util.Base64.DEFAULT)
                    } else {
                        Uri.decode(url.substringAfter(",", "")).toByteArray(Charsets.UTF_8)
                    }
                    Result.success(DescargaSegura.guardarBytes(applicationContext, nombreData, mimeData, bytes))
                } catch (e: Exception) {
                    Result.failure(e)
                }
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    resultado
                        .onSuccess {
                            vibrarDispositivo(70L)
                            avisarDescargaCompleta(it)
                        }
                        .onFailure {
                            Snackbar.make(webView, R.string.descarga_fallida, Snackbar.LENGTH_LONG).show()
                        }
                }
            }
            return
        }

        if (uri.scheme == "blob") {
            val mimeBlob = mimetype?.ifEmpty { "application/octet-stream" } ?: "application/octet-stream"
            val nombreBlob = URLUtil.guessFileName(url, contentDisposition, mimeBlob)
            val urlEsc = url.replace("\\", "\\\\").replace("'", "\\'")
            val nomEsc = nombreBlob.replace("\\", "\\\\").replace("'", "\\'")
            val mimeEsc = mimeBlob.replace("\\", "\\\\").replace("'", "\\'")
            Toast.makeText(this, R.string.descargando, Toast.LENGTH_SHORT).show()
            val js = """
                (function() {
                    fetch('$urlEsc')
                        .then(function(r) { return r.blob(); })
                        .then(function(b) {
                            var reader = new FileReader();
                            reader.onloadend = function() {
                                if (window.ASICNativo && reader.result) {
                                    window.ASICNativo.guardarArchivoBase64('$nomEsc', b.type || '$mimeEsc', String(reader.result));
                                }
                            };
                            reader.readAsDataURL(b);
                        })
                        .catch(function() {});
                })();
            """.trimIndent()
            runOnUiThread { webView.evaluateJavascript(js, null) }
            return
        }

        if (uri.host != hostServidorActual()) {
            try {
                startActivity(Intent(Intent.ACTION_VIEW, uri))
            } catch (e: Exception) {
                Toast.makeText(this, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
            }
            return
        }

        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.WRITE_EXTERNAL_STORAGE)
            != PackageManager.PERMISSION_GRANTED
        ) {
            descargaPendiente = DescargaPendiente(url, userAgent, contentDisposition, mimetype)
            ActivityCompat.requestPermissions(
                this,
                arrayOf(Manifest.permission.WRITE_EXTERNAL_STORAGE),
                PERMISSION_REQUEST_ALMACENAMIENTO
            )
            return
        }

        Toast.makeText(this, R.string.descargando, Toast.LENGTH_SHORT).show()
        hiloRed.execute {
            val resultado = try {
                Result.success(DescargaSegura.descargar(applicationContext, url, userAgent, contentDisposition, mimetype))
            } catch (e: Exception) {
                Log.w(TAG, "Descarga fallida: ${e.message}")
                Result.failure(e)
            }
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                resultado
                    .onSuccess {
                        vibrarDispositivo(70L)
                        avisarDescargaCompleta(it)
                    }
                    .onFailure { e ->
                        val mensaje = if (e is DescargaSegura.SesionVencida) R.string.descarga_sesion_vencida
                        else R.string.descarga_fallida
                        Snackbar.make(webView, mensaje, Snackbar.LENGTH_LONG).show()
                    }
            }
        }
    }

    private fun avisarDescargaCompleta(resultado: DescargaSegura.Resultado) {
        Snackbar.make(webView, getString(R.string.descarga_completa, resultado.nombre), Snackbar.LENGTH_LONG)
            .setAction(R.string.abrir) {
                val abrir = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(resultado.uri, resultado.mime)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                try {
                    startActivity(abrir)
                } catch (e: Exception) {
                    Toast.makeText(this, R.string.sin_app_compatible, Toast.LENGTH_SHORT).show()
                }
            }
            .show()
    }

    private fun hostServidorActual(): String =
        if (currentServerUrl.isEmpty()) "" else Uri.parse(currentServerUrl).host ?: ""

    private fun mostrarErrorSeguridad() {
        reconnectHandler.removeCallbacksAndMessages(null)
        mostrarError()
        txtErrorTitle.setText(R.string.seguridad_titulo)
        txtErrorDesc.setText(R.string.seguridad_desc)
    }

    private fun mostrarCanceladoPorUsuario() {
        reconnectHandler.removeCallbacksAndMessages(null)
        mostrarError()
        txtErrorTitle.setText(R.string.conexion_cancelada_titulo)
        txtErrorDesc.setText(R.string.conexion_cancelada_desc)
    }

    private fun configurarManejoAtras() {
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) {
                    webView.goBack()
                } else {
                    val ahora = System.currentTimeMillis()
                    if (ahora - momentoUltimoAtras < 2000L) {
                        isEnabled = false
                        onBackPressedDispatcher.onBackPressed()
                    } else {
                        momentoUltimoAtras = ahora
                        Toast.makeText(
                            this@MainActivity,
                            R.string.presiona_atras_para_salir,
                            Toast.LENGTH_SHORT
                        ).show()
                    }
                }
            }
        })
    }

    private fun solicitarPermisosBase() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO)
            != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(
                this,
                arrayOf(Manifest.permission.RECORD_AUDIO),
                PERMISSION_REQUEST_AUDIO
            )
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        when (requestCode) {
            PERMISSION_REQUEST_AUDIO -> {
                if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                    pendingPermissionRequest?.grant(arrayOf(PermissionRequest.RESOURCE_AUDIO_CAPTURE))
                } else {
                    pendingPermissionRequest?.deny()
                }
                pendingPermissionRequest = null
            }
            PERMISSION_REQUEST_ALMACENAMIENTO -> {
                val pendiente = descargaPendiente
                descargaPendiente = null
                if (pendiente != null && grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                    descargarArchivo(pendiente.url, pendiente.userAgent, pendiente.contentDisposition, pendiente.mimetype)
                } else if (pendiente != null) {
                    Toast.makeText(this, R.string.descarga_sin_permiso, Toast.LENGTH_LONG).show()
                }
            }
            PERMISSION_REQUEST_UBICACION -> {
                val concedido = grantResults.any { it == PackageManager.PERMISSION_GRANTED }
                val origen = geolocationOrigin
                if (!origen.isNullOrEmpty()) {
                    geolocationCallback?.invoke(origen, concedido, false)
                }
                geolocationCallback = null
                geolocationOrigin = null
            }
        }
    }

    override fun onDestroy() {
        dialogoActivo?.dismiss()
        dialogoActivo = null
        reconnectHandler.removeCallbacksAndMessages(null)
        hiloRed.shutdownNow()
        limpiarArchivoTemporalCamara()
        fileChooserCallback?.onReceiveValue(null)
        fileChooserCallback = null
        geolocationCallback = null
        RedLocalWifi.liberar(this)
        webView.stopLoading()
        webView.destroy()
        super.onDestroy()
    }

    private fun iniciarConexion() {
        if (buscandoServidor) return
        buscandoServidor = true
        btnReintentar.isEnabled = false
        reconnectHandler.removeCallbacksAndMessages(null)

        RedLocalWifi.asegurarAmarreWifi(this)

        mostrarCargando(
            getString(R.string.estableciendo_conexion),
            getString(R.string.estableciendo_conexion_sub)
        )

        DiscoveryService.discoverServer(
            context = this,
            timeoutMs = 2200,
            permitirBarridoTcp = true,
            onProgress = { mensaje ->
                if (!isFinishing && !isDestroyed && loadingLayout.visibility == View.VISIBLE) {
                    txtLoadingSubtitle.text = mensaje
                }
            },
            onFound = { serverInfo ->
                buscandoServidor = false
                guardarYConectar(serverInfo)
            },
            onMultipleFound = { listaServidores ->
                buscandoServidor = false
                mostrarDialogoSeleccionarCentro(listaServidores)
            },
            onNotFound = {
                buscandoServidor = false
                val lastUrl = prefs.getString(KEY_LAST_URL, null)
                if (!lastUrl.isNullOrEmpty()) {
                    hiloRed.execute {
                        val activo = DiscoveryService.servidorRespondeTcp(lastUrl, 1500, applicationContext)
                        runOnUiThread {
                            if (isFinishing || isDestroyed) return@runOnUiThread
                            if (activo) {
                                conectarAUrl(lastUrl)
                            } else {
                                mostrarError()
                            }
                        }
                    }
                } else {
                    mostrarError()
                }
            }
        )
    }

    private fun mostrarDialogoConexionManual() {
        val input = EditText(this).apply {
            hint = getString(R.string.conectar_manual_hint)
            setSingleLine(true)
            val ultima = prefs.getString(KEY_LAST_URL, null)
            if (!ultima.isNullOrBlank()) {
                val host = Uri.parse(ultima).host
                if (!host.isNullOrBlank()) setText(host)
            }
        }
        val contenedor = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val pad = (20 * resources.displayMetrics.density).toInt()
            setPadding(pad, pad / 2, pad, 0)
            addView(input)
        }

        dialogoActivo?.dismiss()
        dialogoActivo = AlertDialog.Builder(this)
            .setTitle(R.string.conectar_manual_titulo)
            .setMessage(R.string.conectar_manual_desc)
            .setView(contenedor)
            .setPositiveButton(R.string.conectar_manual_btn) { _, _ ->
                val texto = input.text?.toString()?.trim().orEmpty()
                if (texto.isEmpty()) return@setPositiveButton
                mostrarCargando(
                    getString(R.string.estableciendo_conexion),
                    getString(R.string.buscando_red_directa)
                )
                hiloRed.execute {
                    val encontrado = DiscoveryService.verificarDireccionManual(applicationContext, texto)
                    runOnUiThread {
                        if (isFinishing || isDestroyed) return@runOnUiThread
                        if (encontrado != null) {
                            guardarYConectar(encontrado)
                        } else {
                            mostrarError()
                            Toast.makeText(this, R.string.conectar_manual_invalida, Toast.LENGTH_LONG).show()
                        }
                    }
                }
            }
            .setNegativeButton(R.string.cancelar, null)
            .show()
    }

    private fun manejarFalloConexion() {
        swipeRefresh.isRefreshing = false

        if (isConnectedOnce && reconnectAttempts < maxReconnectAttempts) {
            reconnectAttempts++
            reconnectingBanner.visibility = View.VISIBLE
            txtBannerStatus.text = "Se perdió la conexión. Reintento automático ($reconnectAttempts/$maxReconnectAttempts)…"

            reconnectHandler.postDelayed({
                RedLocalWifi.asegurarAmarreWifi(this)
                DiscoveryService.discoverServer(
                    context = this,
                    timeoutMs = 1800,
                    permitirBarridoTcp = true,
                    onFound = { serverInfo ->
                        plantelAnunciadoActual = serverInfo.plantel
                        if (serverInfo.url != currentServerUrl) {
                            prefs.edit().putString(KEY_LAST_URL, serverInfo.url).apply()
                            conectarAUrl(serverInfo.url)
                        } else {
                            webView.reload()
                        }
                    },
                    onNotFound = {
                        if (currentServerUrl.isNotEmpty()) {
                            webView.reload()
                        } else {
                            iniciarConexion()
                        }
                    }
                )
            }, 3000)
        } else {
            reconnectingBanner.visibility = View.GONE
            mostrarError()
        }
    }

    private fun manejarServidorEnMantenimiento() {
        swipeRefresh.isRefreshing = false
        if (reconnectAttempts < maxReconnectAttempts) {
            reconnectAttempts++
            reconnectingBanner.visibility = View.VISIBLE
            txtBannerStatus.text = getString(
                R.string.servidor_mantenimiento_banner,
                reconnectAttempts,
                maxReconnectAttempts
            )
            reconnectHandler.postDelayed({
                if (currentServerUrl.isNotEmpty()) {
                    webView.reload()
                } else {
                    iniciarConexion()
                }
            }, 3500)
        } else {
            reconnectingBanner.visibility = View.GONE
            mostrarError()
        }
    }

    private fun guardarYConectar(serverInfo: DiscoveryService.ServerInfo) {
        plantelAnunciadoActual = serverInfo.plantel
        prefs.edit().putString(KEY_LAST_URL, serverInfo.url).apply()
        val p = serverInfo.plantel
        txtLoadingTitle.text = if (p.rif.isNotEmpty()) "${p.nombre} (${p.rif})" else p.nombre
        val ubic = p.ubicacionResumen()
        txtLoadingSubtitle.text = if (ubic.isNotEmpty()) {
            "$ubic • ${getString(R.string.estableciendo_conexion_sub)}"
        } else {
            getString(R.string.estableciendo_conexion_sub)
        }
        conectarAUrl(serverInfo.url)
    }

    private fun conectarAUrl(url: String) {
        val hostAnterior = hostServidorActual()
        currentServerUrl = url
        val hostNuevo = hostServidorActual()
        if (hostAnterior.isNotEmpty() && hostAnterior != hostNuevo) {
            hojasVerificadas.clear()
        }
        webView.loadUrl(url)
    }

    private fun mostrarCargando(titulo: String, subtitulo: String) {
        txtLoadingTitle.text = titulo
        txtLoadingSubtitle.text = subtitulo
        loadingLayout.visibility = View.VISIBLE
        errorLayout.visibility = View.GONE
        reconnectingBanner.visibility = View.GONE
        webView.visibility = View.GONE
    }

    private fun versionCodeInstalada(): Long {
        return try {
            val info = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                packageManager.getPackageInfo(packageName, PackageManager.PackageInfoFlags.of(0))
            } else {
                @Suppress("DEPRECATION")
                packageManager.getPackageInfo(packageName, 0)
            }
            PackageInfoCompat.getLongVersionCode(info)
        } catch (_: Exception) {
            1L
        }
    }

    private fun verificarActualizacionApkSiCorresponde() {
        if (actualizacionComprobada || currentServerUrl.isBlank()) return
        val baseUrl = currentServerUrl.trimEnd('/')
        if (!baseUrl.startsWith("https://")) return
        actualizacionComprobada = true

        hiloRed.execute {
            try {
                val conexion = ConfianzaServidor.abrirConexion(applicationContext, URL("$baseUrl/app/identidad/"))
                conexion.connectTimeout = 5000
                conexion.readTimeout = 5000
                try {
                    conexion.requestMethod = "GET"
                    conexion.setRequestProperty("Accept", "application/json")
                    if (conexion.responseCode != 200) return@execute
                    val cuerpo = conexion.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
                    val json = JSONObject(cuerpo)
                    if (!json.optBoolean("apk_disponible", false)) return@execute
                    val versionRemota = json.optLong("apk_version_code", 0L)
                    val versionInstalada = versionCodeInstalada()
                    val omitida = prefs.getLong(KEY_VERSION_OMITIDA, 0L)
                    if (versionRemota <= versionInstalada || versionRemota == omitida) return@execute

                    val versionNombre = json.optString("apk_version_name", versionRemota.toString()).ifBlank { versionRemota.toString() }
                    val tamanoMb = json.optString("apk_tamano_mb", "").trim()
                    val rutaDescarga = json.optString("apk_url", "/app/descargar/").ifBlank { "/app/descargar/" }
                    val urlDescarga = if (rutaDescarga.startsWith("http")) rutaDescarga else "$baseUrl$rutaDescarga"

                    runOnUiThread {
                        if (isFinishing || isDestroyed) return@runOnUiThread
                        mostrarDialogoActualizacionApk(versionRemota, versionNombre, tamanoMb, urlDescarga)
                    }
                } finally {
                    conexion.disconnect()
                }
            } catch (e: Exception) {
                Log.d(TAG, "Comprobación de actualización APK omitida: ${e.message}")
            }
        }
    }

    private fun mostrarDialogoActualizacionApk(
        versionRemota: Long,
        versionNombre: String,
        tamanoMb: String,
        urlDescarga: String
    ) {
        val mensaje = if (tamanoMb.isNotEmpty()) {
            getString(R.string.actualizacion_desc, tamanoMb)
        } else {
            getString(R.string.actualizacion_desc_sin_tamano)
        }
        dialogoActivo?.dismiss()
        dialogoActivo = AlertDialog.Builder(this)
            .setTitle(getString(R.string.actualizacion_titulo, versionNombre))
            .setMessage(mensaje)
            .setPositiveButton(R.string.actualizacion_btn_ahora) { _, _ ->
                descargarArchivo(
                    url = urlDescarga,
                    userAgent = webView.settings.userAgentString,
                    contentDisposition = "attachment; filename=\"SistemaASIC.apk\"",
                    mimetype = "application/vnd.android.package-archive"
                )
            }
            .setNegativeButton(R.string.actualizacion_btn_luego) { _, _ ->
                prefs.edit().putLong(KEY_VERSION_OMITIDA, versionRemota).apply()
            }
            .show()
    }

    private fun mostrarError() {
        buscandoServidor = false
        btnReintentar.isEnabled = true
        swipeRefresh.isRefreshing = false
        txtErrorTitle.setText(R.string.sin_conexion_titulo)
        txtErrorDesc.setText(R.string.sin_conexion_desc)
        loadingLayout.visibility = View.GONE
        reconnectingBanner.visibility = View.GONE
        errorLayout.visibility = View.VISIBLE
        webView.visibility = View.GONE
    }
}
