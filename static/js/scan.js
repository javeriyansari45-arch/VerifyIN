document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       PAGE ENTER ANIMATION
    ===================================================== */

    requestAnimationFrame(function () {
        document.body.classList.add("page-loaded");
    });


    /* =====================================================
       PAGE TRANSITION
    ===================================================== */

    function navigateWithTransition(url) {

        if (!url) {
            return;
        }

        if (
            document.body.classList.contains(
                "page-exit"
            )
        ) {
            return;
        }

        document.body.classList.add(
            "page-exit"
        );


        setTimeout(function () {

            window.location.href =
                url;

        }, 450);

    }


    /* =====================================================
       MOBILE SIDEBAR
    ===================================================== */

    const mobileMenuBtn =
        document.getElementById(
            "mobileMenuBtn"
        );

    const sidebar =
        document.getElementById(
            "sidebar"
        );


    if (
        mobileMenuBtn &&
        sidebar
    ) {

        mobileMenuBtn.addEventListener(
            "click",
            function (event) {

                event.stopPropagation();

                sidebar.classList.toggle(
                    "open"
                );

            }
        );

    }


    /* =====================================================
       CLOSE SIDEBAR OUTSIDE
    ===================================================== */

    document.addEventListener(
        "click",
        function (event) {

            if (
                !sidebar ||
                !mobileMenuBtn
            ) {
                return;
            }


            if (
                sidebar.classList.contains("open") &&
                !sidebar.contains(event.target) &&
                !mobileMenuBtn.contains(event.target)
            ) {

                sidebar.classList.remove(
                    "open"
                );

            }

        }
    );


    /* =====================================================
       CLOSE SIDEBAR WHEN NAV ITEM CLICKED
    ===================================================== */

    const navItems =
        document.querySelectorAll(
            ".nav-item"
        );


    navItems.forEach(
        function (item) {

            item.addEventListener(
                "click",
                function () {

                    if (
                        window.innerWidth <= 768 &&
                        sidebar
                    ) {

                        sidebar.classList.remove(
                            "open"
                        );

                    }

                }
            );

        }
    );


    /* =====================================================
       GLOBAL SEARCH
    ===================================================== */

    const searchInput =
        document.getElementById(
            "globalSearch"
        );


    if (searchInput) {

        searchInput.addEventListener(
            "input",
            function () {

                const query =
                    searchInput.value
                        .trim()
                        .toLowerCase();


                const ingredients =
                    document.querySelectorAll(
                        ".ingredient"
                    );


                ingredients.forEach(
                    function (ingredient) {

                        const text =
                            ingredient.textContent
                                .toLowerCase();


                        if (
                            text.includes(query)
                        ) {

                            ingredient.style.display =
                                "";

                        } else {

                            ingredient.style.display =
                                "none";

                        }

                    }
                );

            }
        );

    }


    /* =====================================================
       PRODUCT IMAGE THUMBNAILS
    ===================================================== */

    const mainImage =
        document.getElementById(
            "productImage"
        );


    const thumbnails =
        document.querySelectorAll(
            ".thumbnail"
        );


    thumbnails.forEach(
        function (thumbnail) {

            thumbnail.addEventListener(
                "click",
                function () {

                    const thumbnailImage =
                        thumbnail.querySelector(
                            "img"
                        );


                    if (
                        !thumbnailImage ||
                        !mainImage
                    ) {
                        return;
                    }


                    mainImage.style.opacity =
                        "0";


                    setTimeout(
                        function () {

                            mainImage.src =
                                thumbnailImage.src;

                            mainImage.style.opacity =
                                "1";

                        },
                        100
                    );


                    thumbnails.forEach(
                        function (item) {

                            item.classList.remove(
                                "active"
                            );

                        }
                    );


                    thumbnail.classList.add(
                        "active"
                    );

                }
            );

        }
    );


    /* =====================================================
       RETAKE BUTTON
    ===================================================== */

    const retakeBtn =
        document.getElementById(
            "retakeBtn"
        );


    if (retakeBtn) {

        retakeBtn.addEventListener(
            "click",
            function (event) {

                event.preventDefault();


                /*
                   If retakeBtn is an <a>,
                   use its href.

                   If it is a button,
                   find the scan URL from
                   another scan link.
                */

                let destination =
                    retakeBtn.getAttribute(
                        "href"
                    );


                if (
                    !destination ||
                    destination === "#"
                ) {

                    const scanLink =
                        document.querySelector(
                            'a[href*="/scan"]'
                        );


                    if (scanLink) {

                        destination =
                            scanLink.href;

                    } else {

                        destination =
                            "/scan";

                    }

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
        document.getElementById(
            "reportProductBtn"
        );


    const reportModal =
        document.getElementById(
            "reportModal"
        );


    const modalOverlay =
        document.getElementById(
            "modalOverlay"
        );


    const modalClose =
        document.getElementById(
            "modalClose"
        );


    /* =====================================================
       OPEN MODAL
    ===================================================== */

    function openReportModal() {

        if (!reportModal) {
            return;
        }


        reportModal.classList.add(
            "active"
        );


        document.body.classList.add(
            "modal-open"
        );

    }


    /* =====================================================
       CLOSE MODAL
    ===================================================== */

    function closeReportModal() {

        if (!reportModal) {
            return;
        }


        reportModal.classList.remove(
            "active"
        );


        document.body.classList.remove(
            "modal-open"
        );

    }


    /* =====================================================
       REPORT BUTTON
    ===================================================== */

    if (reportBtn) {

        reportBtn.addEventListener(
            "click",
            function (event) {

                event.preventDefault();

                openReportModal();

            }
        );

    }


    /* =====================================================
       CLOSE MODAL BUTTON
    ===================================================== */

    if (modalClose) {

        modalClose.addEventListener(
            "click",
            function () {

                closeReportModal();

            }
        );

    }


    /* =====================================================
       CLICK OUTSIDE MODAL
    ===================================================== */

    if (modalOverlay) {

        modalOverlay.addEventListener(
            "click",
            function () {

                closeReportModal();

            }
        );

    }


    /* =====================================================
       ESC CLOSE MODAL
    ===================================================== */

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
        document.getElementById(
            "submitReport"
        );


    const reportReason =
        document.getElementById(
            "reportReason"
        );


    const reportDetails =
        document.getElementById(
            "reportDetails"
        );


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


                submitReport.disabled =
                    true;


                submitReport.textContent =
                    "Submitting...";


                setTimeout(
                    function () {

                        alert(
                            "Thank you. Your report has been submitted."
                        );


                        submitReport.disabled =
                            false;


                        submitReport.textContent =
                            "Submit Report";


                        if (reportReason) {

                            reportReason.value =
                                "";

                        }


                        if (reportDetails) {

                            reportDetails.value =
                                "";

                        }


                        closeReportModal();

                    },
                    700
                );

            }
        );

    }


    /* =====================================================
       SAFETY SCORE ANIMATION
    ===================================================== */

    const scoreElement =
        document.getElementById(
            "safetyScore"
        );


    const scoreProgress =
        document.getElementById(
            "scoreProgress"
        );


    if (
        scoreElement &&
        scoreProgress
    ) {

        const score =
            parseInt(
                scoreElement.textContent.trim()
            ) || 0;


        const maxLength =
            141;


        const progress =
            (score / 100) *
            maxLength;


        /*
           Start at zero.
           Then animate to actual score.
        */

        scoreProgress.style.strokeDasharray =
            `0 ${maxLength}`;


        requestAnimationFrame(
            function () {

                setTimeout(
                    function () {

                        scoreProgress.style.strokeDasharray =
                            `${progress} ${maxLength}`;

                    },
                    150
                );

            }
        );

    }


    /* =====================================================
       ISSUE ITEMS
    ===================================================== */

    const issueItems =
        document.querySelectorAll(
            ".issue-item"
        );


    issueItems.forEach(
        function (item) {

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


                    item.classList.add(
                        "selected"
                    );

                }
            );

        }
    );


    /* =====================================================
       VIEW DETAILS BUTTON
    ===================================================== */

    const viewDetailsBtn =
        document.getElementById(
            "viewDetailsBtn"
        );


    if (viewDetailsBtn) {

        viewDetailsBtn.addEventListener(
            "click",
            function () {

                const wrongCard =
                    document.querySelector(
                        ".wrong-card"
                    );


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

                    destination =
                        "/scan";

                }


                navigateWithTransition(
                    destination
                );

            }
        );

    }


    /* =====================================================
       INTERNAL PAGE NAVIGATION
       SCAN → HOME / OTHER PAGE
    ===================================================== */

    const pageLinks =
        document.querySelectorAll(
            "a[href]"
        );


    pageLinks.forEach(
        function (link) {

            link.addEventListener(
                "click",
                function (event) {

                    const href =
                        link.getAttribute(
                            "href"
                        );


                    /* Ignore empty links */

                    if (
                        !href ||
                        href === "#" ||
                        href === "javascript:void(0)"
                    ) {
                        return;
                    }


                    /* Ignore anchor links */

                    if (
                        href.startsWith("#")
                    ) {
                        return;
                    }


                    /* Ignore external links */

                    if (
                        href.startsWith("http://") ||
                        href.startsWith("https://") ||
                        href.startsWith("//")
                    ) {
                        return;
                    }


                    /* Ignore downloads */

                    if (
                        link.hasAttribute(
                            "download"
                        )
                    ) {
                        return;
                    }


                    /* Ignore new tabs */

                    if (
                        link.target &&
                        link.target !== "_self"
                    ) {
                        return;
                    }


                    /* Allow Ctrl/Cmd/Shift click */

                    if (
                        event.ctrlKey ||
                        event.metaKey ||
                        event.shiftKey ||
                        event.altKey ||
                        event.button !== 0
                    ) {
                        return;
                    }


                    /*
                       Don't transition
                       modal controls.
                    */

                    if (
                        link.closest(
                            "#reportModal"
                        )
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


                    navigateWithTransition(
                        link.href
                    );

                }
            );

        }
    );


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
        document.querySelectorAll(
            "img"
        );


    images.forEach(
        function (image) {

            image.addEventListener(
                "error",
                function () {

                    console.warn(
                        "Image could not be loaded:",
                        image.src
                    );


                    image.style.opacity =
                        "0.25";

                }
            );

        }
    );


    /* =====================================================
       BACK/FORWARD CACHE FIX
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