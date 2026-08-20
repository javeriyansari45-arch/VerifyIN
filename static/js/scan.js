document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       PAGE ENTER ANIMATION
    ===================================================== */

    requestAnimationFrame(function () {
        document.body.classList.add("page-loaded");
    });


    /* =====================================================
       PAGE TRANSITION
       HOME <-> SCAN
    ===================================================== */

    function navigateWithTransition(url) {

        if (!url) {
            return;
        }

        if (document.body.classList.contains("page-exit")) {
            return;
        }

        document.body.classList.add("page-exit");

        setTimeout(function () {
            window.location.href = url;
        }, 450);
    }


    /* =====================================================
       MOBILE SIDEBAR
       Supports same selectors as HOME
    ===================================================== */

    const menuButton =
        document.querySelector(".mobile-menu-button") ||
        document.getElementById("mobileMenuBtn");

    const sidebar =
        document.querySelector(".sidebar") ||
        document.getElementById("sidebar");


    if (menuButton && sidebar) {

        menuButton.addEventListener(
            "click",
            function (event) {

                event.preventDefault();
                event.stopPropagation();

                sidebar.classList.toggle("open");

            }
        );

    }


    /* =====================================================
       CLOSE SIDEBAR OUTSIDE
    ===================================================== */

    document.addEventListener(
        "click",
        function (event) {

            if (!sidebar || !menuButton) {
                return;
            }

            if (
                sidebar.classList.contains("open") &&
                !sidebar.contains(event.target) &&
                !menuButton.contains(event.target)
            ) {

                sidebar.classList.remove("open");

            }

        }
    );


    /* =====================================================
       CLOSE SIDEBAR AFTER NAVIGATION
    ===================================================== */

    const navItems =
        document.querySelectorAll(".nav-item");

    navItems.forEach(function (item) {

        item.addEventListener(
            "click",
            function () {

                if (sidebar) {
                    sidebar.classList.remove("open");
                }

            }
        );

    });


    /* =====================================================
       GLOBAL SEARCH
    ===================================================== */

    const searchInput =
        document.querySelector(".global-search input") ||
        document.getElementById("globalSearch");


    if (searchInput) {

        searchInput.addEventListener(
            "input",
            function () {

                const query =
                    searchInput.value
                        .trim()
                        .toLowerCase();


                const ingredients =
                    document.querySelectorAll(".ingredient");

                ingredients.forEach(
                    function (ingredient) {

                        const text =
                            ingredient.textContent
                                .toLowerCase();

                        ingredient.style.display =
                            text.includes(query)
                                ? ""
                                : "none";

                    }
                );


                const scanItems =
                    document.querySelectorAll(".scan-item");

                scanItems.forEach(
                    function (item) {

                        const text =
                            item.textContent
                                .toLowerCase();

                        item.style.display =
                            text.includes(query)
                                ? ""
                                : "none";

                    }
                );

            }
        );

    }


    /* =====================================================
       PRODUCT IMAGE THUMBNAILS
    ===================================================== */

    const mainImage =
        document.getElementById("productImage");

    const thumbnails =
        document.querySelectorAll(".thumbnail");


    thumbnails.forEach(function (thumbnail) {

        thumbnail.addEventListener(
            "click",
            function () {

                const thumbnailImage =
                    thumbnail.querySelector("img");


                if (
                    !thumbnailImage ||
                    !mainImage
                ) {
                    return;
                }


                mainImage.style.opacity = "0";


                setTimeout(function () {

                    mainImage.src =
                        thumbnailImage.src;

                    mainImage.style.opacity = "1";

                }, 100);


                thumbnails.forEach(function (item) {

                    item.classList.remove("active");

                });


                thumbnail.classList.add("active");

            }
        );

    });


    /* =====================================================
       RETAKE BUTTON
    ===================================================== */

    const retakeBtn =
        document.getElementById("retakeBtn");


    if (retakeBtn) {

        retakeBtn.addEventListener(
            "click",
            function (event) {

                event.preventDefault();


                let destination =
                    retakeBtn.getAttribute("href");


                if (
                    !destination ||
                    destination === "#"
                ) {

                    destination = "/scan";

                }


                navigateWithTransition(
                    destination
                );

            }
        );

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
            function (event) {

                event.preventDefault();

                event.stopPropagation();

                openReportModal();

            }
        );

    }


    if (modalClose) {

        modalClose.addEventListener(
            "click",
            function (event) {

                event.preventDefault();

                closeReportModal();

            }
        );

    }


    if (modalOverlay) {

        modalOverlay.addEventListener(
            "click",
            function () {

                closeReportModal();

            }
        );

    }


    document.addEventListener(
        "keydown",
        function (event) {

            if (event.key === "Escape") {

                closeReportModal();

            }

        }
    );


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


                submitReport.disabled = true;

                submitReport.textContent =
                    "Submitting...";


                setTimeout(function () {

                    alert(
                        "Thank you. Your report has been submitted."
                    );


                    submitReport.disabled =
                        false;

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


    if (
        scoreElement &&
        scoreProgress
    ) {

        const score =
            parseInt(
                scoreElement.textContent.trim()
            ) || 0;


        const maxLength = 141;


        const progress =
            (score / 100) * maxLength;


        scoreProgress.style.strokeDasharray =
            `0 ${maxLength}`;


        requestAnimationFrame(function () {

            setTimeout(function () {

                scoreProgress.style.strokeDasharray =
                    `${progress} ${maxLength}`;

            }, 150);

        });

    }


    /* =====================================================
       ISSUE ITEMS
    ===================================================== */

    const issueItems =
        document.querySelectorAll(".issue-item");


    issueItems.forEach(function (item) {

        item.addEventListener(
            "click",
            function () {

                issueItems.forEach(
                    function (otherItem) {

                        otherItem.classList.remove(
                            "selected"
                        );

                    }
                );


                item.classList.add("selected");

            }
        );

    });


    /* =====================================================
       VIEW DETAILS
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
       NOTIFICATION
    ===================================================== */

    const notificationButton =
        document.querySelector(".notification-button");


    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            function () {

                notificationButton.classList.toggle(
                    "active"
                );


                const dot =
                    document.querySelector(
                        ".notification-dot"
                    );


                if (dot) {

                    dot.style.display =
                        "none";

                }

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
            function (event) {

                event.preventDefault();


                let destination =
                    mobileScanButton.getAttribute(
                        "href"
                    );


                if (
                    !destination ||
                    destination === "#"
                ) {

                    destination = "/scan";

                }


                navigateWithTransition(
                    destination
                );

            }
        );

    }


    /* =====================================================
       INTERNAL PAGE NAVIGATION
       SAME AS HOME
    ===================================================== */

    const pageLinks =
        document.querySelectorAll("a[href]");


    pageLinks.forEach(function (link) {

        link.addEventListener(
            "click",
            function (event) {

                const href =
                    link.getAttribute("href");


                /* Empty links */

                if (
                    !href ||
                    href === "#" ||
                    href === "javascript:void(0)"
                ) {
                    return;
                }


                /* Anchor links */

                if (href.startsWith("#")) {
                    return;
                }


                /* External links */

                if (
                    href.startsWith("http://") ||
                    href.startsWith("https://") ||
                    href.startsWith("//")
                ) {
                    return;
                }


                /* Downloads */

                if (
                    link.hasAttribute("download")
                ) {
                    return;
                }


                /* New tabs */

                if (
                    link.target &&
                    link.target !== "_self"
                ) {
                    return;
                }


                /* Modifier clicks */

                if (
                    event.ctrlKey ||
                    event.metaKey ||
                    event.shiftKey ||
                    event.altKey ||
                    event.button !== 0
                ) {
                    return;
                }


                /* Modal controls */

                if (
                    link.closest("#reportModal")
                ) {
                    return;
                }


                event.preventDefault();


                /* Close sidebar */

                if (sidebar) {

                    sidebar.classList.remove(
                        "open"
                    );

                }


                /* Navigate */

                navigateWithTransition(
                    link.href
                );

            }
        );

    });


    /* =====================================================
       WINDOW RESIZE
    ===================================================== */

    window.addEventListener(
        "resize",
        function () {

            if (
                window.innerWidth > 768 &&
                sidebar
            ) {

                sidebar.classList.remove(
                    "open"
                );

            }

        }
    );


    /* =====================================================
       IMAGE ERROR HANDLING
    ===================================================== */

    const images =
        document.querySelectorAll("img");


    images.forEach(function (image) {

        image.addEventListener(
            "error",
            function () {

                console.warn(
                    "Image could not be loaded:",
                    image.src
                );

                image.style.opacity = "0.25";

            }
        );

    });


    /* =====================================================
       BACK / FORWARD CACHE FIX
    ===================================================== */

    window.addEventListener(
        "pageshow",
        function (event) {

            if (event.persisted) {

                document.body.classList.remove(
                    "page-exit"
                );

                document.body.classList.add(
                    "page-loaded"
                );

            }

        }
    );


    console.log(
        "VerifyIN scan page JavaScript loaded successfully."
    );

});