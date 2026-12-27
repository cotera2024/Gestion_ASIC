from diskcache import DjangoCache


# django cierra la cache en cada peticion pero reabrir 8 shards sqlite a cada rato cuesta mas q leer el dato asi q la deje abierta pa q no abra a cada momento ya q cuando alguien entra pasa a llenar expedientes o cosas asi entre pantallas y es obvio q van a guardar algo y si no ps no importa se gana mas de lo q se pierde
class CacheDeConexionAbierta(DjangoCache):

    def close(self, **kwargs):
        pass
