function mostrarNombreArchivo(input) {
    const lbl = document.getElementById('fileLabel');
    if (!lbl || !input.files || !input.files[0]) return;

    // El nombre del archivo viene del equipo del usuario: se inserta como texto plano para evitar XSS en DOM.
    const contenedor = document.createElement('span');
    contenedor.className = 'text-success font-weight-bold';
    contenedor.style.fontSize = '0.95rem';

    const icono = document.createElement('i');
    icono.className = 'fas fa-check-circle mr-1';
    contenedor.appendChild(icono);
    contenedor.appendChild(document.createTextNode(' ' + input.files[0].name + ' cargado correctamente'));

    lbl.replaceChildren(contenedor);
}
