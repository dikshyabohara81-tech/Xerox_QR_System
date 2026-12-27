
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

});
