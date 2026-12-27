    document.addEventListener("DOMContentLoaded", function() {
        var fileInp = document.getElementById('backupFileInput');
        if (fileInp) {
            fileInp.addEventListener('change', function() {
                if (this.files && this.files[0]) {
                    var f = this.files[0];
                    var sz = (f.size / (1024 * 1024)).toFixed(2) + ' MB';
                    var lblName = document.getElementById('fileSelectedName');
                    var lblInfo = document.getElementById('fileSelectedInfo');
                    if (lblName) lblName.textContent = f.name;
                    if (lblInfo) lblInfo.textContent = 'Tamaño: ' + sz + ' | Listo para restaurar';
                }
            });
        }
    });
