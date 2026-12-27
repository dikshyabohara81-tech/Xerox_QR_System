
document.addEventListener("DOMContentLoaded", function () {

    const fileInput = document.getElementById("document");

    if (fileInput) {
        fileInput.addEventListener("change", function () {

            const file = this.files[0];

            if (!file) return;

            if (!file.name.toLowerCase().endsWith(".pdf")) {
                alert("Please select a PDF file.");
                this.value = "";
                return;
            }

            if (file.size > 15 * 1024 * 1024) {
                alert("File size must be below 15 MB.");
                this.value = "";
                return;
            }

            console.log("Selected document:", file.name);
        });
    }

    const paymentOptions = document.querySelectorAll(".payment-option");

    paymentOptions.forEach(function (option) {
        option.addEventListener("click", function () {
            paymentOptions.forEach(function (item) {
                item.classList.remove("active");
                item.setAttribute("aria-selected", "false");
            });

            option.classList.add("active");
            option.setAttribute("aria-selected", "true");

            document.querySelectorAll(".payment-panel").forEach(function (panel) {
                panel.classList.add("d-none");
            });

            document.getElementById(option.dataset.target).classList.remove("d-none");
        });
    });

    const appLinks = document.querySelectorAll(".app-specific-upi");
    const platformHelp = document.getElementById("upi-platform-help");
    const isAndroid = /Android/i.test(navigator.userAgent);
    const isIOS = /iPhone|iPad|iPod/i.test(navigator.userAgent)
        || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);

    if (platformHelp) {
        if (isAndroid) {
            appLinks.forEach(function (link) {
                link.href = link.dataset.androidHref;
            });
            platformHelp.textContent =
                "Choose an app to open it directly. If it is unavailable, your phone will offer another UPI app.";
        } else if (isIOS) {
            appLinks.forEach(function (link) {
                link.hidden = true;
            });
            platformHelp.textContent =
                "On iPhone, open your UPI app and scan the QR, or try your default UPI app below.";
        } else {
            appLinks.forEach(function (link) {
                link.hidden = true;
            });
            platformHelp.textContent =
                "Open the payment QR with a UPI app on your phone.";
        }
    }

});
