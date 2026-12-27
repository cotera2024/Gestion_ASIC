from django.contrib.auth.hashers import Argon2PasswordHasher


class Argon2ModeradoPasswordHasher(Argon2PasswordHasher):
    # argon2 es mas seguro pero en pcs con poca ram como las canaimas de 2gb se baja a 19mb pa q no trabe el login y asi combina bien con el modo optimo
    time_cost = 2
    memory_cost = 19456
    parallelism = 1
