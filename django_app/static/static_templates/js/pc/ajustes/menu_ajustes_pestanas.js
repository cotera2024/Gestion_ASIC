window.switchSupremoTab = function(tab) {
    var btnPers = document.getElementById('btnOptPersonalizacion');
    var btnSist = document.getElementById('btnOptSistema');
    var grupoPers = document.getElementById('grupoPersonalizacion');
    var grupoSist = document.getElementById('grupoSistema');

    if (tab === 'personalizacion') {
        if (btnPers) btnPers.classList.add('active');
        if (btnSist) btnSist.classList.remove('active');
        if (grupoSist) grupoSist.style.display = 'none';
        if (grupoPers) grupoPers.style.display = 'grid';
    } else {
        if (btnSist) btnSist.classList.add('active');
        if (btnPers) btnPers.classList.remove('active');
        if (grupoPers) grupoPers.style.display = 'none';
        if (grupoSist) grupoSist.style.display = 'grid';
    }
};
