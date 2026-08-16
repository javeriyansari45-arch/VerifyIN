document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       PAGE ENTER ANIMATION
    ===================================================== */

    requestAnimationFrame(function () {
        document.body.classList.add("page-loaded");
    });


    /* =====================================================
       PAGE TRANSITION
       HOME → OTHER PAGE
    ===================================================== */

    function navigateWithTransition(url) {

        if (!url) {
            return;
        }

        // Prevent multiple clicks during animation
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
    ===================================================== */

    const menuButton =
        document.querySelector(".mobile-menu-button");

    const sidebar =
        document.querySelector(".sidebar");


    if (menuButton && sidebar) {

        menuButton.addEventListener(
            "click",
            function (event) {

                event.stopPropagation();

                sidebar.classList.toggle("open");

            }
        );

    }


    /* =====================================================
       CLOSE SIDEBAR WHEN CLICKING OUTSIDE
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
       SEARCH
    ===================================================== */

    const searchInput =
        document.querySelector(
            ".global-search input"
        );

    const scanItems =
        document.querySelectorAll(
            ".scan-item"
        );


    if (searchInput) {

        searchInput.addEventListener(
            "input",
            function () {

                const query =
                    searchInput.value
                        .trim()
                        .toLowerCase();


                scanItems.forEach(
                    function (item) {

                        const searchText =
                            item.dataset.search || "";


                        if (
                            searchText
                                .toLowerCase()
                                .includes(query)
                        ) {

                            item.style.display = "";

                        } else {

                            item.style.display = "none";

                        }

                    }
                );

            }
        );

    }


    /* =====================================================
       PRODUCT FLOATING ANIMATION
    ===================================================== */

    const products =
        document.querySelectorAll(
            ".product"
        );


    products.forEach(
        function (product, index) {

            const direction =
                index % 2 === 0
                    ? 1
                    : -1;


            const amount =
                2 + (index % 3);


            setInterval(
                function () {

                    if (
                        product.matches(":hover")
                    ) {
                        return;
                    }


                    product.animate(
                        [
                            {
                                transform:
                                    "translateY(0)"
                            },

                            {
                                transform:
                                    `translateY(${amount * direction}px)`
                            },

                            {
                                transform:
                                    "translateY(0)"
                            }
                        ],
                        {
                            duration:
                                3500 + index * 250,

                            easing:
                                "ease-in-out"
                        }
                    );

                },
                3500 + index * 250
            );

        }
    );


    /* =====================================================
       NOTIFICATION
    ===================================================== */

    const notificationButton =
        document.querySelector(
            ".notification-button"
        );


    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            function () {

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
       ACTION CARD RIPPLE
    ===================================================== */

    const actionCards =
        document.querySelectorAll(
            ".action-card"
        );


    actionCards.forEach(
        function (card) {

            card.addEventListener(
                "click",
                function (event) {

                    const ripple =
                        document.createElement(
                            "span"
                        );


                    ripple.classList.add(
                        "click-ripple"
                    );


                    const rect =
                        card.getBoundingClientRect();


                    ripple.style.left =
                        `${event.clientX - rect.left}px`;


                    ripple.style.top =
                        `${event.clientY - rect.top}px`;


                    card.appendChild(
                        ripple
                    );


                    setTimeout(
                        function () {

                            ripple.remove();

                        },
                        600
                    );

                }
            );

        }
    );


    /* =====================================================
       REPORT BUTTON
    ===================================================== */

    const reportButton =
        document.querySelector(
            ".report-button"
        );


    if (reportButton) {

        reportButton.addEventListener(
            "click",
            function () {

                alert(
                    "Report an Issue feature will be available here."
                );

            }
        );

    }


    /* =====================================================
       SETTINGS BUTTON
    ===================================================== */

    const settingsButton =
        document.querySelector(
            ".settings-button"
        );


    if (settingsButton) {

        settingsButton.addEventListener(
            "click",
            function () {

                alert(
                    "Settings will be available here."
                );

            }
        );

    }


    /* =====================================================
       INTERNAL PAGE NAVIGATION
       THIS CREATES THE HOME → SCAN EFFECT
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
                        link.getAttribute("href");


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
                        link.hasAttribute("download")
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


                    /* Allow Ctrl/Cmd click */

                    if (
                        event.ctrlKey ||
                        event.metaKey ||
                        event.shiftKey ||
                        event.altKey ||
                        event.button !== 0
                    ) {
                        return;
                    }


                    event.preventDefault();


                    /* Close mobile sidebar */

                    if (sidebar) {

                        sidebar.classList.remove(
                            "open"
                        );

                    }


                    /* Start transition */

                    navigateWithTransition(
                        link.href
                    );

                }
            );

        }
    );


    /* =====================================================
       IMAGE ERROR HANDLING
    ===================================================== */

    const images =
        document.querySelectorAll("img");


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
        "VerifyIN home page JavaScript loaded successfully."
    );

});