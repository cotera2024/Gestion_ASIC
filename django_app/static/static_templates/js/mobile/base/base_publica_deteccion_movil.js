    (function() {
        var isMobile = (window.innerWidth <= 768) || /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i.test(navigator.userAgent);
        if (isMobile) {
            if (document.cookie.indexOf('is_mobile_device=1') === -1) {
                document.cookie = "is_mobile_device=1; path=/; max-age=31536000; SameSite=Lax";
            }
        } else if (window.innerWidth > 1024 && !/Android|iPhone|iPad/i.test(navigator.userAgent)) {
            if (document.cookie.indexOf('is_mobile_device=1') !== -1) {
                document.cookie = "is_mobile_device=0; path=/; max-age=31536000; SameSite=Lax";
                window.location.reload();
            }
        }
    })();
