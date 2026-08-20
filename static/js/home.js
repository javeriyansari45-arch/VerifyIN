document.addEventListener("DOMContentLoaded", function () {

    /* =====================================================
       PAGE ENTER ANIMATION
    ===================================================== */

    requestAnimationFrame(function () {
        document.body.classList.add("page-loaded");
    });


    /* =====================================================
       PAGE TRANSITION
       HOME <-> OTHER PAGES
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
    ===================================================== */

    const menuButton =
        document.querySelector(".mobile-menu-button") ||
        document.getElementById("mobileMenuBtn");

    const sidebar =
        document.querySelector(".sidebar") ||
        document.getElementById("sidebar");


    if (menuButton && sidebar) {

        menuButton.addEventListener("click", function (event) {

            event.preventDefault();
            event.stopPropagation();

            sidebar.classList.toggle("open");

        });

    }


    /* =====================================================
       CLOSE SIDEBAR WHEN CLICKING OUTSIDE
    ===================================================== */

    document.addEventListener("click", function (event) {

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

    });


    /* =====================================================
       CLOSE SIDEBAR AFTER NAV ITEM CLICK
    ===================================================== */

    const navItems =
        document.querySelectorAll(".nav-item");

    navItems.forEach(function (item) {

        item.addEventListener("click", function () {

            if (sidebar) {
                sidebar.classList.remove("open");
            }

        });

    });


    /* =====================================================
       SEARCH
    ===================================================== */

    const searchInput =
        document.querySelector(".global-search input") ||
        document.getElementById("globalSearch");

    const scanItems =
        document.querySelectorAll(".scan-item");


    if (searchInput) {

        searchInput.addEventListener("input", function () {

            const query =
                searchInput.value
                    .trim()
                    .toLowerCase();


            /* Home scan items */

            scanItems.forEach(function (item) {

                const searchText =
                    item.dataset.search || "";

                item.style.display =
                    searchText
                        .toLowerCase()
                        .includes(query)
                        ? ""
                        : "none";

            });


            /* Scan page ingredients */

            const ingredients =
                document.querySelectorAll(".ingredient");

            ingredients.forEach(function (ingredient) {

                const text =
                    ingredient.textContent.toLowerCase();

                ingredient.style.display =
                    text.includes(query)
                        ? ""
                        : "none";

            });

        });

    }


    /* =====================================================
       PRODUCT ANIMATION
       
       IMPORTANT:
       Do NOT animate transform here.
       
       Product images already have:
       
       transform: rotate(...);
       
       in home.css.
       
       JavaScript transform animation was previously
       overriding those rotations and straightening images.
    ===================================================== */

    const products =
        document.querySelectorAll(".product");

    products.forEach(function (product) {

        /* Prevent accidental inline transform changes */

        product.style.removeProperty("transform");

    });


    /* =====================================================
       NOTIFICATION
    ===================================================== */

    const notificationButton =
        document.querySelector(".notification-button");

    if (notificationButton) {

        notificationButton.addEventListener(
            "click",
            function () {

                notificationButton.classList.toggle("active");

                const dot =
                    document.querySelector(".notification-dot");

                if (dot) {
                    dot.style.display = "none";
                }

            }
        );

    }


    /* =====================================================
       ACTION CARD RIPPLE
    ===================================================== */

    const actionCards =
        document.querySelectorAll(".action-card");

    actionCards.forEach(function (card) {

        card.addEventListener("click", function (event) {

            const ripple =
                document.createElement("span");

            ripple.classList.add("click-ripple");

            const rect =
                card.getBoundingClientRect();

            ripple.style.left =
                `${event.clientX - rect.left}px`;

            ripple.style.top =
                `${event.clientY - rect.top}px`;

            card.appendChild(ripple);

            setTimeout(function () {
                ripple.remove();
            }, 600);

        });

    });


    /* =====================================================
       REPORT BUTTON
    ===================================================== */

    const reportButton =
        document.querySelector(".report-button");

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
        document.querySelector(".settings-button");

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
       SAME SYSTEM USED ON SCAN PAGE
    ===================================================== */

    const pageLinks =
        document.querySelectorAll("a[href]");

    pageLinks.forEach(function (link) {

        link.addEventListener("click", function (event) {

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

            if (link.hasAttribute("download")) {
                return;
            }


            /* New tab */

            if (
                link.target &&
                link.target !== "_self"
            ) {
                return;
            }


            /* Ctrl / Cmd / Shift / Alt click */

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


            /* Close sidebar */

            if (sidebar) {
                sidebar.classList.remove("open");
            }


            /* Start transition */

            navigateWithTransition(link.href);

        });

    });


    /* =====================================================
       IMAGE ERROR HANDLING
    ===================================================== */

    const images =
        document.querySelectorAll("img");

    images.forEach(function (image) {

        image.addEventListener("error", function () {

            console.warn(
                "Image could not be loaded:",
                image.src
            );

            image.style.opacity = "0.25";

        });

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


    /* =====================================================
       RESIZE
    ===================================================== */

    window.addEventListener("resize", function () {

        if (
            window.innerWidth > 768 &&
            sidebar
        ) {

            sidebar.classList.remove("open");

        }

    });


    console.log(
        "VerifyIN home page JavaScript loaded successfully."
    );

});