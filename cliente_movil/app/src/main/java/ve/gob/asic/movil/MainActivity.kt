package ve.gob.asic.movil

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager
import android.print.PrintAttributes
import android.print.PrintManager
import android.util.Log
import android.view.View
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.SslErrorHandler
import android.webkit.WebView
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
import androidx.core.content.pm.PackageInfoCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import com.google.android.material.button.MaterialButton
import com.google.android.material.snackbar.Snackbar
import org.json.JSONObject
import java.net.URL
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

    private var currentServerUrl: String = ""
    private var plantelAnunciadoActual: DatosPlantel? = null

    private val reconnectHandler = Handler(Looper.getMainLooper())
    private var reconnectAttempts = 0
    private val maxReconnectAttempts = 3
    private var isConnectedOnce = false
    private var buscandoServidor = false
    private var actualizacionComprobada = false

    private val hiloRed: ExecutorService = Executors.newCachedThreadPool()

    private lateinit var puenteNativo: PuenteNativoASIC
    private lateinit var gestorDescargas: GestorDescargasWeb
    private lateinit var gestorWebView: GestorWebViewASIC

    private var dialogoActivo: AlertDialog? = null
    private var huellaEnConfirmacion: String? = null
    private val handlersPendientesConfirmacion = mutableListOf<SslErrorHandler>()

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
        gestorWebView.alResultadoSelectorArchivos(result)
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

    private fun configurarWebView() {
        gestorDescargas = GestorDescargasWeb(
            activity = this,
            webView = webView,
            hiloRed = hiloRed,
            obtenerHostServidor = { hostServidorActual() },
            alVibrar = { vibrarDispositivo(it) },
            codigoPermisoAlmacenamiento = PERMISSION_REQUEST_ALMACENAMIENTO
        )

        puenteNativo = PuenteNativoASIC(
            appContext = applicationContext,
            hiloRed = hiloRed,
            alImprimir = { runOnUiThread { imprimirPaginaActual() } },
            alVibrar = { vibrarDispositivo(it) },
            alHabilitarRecarga = { habilitada -> runOnUiThread { swipeRefresh.isEnabled = habilitada } },
            alMantenerPantalla = { activa ->
                runOnUiThread {
                    if (activa) {
                        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    } else {
                        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                    }
                }
            },
            alCompletarDescarga = { resultado ->
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    vibrarDispositivo(70L)
                    gestorDescargas.avisarDescargaCompleta(resultado)
                }
            },
            alFallarDescarga = {
                runOnUiThread {
                    if (isFinishing || isDestroyed) return@runOnUiThread
                    Snackbar.make(webView, R.string.descarga_fallida, Snackbar.LENGTH_LONG).show()
                }
            }
        )

        gestorWebView = GestorWebViewASIC(
            activity = this,
            webView = webView,
            progressBarCarga = progressBarCarga,
            hiloRed = hiloRed,
            fileChooserLauncher = fileChooserLauncher,
            obtenerHostServidor = { hostServidorActual() },
            obtenerPlantelAnunciado = { plantelAnunciadoActual },
            alLimpiarSesion = { limpiarSesionWebView() },
            alVibrar = { vibrarDispositivo(it) },
            alConfirmarNuevoCentro = { centro, clave, handler ->
                mostrarDialogoConfirmarNuevoCentro(centro, clave, handler)
            },
            alErrorSeguridad = { mostrarErrorSeguridad() },
            alFalloConexion = { manejarFalloConexion() },
            alServidorEnMantenimiento = { manejarServidorEnMantenimiento() },
            alPaginaCargada = {
                swipeRefresh.isRefreshing = false
                btnReintentar.isEnabled = true
                loadingLayout.visibility = View.GONE
                errorLayout.visibility = View.GONE
                reconnectingBanner.visibility = View.GONE
                webView.visibility = View.VISIBLE
                isConnectedOnce = true
                reconnectAttempts = 0
                verificarActualizacionApkSiCorresponde()
            },
            codigoPermisoAudio = PERMISSION_REQUEST_AUDIO,
            codigoPermisoUbicacion = PERMISSION_REQUEST_UBICACION
        )

        gestorWebView.configurar(puenteNativo, gestorDescargas)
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
                claveHoja?.let { gestorWebView.hojasVerificadas.add(it) }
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
        gestorWebView.hojasVerificadas.clear()
        try {
            val cm = CookieManager.getInstance()
            cm.removeAllCookies(null)
            cm.flush()
        } catch (_: Exception) {}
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
            PERMISSION_REQUEST_AUDIO -> gestorWebView.alResultadoPermisoAudio(grantResults)
            PERMISSION_REQUEST_ALMACENAMIENTO -> gestorDescargas.alResultadoPermisoAlmacenamiento(grantResults)
            PERMISSION_REQUEST_UBICACION -> gestorWebView.alResultadoPermisoUbicacion(grantResults)
        }
    }

    override fun onDestroy() {
        dialogoActivo?.dismiss()
        dialogoActivo = null
        reconnectHandler.removeCallbacksAndMessages(null)
        puenteNativo.cerrarStreamsPendientes()
        hiloRed.shutdownNow()
        gestorWebView.liberar()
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
            gestorWebView.hojasVerificadas.clear()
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
                gestorDescargas.descargarArchivo(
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
