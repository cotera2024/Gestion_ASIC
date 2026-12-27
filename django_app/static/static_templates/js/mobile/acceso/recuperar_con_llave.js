function mostrarNombreArchivoMob(input) {
    const lbl = document.getElementById('fileLabelMob');
    if (input.files && input.files[0]) {
        lbl.innerHTML = '<span class="text-success font-weight-bold" style="font-size: 0.85rem;"><i class="fas fa-check-circle mr-1"></i> ' + input.files[0].name + ' cargado</span>';
    }
}
