# esto no se mete en diskcache solo se guarda en memoria durante la peticion pq si le quitas permisos a un supervisor o lo bloqueas tiene q cortarle el paso al instante
def nombres_de_grupos(usuario):
    nombres = getattr(usuario, "_nombres_grupos", None)
    if nombres is None:
        nombres = set(usuario.groups.values_list("name", flat=True))
        usuario._nombres_grupos = nombres
    return nombres
