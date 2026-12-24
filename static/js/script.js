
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

});
