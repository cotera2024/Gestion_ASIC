package ve.gob.asic.movil

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.util.Log
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.Socket

object RedLocalWifi {

    private const val TAG = "RedLocalWifi"

    @Volatile
    private var callbackRegistrado: ConnectivityManager.NetworkCallback? = null

    @Volatile
    private var redWifiActual: Network? = null

    fun vincularProcesoAWifi(context: Context) {
        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return

        amarrarWifiExistente(cm)

        if (callbackRegistrado != null) return

        val solicitud = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()

        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                redWifiActual = network
                try {
                    cm.bindProcessToNetwork(network)
                    Log.i(TAG, "Proceso vinculado a la red Wi-Fi local: $network")
                } catch (e: Exception) {
                    Log.w(TAG, "No se pudo vincular el proceso a la red Wi-Fi: ${e.message}")
                }
            }

            override fun onLost(network: Network) {
                if (redWifiActual == network) {
                    redWifiActual = null
                    try {
                        cm.bindProcessToNetwork(null)
                        Log.i(TAG, "Red Wi-Fi desconectada; amarre de red liberado")
                    } catch (ignored: Exception) {}
                }
            }
        }

        try {
            cm.registerNetworkCallback(solicitud, callback)
            callbackRegistrado = callback
        } catch (e: Exception) {
            Log.w(TAG, "Error registrando monitor de Wi-Fi: ${e.message}")
        }
    }

    fun asegurarAmarreWifi(context: Context): Boolean {
        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return false
        return amarrarWifiExistente(cm)
    }

    fun obtenerRedWifi(context: Context): Network? {
        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return redWifiActual

        try {
            val activa = cm.activeNetwork
            if (activa != null) {
                val caps = cm.getNetworkCapabilities(activa)
                if (caps?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true) {
                    redWifiActual = activa
                    return activa
                }
            }
        } catch (ignored: Exception) {}

        val enCache = redWifiActual
        if (enCache != null) {
            try {
                val caps = cm.getNetworkCapabilities(enCache)
                if (caps?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true) {
                    return enCache
                }
            } catch (ignored: Exception) {}
        }

        @Suppress("DEPRECATION")
        try {
            for (network in cm.allNetworks) {
                val caps = cm.getNetworkCapabilities(network) ?: continue
                if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                    redWifiActual = network
                    return network
                }
            }
        } catch (ignored: Exception) {}

        return null
    }

    fun obtenerIpv4YPrefijoWifi(context: Context): Pair<String, Int>? {
        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
        val redWifi = obtenerRedWifi(context)

        if (cm != null && redWifi != null) {
            try {
                val props = cm.getLinkProperties(redWifi)
                if (props != null) {
                    for (linkAddr in props.linkAddresses) {
                        val addr = linkAddr.address
                        if (addr is Inet4Address && !addr.isLoopbackAddress) {
                            val ip = addr.hostAddress ?: continue
                            if (DiscoveryService.esIpPrivadaValida(ip)) {
                                return Pair(ip, linkAddr.prefixLength)
                            }
                        }
                    }
                }
            } catch (e: Exception) {
                Log.w(TAG, "Error leyendo LinkProperties Wi-Fi: ${e.message}")
            }
        }

        try {
            val interfaces = NetworkInterface.getNetworkInterfaces()?.toList().orEmpty()
            val ordenadas = interfaces.sortedByDescending { iface ->
                val n = iface.name.lowercase()
                when {
                    n.startsWith("wlan") || n.startsWith("wifi") -> 3
                    n.startsWith("swlan") || n.startsWith("ap") -> 2
                    n.startsWith("eth") || n.startsWith("rndis") -> 1
                    else -> 0
                }
            }
            for (iface in ordenadas) {
                if (iface.isLoopback || !iface.isUp) continue
                for (ia in iface.interfaceAddresses) {
                    val addr = ia.address
                    if (addr is Inet4Address && !addr.isLoopbackAddress) {
                        val ip = addr.hostAddress ?: continue
                        if (DiscoveryService.esIpPrivadaValida(ip)) {
                            val prefix = ia.networkPrefixLength.toInt().coerceIn(8, 30)
                            return Pair(ip, prefix)
                        }
                    }
                }
            }
        } catch (ignored: Exception) {}

        return null
    }

    fun obtenerBroadcastWifi(context: Context): InetAddress? {
        val info = obtenerIpv4YPrefijoWifi(context) ?: return null
        return try {
            val partes = info.first.split(".").map { it.toInt() }
            if (partes.size != 4) return null
            val ipInt = (partes[0] shl 24) or (partes[1] shl 16) or (partes[2] shl 8) or partes[3]
            val prefijo = info.second.coerceIn(8, 30)
            val mascara = (-1) shl (32 - prefijo)
            val bcastInt = (ipInt and mascara) or mascara.inv()
            val bytes = byteArrayOf(
                ((bcastInt ushr 24) and 0xFF).toByte(),
                ((bcastInt ushr 16) and 0xFF).toByte(),
                ((bcastInt ushr 8) and 0xFF).toByte(),
                (bcastInt and 0xFF).toByte()
            )
            InetAddress.getByAddress(bytes)
        } catch (_: Exception) {
            null
        }
    }

    fun crearSocketTcpWifi(context: Context): Socket {
        val red = obtenerRedWifi(context)
        if (red != null) {
            try {
                return red.socketFactory.createSocket()
            } catch (ignored: Exception) {}
        }
        return Socket()
    }

    fun abrirConexionWifi(context: Context, url: java.net.URL): java.net.URLConnection {
        val red = obtenerRedWifi(context)
        if (red != null) {
            try {
                return red.openConnection(url)
            } catch (ignored: Exception) {}
        }
        return url.openConnection()
    }

    fun vincularDatagramaWifi(context: Context, socket: DatagramSocket) {
        val red = obtenerRedWifi(context) ?: return
        try {
            red.bindSocket(socket)
        } catch (e: Exception) {
            Log.w(TAG, "No se pudo amarrar socket UDP a Wi-Fi: ${e.message}")
        }
    }

    private fun amarrarWifiExistente(cm: ConnectivityManager): Boolean {
        val red = obtenerRedWifiConCm(cm) ?: return false
        return try {
            redWifiActual = red
            cm.bindProcessToNetwork(red)
            true
        } catch (e: Exception) {
            Log.w(TAG, "Error amarrando proceso a Wi-Fi: ${e.message}")
            false
        }
    }

    private fun obtenerRedWifiConCm(cm: ConnectivityManager): Network? {
        try {
            val activa = cm.activeNetwork
            if (activa != null && cm.getNetworkCapabilities(activa)?.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) == true) {
                return activa
            }
        } catch (ignored: Exception) {}
        @Suppress("DEPRECATION")
        try {
            for (network in cm.allNetworks) {
                val caps = cm.getNetworkCapabilities(network) ?: continue
                if (caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)) {
                    return network
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "Error inspeccionando redes activas: ${e.message}")
        }
        return redWifiActual
    }

    fun liberar(context: Context) {
        val cm = context.applicationContext.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
            ?: return
        callbackRegistrado?.let {
            try {
                cm.unregisterNetworkCallback(it)
            } catch (ignored: Exception) {}
        }
        callbackRegistrado = null
        redWifiActual = null
        try {
            cm.bindProcessToNetwork(null)
        } catch (ignored: Exception) {}
    }
}
