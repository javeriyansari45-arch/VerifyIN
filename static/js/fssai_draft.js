document.addEventListener("DOMContentLoaded", function () {

    const currentDate = document.getElementById("currentDate");
    const copyButton = document.getElementById("copyButton");
    const printButton = document.getElementById("printButton");
    const downloadButton = document.getElementById("downloadButton");
    const copyIdButton = document.getElementById("copyIdButton");
    const complaintContent = document.getElementById("complaintContent");
    const toast = document.getElementById("toast");
    const toastMessage = document.getElementById("toastMessage");


    // =========================
    // CURRENT DATE
    // =========================

    if (currentDate) {

        const today = new Date();

        currentDate.textContent = today.toLocaleDateString(
            "en-IN",
            {
                day: "2-digit",
                month: "long",
                year: "numeric"
            }
        );

    }


    // =========================
    // SHOW TOAST
    // =========================

    function showToast(message) {

        toastMessage.textContent = message;

        toast.classList.add("show");

        setTimeout(function () {

            toast.classList.remove("show");

        }, 2500);

    }


    // =========================
    // COPY COMPLAINT DRAFT
    // =========================

    if (copyButton && complaintContent) {

        copyButton.addEventListener(
            "click",
            function () {

                const complaintText =
                    complaintContent.innerText;

                navigator.clipboard
                    .writeText(complaintText)
                    .then(function () {

                        showToast(
                            "Complaint draft copied successfully"
                        );

                    })
                    .catch(function () {

                        showToast(
                            "Unable to copy automatically"
                        );

                    });

            }
        );

    }


    // =========================
    // COPY COMPLAINT ID
    // =========================

    if (copyIdButton) {

        copyIdButton.addEventListener(
            "click",
            function () {

                const complaintId =
                    document.querySelector(
                        ".reference-card h2"
                    ).innerText;

                navigator.clipboard
                    .writeText(complaintId)
                    .then(function () {

                        showToast(
                            "Complaint ID copied"
                        );

                    });

            }
        );

    }


    // =========================
    // PRINT
    // =========================

    if (printButton) {

        printButton.addEventListener(
            "click",
            function () {

                window.print();

            }
        );

    }


    // =========================
    // DOWNLOAD AS TEXT FILE
    // =========================

    if (downloadButton && complaintContent) {

        downloadButton.addEventListener(
            "click",
            function () {

                const text =
                    complaintContent.innerText;

                const blob = new Blob(
                    [text],
                    {
                        type: "text/plain"
                    }
                );

                const url =
                    URL.createObjectURL(blob);

                const link =
                    document.createElement("a");

                link.href = url;

                link.download =
                    "FSSAI_Complaint_Draft.txt";

                document.body.appendChild(link);

                link.click();

                document.body.removeChild(link);

                URL.revokeObjectURL(url);

                showToast(
                    "Complaint draft downloaded"
                );

            }
        );

    }

});