// Переключение стиля для слабовидящих и сохранение выбора в localStorage

(function () {
    var KEY = "linguapro_access";
    var btn = document.getElementById("toggle-access");
    var styleEl = document.getElementById("access-style");

    if (!btn || !styleEl) {
        return;
    }

    function applyAccess(enabled) {
        styleEl.disabled = !enabled;
        btn.setAttribute("aria-pressed", String(enabled));
        btn.textContent = enabled ? "✖ Обычный вид" : "👁 Для слабовидящих";
    }

    // Восстановить выбор из localStorage
    var saved = localStorage.getItem(KEY);
    if (saved === "1") {
        applyAccess(true);
    }

    btn.addEventListener("click", function () {
        var nowEnabled = !styleEl.disabled;
        applyAccess(!nowEnabled);
        localStorage.setItem(KEY, !nowEnabled ? "1" : "0");
    });
})();
