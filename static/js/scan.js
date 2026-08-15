document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       MOBILE SIDEBAR
    ===================================================== */

    const mobileMenuBtn = document.getElementById("mobileMenuBtn");
    const sidebar = document.getElementById("sidebar");

    if (mobileMenuBtn && sidebar) {

        mobileMenuBtn.addEventListener("click", function () {
            sidebar.classList.toggle("open");
        });

    }


    /* =====================================================
       CLOSE SIDEBAR WHEN NAV ITEM IS CLICKED
    ===================================================== */

    const navItems = document.querySelectorAll(".nav-item");

    navItems.forEach(function (item) {

        item.addEventListener("click", function () {

            if (window.innerWidth <= 768 && sidebar) {
                sidebar.classList.remove("open");
            }

        });

    });


    /* =====================================================
       GLOBAL SEARCH
    ===================================================== */

    const searchInput = document.getElementById("globalSearch");

    if (searchInput) {

        searchInput.addEventListener("input", function () {

            const query = searchInput.value
                .trim()
                .toLowerCase();

            const ingredients = document.querySelectorAll(
                ".ingredient"
            );

            ingredients.forEach(function (ingredient) {

                const text = ingredient.textContent
                    .toLowerCase();

                if (text.includes(query)) {
                    ingredient.style.display = "";
                } else {
                    ingredient.style.display = "none";
                }

            });

        });

    }


    /* =====================================================
       PRODUCT IMAGE THUMBNAILS
    ===================================================== */

    const mainImage =
        document.getElementById("productImage");

    const thumbnails =
        document.querySelectorAll(".thumbnail");

    thumbnails.forEach(function (thumbnail) {

        thumbnail.addEventListener("click", function () {

            const thumbnailImage =
                thumbnail.querySelector("img");

            if (!thumbnailImage || !mainImage) {
                return;
            }

            mainImage.src = thumbnailImage.src;

            thumbnails.forEach(function (item) {
                item.classList.remove("active");
            });

            thumbnail.classList.add("active");

        });

    });


    /* =====================================================
       RETAKE BUTTON
    ===================================================== */

    const retakeBtn =
        document.getElementById("retakeBtn");

    if (retakeBtn) {

        retakeBtn.addEventListener("click", function () {

            window.location.href =
                "{{ url_for('scan') }}";

        });

    }


    /* =====================================================
       REPORT MODAL
    ===================================================== */

    const reportBtn =
        document.getElementById("reportProductBtn");

    const reportModal =
        document.getElementById("reportModal");

    const modalOverlay =
        document.getElementById("modalOverlay");

    const modalClose =
        document.getElementById("modalClose");


    function openReportModal() {

        if (!reportModal) {
            return;
        }

        reportModal.classList.add("active");

        document.body.classList.add("modal-open");

    }


    function closeReportModal() {

        if (!reportModal) {
            return;
        }

        reportModal.classList.remove("active");

        document.body.classList.remove("modal-open");

    }


    if (reportBtn) {

        reportBtn.addEventListener(
            "click",
            openReportModal
        );

    }


    if (modalClose) {

        modalClose.addEventListener(
            "click",
            closeReportModal
        );

    }


    if (modalOverlay) {

        modalOverlay.addEventListener(
            "click",
            closeReportModal
        );

    }


    /* =====================================================
       ESC KEY CLOSE MODAL
    ===================================================== */

    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {
            closeReportModal();
        }

    });


    /* =====================================================
       REPORT FORM
    ===================================================== */

    const submitReport =
        document.getElementById("submitReport");

    const reportReason =
        document.getElementById("reportReason");

    const reportDetails =
        document.getElementById("reportDetails");


    if (submitReport) {

        submitReport.addEventListener(
            "click",
            function () {

                const reason =
                    reportReason
                        ? reportReason.value.trim()
                        : "";

                const details =
                    reportDetails
                        ? reportDetails.value.trim()
                        : "";


                if (!reason) {

                    alert(
                        "Please select a reason for reporting."
                    );

                    return;

                }


                /*
                   This currently only gives a frontend
                   confirmation.

                   Later we can connect this button
                   to your Flask complaint route.
                */

                submitReport.disabled = true;

                submitReport.textContent =
                    "Submitting...";


                setTimeout(function () {

                    alert(
                        "Thank you. Your report has been submitted."
                    );

                    submitReport.disabled = false;

                    submitReport.textContent =
                        "Submit Report";

                    if (reportReason) {
                        reportReason.value = "";
                    }

                    if (reportDetails) {
                        reportDetails.value = "";
                    }

                    closeReportModal();

                }, 700);

            }
        );

    }


    /* =====================================================
       SAFETY SCORE ANIMATION
    ===================================================== */

    const scoreElement =
        document.getElementById("safetyScore");

    const scoreProgress =
        document.getElementById("scoreProgress");


    if (scoreElement && scoreProgress) {

        const score =
            parseInt(
                scoreElement.textContent.trim()
            ) || 0;


        /*
           The SVG arc length is approximately 141.
           We use stroke-dasharray to create the
           progress effect.
        */

        const maxLength = 141;

        const progress =
            (score / 100) * maxLength;


        scoreProgress.style.strokeDasharray =
            `${progress} ${maxLength}`;

    }


    /* =====================================================
       ISSUE ITEMS
    ===================================================== */

    const issueItems =
        document.querySelectorAll(".issue-item");

    issueItems.forEach(function (item) {

        item.addEventListener("click", function () {

            issueItems.forEach(function (otherItem) {

                otherItem.classList.remove(
                    "selected"
                );

            });

            item.classList.add("selected");

        });

    });


    /* =====================================================
       VIEW DETAILS BUTTON
    ===================================================== */

    const viewDetailsBtn =
        document.getElementById("viewDetailsBtn");

    if (viewDetailsBtn) {

        viewDetailsBtn.addEventListener(
            "click",
            function () {

                const wrongCard =
                    document.querySelector(".wrong-card");

                if (wrongCard) {

                    wrongCard.scrollIntoView({
                        behavior: "smooth",
                        block: "center"
                    });

                }

            }
        );

    }


    /* =====================================================
       NOTIFICATION BUTTON
    ===================================================== */

    const notificationButton =
        document.querySelector(
            ".notification-button"
        );

    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            function () {

                notificationButton.classList.toggle(
                    "active"
                );

            }
        );

    }


    /* =====================================================
       MOBILE SCAN BUTTON
    ===================================================== */

    const mobileScanButton =
        document.getElementById(
            "mobileScanButton"
        );

    if (mobileScanButton) {

        mobileScanButton.addEventListener(
            "click",
            function () {

                window.location.href =
                    "{{ url_for('scan') }}";

            }
        );

    }


    /* =====================================================
       WINDOW RESIZE
    ===================================================== */

    window.addEventListener("resize", function () {

        if (
            window.innerWidth > 768 &&
            sidebar
        ) {

            sidebar.classList.remove("open");

        }

    });


    /* =====================================================
       INITIALIZATION
    ===================================================== */

    console.log(
        "VerifyIN scan page JavaScript loaded successfully."
    );

});
document.addEventListener("DOMContentLoaded", () => {

    document.body.classList.add("page-loaded");

    document.querySelectorAll("a").forEach(link => {

        const href = link.getAttribute("href");

        if (
            href &&
            !href.startsWith("#") &&
            !href.startsWith("http") &&
            !link.hasAttribute("target")
        ) {

            link.addEventListener("click", function (event) {

                event.preventDefault();

                document.body.classList.add("page-exit");

                setTimeout(() => {
                    window.location.href = href;
                }, 350);

            });

        }

    });

});