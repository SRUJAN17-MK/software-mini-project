
document.addEventListener("DOMContentLoaded", function () {

    // Automatically hide flash messages
    const alerts = document.querySelectorAll(".alert");

    alerts.forEach(function (alert) {
        setTimeout(function () {
            alert.style.opacity = "0";
            setTimeout(function () {
                alert.remove();
            }, 500);
        }, 3500);
    });

    // Set today's date in attendance form
    const dateInput = document.querySelector('input[name="date"]');

    if (dateInput) {
        dateInput.value = new Date().toISOString().split("T")[0];
    }

});
