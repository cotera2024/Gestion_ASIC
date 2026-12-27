function tocarTab(event, url, soundKey) {
    if (window.ASIC_Audio && soundKey) {
        try {
            window.ASIC_Audio.play(soundKey);
        } catch(e) {}
    }
    if (window.location.pathname === url) {
        event.preventDefault();
        return false;
    }
}
