document.addEventListener('DOMContentLoaded', function() {
    function playLoginSound() {
        if (window.ASIC_Audio && typeof window.ASIC_Audio.play === 'function') {
            window.ASIC_Audio.play('login').catch(function() {
                document.body.addEventListener('click', function() {
                    window.ASIC_Audio.play('login');
                }, { once: true });
            });
        } else {
            setTimeout(playLoginSound, 100);
        }
    }
    playLoginSound();
});
